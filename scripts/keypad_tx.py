"""Finite Micron frame experiments through BP5 SPI and external NPN drivers.

Default is offline planning. --send opens hardware; never runs at import time.
Stock SPI byte gaps and USB scheduling jitter are NOT corrected by this harness.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
import math

ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')
PAIR = re.compile(r'(0x[0-9a-f]+|[0-9]+)\((0x[0-9a-f]+|[0-9]+)\)', re.I)
ZONE_FIELDS = [(2, 1 << bit) for bit in range(6)] + [(1, 1), (1, 2)]


def compact_batch(frames, gap_ms=19):
    # The installed firmware RX FIFO is only 128 bytes. Two queued compact
    # two-frame commands fit; two verbose eight-frame commands do not.
    if not 1 <= len(frames) <= 2:
        raise ValueError('Buffered commands contain one or two frames')
    return f'D:{gap_ms}'.join('{' + ' '.join(str(x) for x in drive_bytes(f)) + '}' for f in frames) + f'D:{gap_ms}'


def refresh_plan(zones, repeats, seconds):
    count = max(1, math.floor(seconds / .0325 + .5))
    batches = []
    for stage, zone in enumerate(zones * repeats):
        frame = zone_walk_frames()[zone - 1]
        for start in range(0, count, 2):
            frames = [frame] * min(2, count - start)
            batches.append({'stage': stage, 'zone': zone, 'frames': frames,
                            'command': compact_batch(frames)})
    # Keep the end state refreshed for eight frames before power-off cleanup.
    for _ in range(4):
        frames = [bytes.fromhex('FF C7 BF')] * 2
        batches.append({'stage': None, 'zone': None, 'frames': frames,
                        'command': compact_batch(frames)})
    return batches


def run_buffered_walk(terminal, result, seconds, zones, repeats):
    batches = refresh_plan(zones, repeats, seconds)
    result['buffered_batches'] = []
    result['frames_per_stage'] = sum(len(b['frames']) for b in batches if b['stage'] == 0)
    result['restore_readbacks'] = []
    stages = {}
    for batch, reply, completed_s in terminal.stream_batches(batches):
        result['buffered_batches'].append({'stage': batch['stage'], 'zone': batch['zone'],
                                           'host_completed_s': completed_s, 'readbacks': reply})
        if batch['stage'] is None:
            result['restore_readbacks'].extend(reply)
            continue
        if batch['stage'] not in stages:
            stage = {'stage_index': batch['stage'], 'zone': batch['zone'],
                     'wire_requested': hex_bytes(batch['frames'][0]),
                     'requested_duration_s': seconds, 'readbacks': [],
                     'first_batch_host_completed_s': completed_s}
            stages[batch['stage']] = stage
            result['events'].append(stage)
        stages[batch['stage']]['readbacks'].extend(reply)
        stages[batch['stage']]['last_batch_host_completed_s'] = completed_s


def zone_walk_frames():
    # Preserve the demonstrated ARMED/S1-on background. Change only zone masks;
    # the unexplained B2 08 bit stays clear throughout this experiment.
    baseline = bytes.fromhex('FF C7 BF')
    frames = []
    for byte, mask in ZONE_FIELDS:
        frame = bytearray(baseline)
        frame[byte] &= ~mask
        frames.append(bytes(frame))
    return frames


def run_zone_walk(terminal, result, seconds, now=time.monotonic, sleep=time.sleep,
                  zones=None, repeats=1):
    origin = now()
    order = (zones or list(range(1, 9))) * repeats
    available = zone_walk_frames()
    for stage_index, zone in enumerate(order):
        frame = available[zone - 1]
        print(f'ZONE {zone}: requested Y, other zones N ({hex_bytes(frame)})', flush=True)
        start = now()
        stage = {'zone': zone, 'stage_index': stage_index, 'wire_requested': hex_bytes(frame), 'host_start_s': start - origin,
                 'requested_duration_s': seconds}
        result['events'].append(stage)
        # A short refresh burst, then retain that state to the next one-second boundary.
        sequence = [frame] * 8
        response = terminal.exchange(batch_transaction(sequence, 19), timeout=15)
        stage['readbacks'] = batch_readback(response, sequence)
        stage['batch_host_duration_s'] = now() - start
        if not all(r['status_matches'] for r in stage['readbacks']):
            raise RuntimeError(f'Zone {zone} readback mismatch')
        if now() - start > seconds:
            raise RuntimeError(f'Zone {zone} burst exceeded requested dwell; stopping walk')
        sleep(max(0, start + seconds - now()))
        stage['host_duration_s'] = now() - start
    # Restore the known all-zones-off / ARMED-S1-on reference before cleanup.
    baseline = parse_frame('FF C7 BF')
    response = terminal.exchange(batch_transaction([baseline] * 8, 19), timeout=15)
    result['restore_readbacks'] = batch_readback(response, [baseline] * 8)
    if not all(r['status_matches'] for r in result['restore_readbacks']):
        raise RuntimeError('Final baseline restore readback mismatch')


def parse_frame(value):
    try:
        frame = bytes.fromhex(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Use three wire bytes, e.g. "FF C7 BF"') from exc
    if len(frame) != 3 or frame[0] != 255:
        raise argparse.ArgumentTypeError('Use three bytes with B1=FF to release all key-response slots')
    return frame


def hex_bytes(value):
    return value.hex(' ').upper()


def drive_bytes(frame):
    return bytes(x ^ 255 for x in frame)


def transaction(frame):
    return '{ ' + ' '.join(f'0x{x:02X}' for x in drive_bytes(frame)) + ' }'


def batch_transaction(frames, gap_ms):
    if not 1 <= len(frames) <= 8 or not 0 <= gap_ms <= 1000:
        raise ValueError('Device batch requires 1..8 frames and a 0..1000 ms gap')
    return f' D:{gap_ms} '.join(transaction(frame) for frame in frames)


def batch_readback(response, frames):
    lines = [line for line in response.splitlines() if line.strip().startswith('TX:')]
    if len(lines) != len(frames):
        raise RuntimeError('Missing or extra batch TX result lines')
    return [readback(line, frame) for line, frame in zip(lines, frames)]


def readback(response, frame):
    # Ignore the interactive echo; only accept the completed TX result line.
    lines = [line for line in response.splitlines() if line.strip().startswith('TX:')]
    pairs = PAIR.findall(' '.join(lines))
    if len(pairs) != 3:
        raise RuntimeError('Missing or incomplete three-byte SPI readback')
    number = lambda value: int(value, 16 if value.lower().startswith('0x') else 10)
    tx = bytes(number(a) for a, _ in pairs)
    rx = bytes(number(b) for _, b in pairs)
    if tx != drive_bytes(frame):
        raise RuntimeError('Firmware TX bytes differ from requested transistor drive bytes')
    return {'wire_rx': hex_bytes(rx), 'status_matches': rx[1:] == frame[1:],
            'key_command': (rx[0] ^ 255) >> 1}


class Terminal:
    def __init__(self, port, transcript):
        self.port = port
        self.transcript = transcript

    def stream_batches(self, batches):
        pending = []
        next_index = 0
        text = ''
        origin = time.monotonic()
        last_stage = object()
        def enqueue():
            nonlocal next_index, last_stage
            batch = batches[next_index]
            if batch['stage'] != last_stage and batch['zone'] is not None:
                print(f"QUEUE ZONE {batch['zone']}: continuous refresh", flush=True)
            last_stage = batch['stage']
            payload = (batch['command'] + '\r').encode('ascii')
            if len(payload) * 2 >= 128:
                raise RuntimeError('Look-ahead queue would exceed firmware RX FIFO')
            self.port.write(payload)
            self.port.flush()
            pending.append(batch)
            next_index += 1
        def receive():
            nonlocal text
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                text = ANSI.sub('', text)
                match = re.search(r'SPI>\s*\x03', text)
                if match:
                    response, text = text[:match.end()], text[match.end():]
                    return response
                text += self.port.read(4096).decode(errors='replace')
            raise TimeoutError('Buffered SPI response timed out')
        try:
            enqueue()
            if next_index < len(batches):
                enqueue()
            while pending:
                response = receive()
                batch = pending.pop(0)
                self.transcript.append({'command': batch['command'], 'response': response})
                reply = batch_readback(response, batch['frames'])
                if not all(r['status_matches'] for r in reply):
                    raise RuntimeError('Buffered status readback mismatch')
                if next_index < len(batches):
                    enqueue()
                yield batch, reply, time.monotonic() - origin
        finally:
            # At most one look-ahead command is already queued. Drain its reply
            # before normal cleanup, without enqueueing any more display frames.
            for batch in pending:
                response = receive()
                self.transcript.append({'command': batch['command'], 'response': response,
                                        'drained_on_exit': True})

    def exchange(self, command, expected=r'(?:HiZ|SPI)>\s*\x03', timeout=5):
        self.port.write((command + '\r').encode('ascii'))
        self.port.flush()
        deadline = time.monotonic() + timeout
        raw = bytearray()
        while time.monotonic() < deadline:
            raw.extend(self.port.read(4096))
            text = ANSI.sub('', raw.decode(errors='replace'))
            # Prompt completion byte prevents mistaking live echoed commands for a response.
            if re.search(expected, text):
                self.transcript.append({'command': command, 'response': text})
                if 'no effect' in text or re.search(r'\b(error|invalid)\b', text, re.I):
                    raise RuntimeError(f'Firmware rejected {command!r}: {text[-400:]}')
                return text
        text = ANSI.sub('', raw.decode(errors='replace'))
        self.transcript.append({'command': command, 'response': text, 'timeout': True})
        raise TimeoutError(f'Timeout after {command!r}: {text[-400:]}')

    def setup(self):
        self.exchange('\x03')
        info = self.exchange('i')
        if 'Active mode: HiZ' not in info or '93aefde' not in info:
            raise RuntimeError('Harness requires verified firmware 93aefde starting in HiZ')
        self.exchange('m', r'x to exit >\s*\x03')
        result = self.exchange('6', r'x to exit[^>]*>\s*\x03')
        if 'previous' in result.lower():
            result = self.exchange('n', r'x to exit[^>]*>\s*\x03')
        if 'SPI speed' not in result:
            raise RuntimeError('Unexpected SPI setup menu; no power enabled')
        for answer, next_prompt in [('2', 'Data bits'), ('8', 'Clock polarity'),
                                    ('1', 'Clock phase'), ('2', 'Chip select')]:
            result = self.exchange(answer, r'x to exit[^>]*>\s*\x03')
            if next_prompt not in result:
                raise RuntimeError(f'Expected {next_prompt} menu')
        self.exchange('2', r'SPI>\s*\x03', timeout=10)
        info = self.exchange('i')
        for required in ['Active mode: SPI', 'SPI speed: 2 kHz', 'Data bits: 8',
                         'TRAILING', 'Idle LOW', 'MSB', 'Power supply: OFF',
                         'Pull-up resistors: OFF']:
            if required not in info:
                raise RuntimeError(f'SPI configuration not confirmed: {required}')
        self.exchange('W 3.3 50')

    def cleanup(self):
        errors = []
        # First disable buffer supply, then return all pins to HiZ. Attempt both even on failure.
        for command, expected in [('w', r'(?:SPI|HiZ)>\s*\x03'),
                                  ('m', r'x to exit >\s*\x03'),
                                  ('1', r'HiZ>\s*\x03')]:
            try:
                self.exchange(command, expected, timeout=3)
            except Exception as exc:
                errors.append(str(exc))
        return errors


def run(args):
    selected_zones = args.zones or list(range(1, 9))
    frames = [zone_walk_frames()[z - 1] for z in selected_zones] if args.zone_walk else (args.frame or [parse_frame('FF C7 BF')])
    plan = {'frames': [{'wire': hex_bytes(f), 'drive': hex_bytes(drive_bytes(f)),
                        'command': transaction(f), 'data_held_low_between_frames': not bool(f[2] & 1)}
                       for f in frames],
            'count': sum(len(b['frames']) for b in refresh_plan(selected_zones, args.zone_repeats, args.seconds_per_zone)) if args.zone_walk else args.count,
            'period_ms_requested': None if args.zone_walk or args.device_gap_ms is not None else args.period_ms,
            'device_gap_ms': args.device_gap_ms,
            'phase_frames': args.phase_frames,
            'zone_walk': args.zone_walk,
            'zones': selected_zones if args.zone_walk else None,
            'zone_repeats': args.zone_repeats if args.zone_walk else None,
            'seconds_per_zone': args.seconds_per_zone if args.zone_walk else None,
            'zone_walk_method': 'two-command look-ahead; refresh throughout each stage; 19 ms local gap; no host dwell sleep' if args.zone_walk else None,
            'mapping': {'IO1': 'Clock sense', 'IO4': 'Data sense',
                        'IO6': 'Clock NPN drive', 'IO7': 'Data NPN drive', 'IO5': 'unconnected CS'},
            'limitations': ['Stock SPI inter-byte gaps remain',
                           'Host timestamps are not wire timestamps; cadence is best effort',
                           'No automatic LED interpretation or scope control',
                           'Key-response ownership assumption remains under test']}
    print(json.dumps(plan, indent=2), flush=True)
    if not args.send:
        return 0
    if any(not (f[2] & 1) for f in frames) and not (args.allow_held_low or args.zone_walk):
        raise ValueError('A frame ends with Data held low. Use --allow-held-low only for a deliberate test; '
                         'stock SPI cannot guarantee post-frame release for these frames.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Reserve the artifact before touching hardware; never overwrite prior experiment evidence.
    with args.output.open('x', encoding='utf-8') as output:
        result = {'started_utc': datetime.now(timezone.utc).isoformat(), 'plan': plan,
                  'events': [], 'terminal': [], 'cleanup_errors': [], 'error': None}
        port = None
        terminal = None
        try:
            import serial
            port = serial.Serial(args.port, 115200, timeout=.002, write_timeout=2)
            time.sleep(2)
            port.reset_input_buffer()
            terminal = Terminal(port, result['terminal'])
            terminal.setup()
            print('PREPARED: SPI configured; countdown before first frame', flush=True)
            time.sleep(args.delay)
            origin = time.monotonic()
            print('TRANSMITTING', flush=True)
            if args.zone_walk:
                run_buffered_walk(terminal, result, args.seconds_per_zone,
                                  zones=selected_zones, repeats=args.zone_repeats)
            elif args.device_gap_ms is not None:
                sequence = [frames[(i // args.phase_frames) % len(frames)] for i in range(args.count)]
                response = terminal.exchange(batch_transaction(sequence, args.device_gap_ms), timeout=15)
                result['batch_host_duration_ms'] = (time.monotonic() - origin) * 1000
                for i, (frame, reply) in enumerate(zip(sequence, batch_readback(response, sequence))):
                    result['events'].append({'index': i, 'wire_requested': hex_bytes(frame), **reply})
                if not all(event['status_matches'] for event in result['events']):
                    raise RuntimeError('Batch status mismatch; no further batch sent')
            for i in range(0 if args.zone_walk or args.device_gap_ms is not None else args.count):
                target = origin + i * args.period_ms / 1000
                time.sleep(max(0, target - time.monotonic()))
                frame = frames[(i // args.phase_frames) % len(frames)]
                start = time.monotonic()
                event = {'index': i, 'wire_requested': hex_bytes(frame),
                         'host_start_s': start - origin, 'host_lateness_ms': (start - target) * 1000}
                result['events'].append(event)
                response = terminal.exchange(transaction(frame))
                event.update(readback(response, frame))
                event['host_duration_ms'] = (time.monotonic() - start) * 1000
                if not event['status_matches']:
                    raise RuntimeError('Status readback mismatch; stopping the experiment')
                # Do not send a catch-up burst when host/terminal processing exceeds the schedule.
                if time.monotonic() > target + args.period_ms / 1000:
                    raise RuntimeError('Frame transaction exceeded requested period; no catch-up frames sent')
            print('FRAME RUN COMPLETE', flush=True)
        except (Exception, KeyboardInterrupt) as exc:
            result['error'] = f'{type(exc).__name__}: {exc}'
            print(result['error'], flush=True)
        finally:
            if terminal:
                result['cleanup_errors'] = terminal.cleanup()
            if port:
                port.close()
            result['finished_utc'] = datetime.now(timezone.utc).isoformat()
            json.dump(result, output, indent=2)
            output.write('\n')
        print(f'Saved {args.output.resolve()}', flush=True)
        if result['cleanup_errors']:
            print('CLEANUP NOT CONFIRMED: inspect the Bus Pirate before continuing', flush=True)
        return int(bool(result['error'] or result['cleanup_errors']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--send', action='store_true', help='Enable physical transmission; otherwise plan only')
    parser.add_argument('--port', default='COM8')
    parser.add_argument('--frame', action='append', type=parse_frame, help='Physical-wire frame; repeat for phases')
    parser.add_argument('--zone-walk', action='store_true', help='Zones 1..8 one at a time; includes deliberate held-low zone-1 experiment')
    parser.add_argument('--zones', type=int, nargs='+', help='Custom zone order, e.g. 2 5 7 (requires --zone-walk)')
    parser.add_argument('--zone-repeats', type=int, default=1, help='Repeat the selected zone order this many times')
    parser.add_argument('--seconds-per-zone', type=float, default=1, help='Zone-walk dwell, default 1 second')
    parser.add_argument('--phase-frames', type=int, default=1, help='Consecutive frames per phase')
    parser.add_argument('--count', type=int, default=32)
    parser.add_argument('--period-ms', type=float, default=32)
    parser.add_argument('--device-gap-ms', type=int, help='One device-executed batch of at most 8 frames; delay AFTER each frame, replacing host scheduling')
    parser.add_argument('--delay', type=float, default=3, help='Seconds after setup before transmission')
    parser.add_argument('--allow-held-low', action='store_true')
    parser.add_argument('--output', type=Path, default=Path('captures/keypad/tx-session.json'))
    args = parser.parse_args()
    if not 1 <= args.count <= 4096 or not 1 <= args.phase_frames <= 4096:
        parser.error('Count and phase-frames must be 1..4096')
    if not 20 <= args.period_ms <= 10000 or not 0 <= args.delay <= 60:
        parser.error('Period must be 20..10000 ms; delay must be 0..60 seconds')
    if args.device_gap_ms is not None and (args.count > 8 or not 0 <= args.device_gap_ms <= 1000):
        parser.error('Device batch: count <=8, gap 0..1000 ms; results checked after the complete batch')
    if not .5 <= args.seconds_per_zone <= 30:
        parser.error('Seconds per zone must be 0.5..30')
    if args.zone_walk and (args.frame or args.device_gap_ms is not None):
        parser.error('Zone walk selects its own frames and eight-frame refresh batches')
    if not 1 <= args.zone_repeats <= 20 or (args.zones and any(z not in range(1, 9) for z in args.zones)):
        parser.error('Zones must be 1..8; repeats must be 1..20')
    if (args.zones or args.zone_repeats != 1) and not args.zone_walk:
        parser.error('Custom zone order/repeats require --zone-walk')
    if len(args.zones or range(8)) * args.zone_repeats > 160:
        parser.error('At most 160 zone stages per run')
    try:
        return run(args)
    except (ValueError, FileExistsError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
