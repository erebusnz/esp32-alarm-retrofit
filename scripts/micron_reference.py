"""Offline protocol model and controlled reference generator for muxa's Micron component.

No serial, GPIO or hardware access. Source-compatible logic consumes normalized
data bits; the separate inverted-wire adapter matches this repository's captures.
See micron-reference.md for provenance, timing differences and CLI examples.
"""
import argparse
from collections import Counter, deque
from dataclasses import dataclass
import json
from pathlib import Path

SOURCE_COMMIT = 'd83a84e0819f472d2f1bed6c33d221a95613b7b7'
SOURCE_URL = f'https://github.com/muxa/esphome-micron-alarm/tree/{SOURCE_COMMIT}/components/micron'
KEYS = dict(zip('123456789*0#', (0x48, 0x28, 0x18, 0x44, 0x24, 0x14,
                               0x42, 0x22, 0x12, 0x41, 0x21, 0x11)))
FIELDS = {'zone1': 0x0001, 'zone2': 0x0002, 'zone3': 0x0004,
          'zone4': 0x0008, 'zone5': 0x0010, 's1': 0x0040,
          'beep3': 0x0080, 'beep2': 0x0100, 'beep1': 0x8000,
          's2': 0x4000, 'm': 0x2000}
KNOWN_MASK = sum(FIELDS.values())


def uint(value, bits):
    if type(value) is not int or not 0 <= value < 1 << bits:
        raise ValueError(f'Expected unsigned {bits}-bit integer, got {value!r}')
    return value


def hex_bytes(data):
    return ' '.join(f'{v:02X}' for v in data)


def commands(keys):
    # Deliberate CLI improvement: source maps unknown characters to command zero.
    try:
        return [KEYS[k] for k in keys]
    except KeyError as exc:
        raise ValueError(f'Unsupported key {exc.args[0]!r}; use 0-9, * or #') from None


def normalize(frame, polarity):
    if len(frame) != 3:
        raise ValueError('A frame must contain exactly three bytes (24 bits)')
    if polarity not in ('direct', 'inverted'):
        raise ValueError('Polarity must be direct or inverted')
    return bytes(v ^ (255 if polarity == 'inverted' else 0) for v in frame)


@dataclass(frozen=True)
class Packet:
    command: int
    status: int
    ignored_bit: int = 0

    def normalized_bytes(self):
        uint(self.command, 7)
        uint(self.status, 16)
        uint(self.ignored_bit, 1)
        return bytes([(self.command << 1) | self.ignored_bit,
                      self.status >> 8, self.status & 255])

    def describe(self, polarity='inverted'):
        normal = self.normalized_bytes()
        wire = normalize(normal, polarity)
        return {'command': f'0x{self.command:02X}',
                'key': next((k for k, v in KEYS.items() if v == self.command), None),
                'status': f'0x{self.status:04X}', 'ignored_command_bit': self.ignored_bit,
                'fields': {k: bool(self.status & mask) for k, mask in FIELDS.items()},
                'unknown_status_bits': f'0x{self.status & ~KNOWN_MASK:04X}',
                'normalized_hex': hex_bytes(normal), 'wire_hex': hex_bytes(wire),
                'wire_bits': ''.join(f'{b:08b}' for b in wire)}


def decode(frame, polarity='inverted'):
    b = normalize(frame, polarity)
    return Packet(b[0] >> 1, (b[1] << 8) | b[2], b[0] & 1)


class Processor:
    """next/write/decode plus Store ISR, with source thresholds by default.

    Explicit zero initialization replaces unspecified C++ member initialization.
    time_us is a monotonic virtual clock; uint32 subtraction models MCU wrap.
    A call represents the selected interrupt edge, not both clock edges.
    """
    def __init__(self, frame_gap_ms=30, minimum_edge_us=100):
        if frame_gap_ms < 0 or minimum_edge_us < 0:
            raise ValueError('Timing thresholds must be nonnegative')
        self.frame_gap_ms, self.minimum_edge_us = frame_gap_ms, minimum_edge_us
        self.previous_ms = self.last_interrupt_us = self.last_packet_ms = 0
        self.last_event_us = -1
        self.num_bits = 0
        self.buffer = [0, 0, 0]
        self.command_out = self.command_repeat = self.remaining_writes = 0
        self.packet = Packet(0, 0)
        self.interrupts = self.bits_received = self.packets_received = 0
        self.packet_interrupts = self.packet_bits = self.packets_with_interference = 0
        self.commands_sent = 0

    def queue_write(self, command, repeat=1):
        self.command_out = uint(command, 8)
        self.command_repeat = uint(repeat, 8)
        self.commands_sent += 1

    def edge(self, time_us, data):
        if type(time_us) is not int or time_us < 0 or time_us < self.last_event_us:
            raise ValueError('Edge timestamps must be nonnegative monotonic integers')
        if data not in (0, 1):
            raise ValueError('Data must be 0 or 1')
        self.last_event_us = time_us
        self.interrupts += 1
        self.packet_interrupts += 1
        now_us, now_ms = time_us & 0xFFFFFFFF, (time_us // 1000) & 0xFFFFFFFF
        if (now_us - self.last_interrupt_us) & 0xFFFFFFFF < self.minimum_edge_us:
            return {'accepted': False, 'drive': None, 'packet': None}
        self.last_interrupt_us = now_us
        if (now_ms - self.previous_ms) & 0xFFFFFFFF > self.frame_gap_ms:
            self.num_bits = 0
            if self.command_repeat > 0:
                self.remaining_writes = 8
        self.previous_ms = now_ms
        drive = False
        if self.remaining_writes > 0:
            if self.num_bits < 7:
                drive = bool(self.command_out & (1 << (6-self.num_bits)))
            else:
                if self.command_repeat:
                    self.command_repeat -= 1
            self.remaining_writes -= 1
        self.bits_received += 1
        self.packet_bits += 1
        packet = None
        if self.num_bits < 24:
            index = self.num_bits // 8
            self.buffer[index] = ((self.buffer[index] << 1) | int(data)) & 255
            self.num_bits += 1
            if self.num_bits == 24:
                packet = self.packet = decode(bytes(self.buffer), 'direct')
                self.last_packet_ms = now_ms
                self.packets_received += 1
                self.packets_with_interference += self.packet_interrupts > self.packet_bits
                self.packet_interrupts = self.packet_bits = 0
        return {'accepted': True, 'drive': int(drive), 'packet': packet}


class Component:
    """Virtual loop: timeout, deduplicated publications, 240 ms queue dispatch.

    GPIO writes are returned by Processor.edge; they are never executed.
    Loop invocations are explicit, so caller controls scheduler ordering.
    """
    def __init__(self, **timing):
        self.processor = Processor(**timing)
        self.queue = deque()
        self.last_command_ms = self.last_command = 0
        self.last_loop_ms = -1
        self._previous_command = self._previous_status = None

    def press(self, keys):
        self.queue.extend(commands(keys))

    def loop(self, time_ms):
        if type(time_ms) is not int or time_ms < 0 or time_ms < self.last_loop_ms:
            raise ValueError('Loop timestamps must be nonnegative monotonic integers')
        self.last_loop_ms = time_ms
        now = time_ms & 0xFFFFFFFF
        p = self.processor
        connected = ((now - p.last_packet_ms) & 0xFFFFFFFF) < 50
        if not connected:
            p.packet = Packet(p.packet.command, 0, p.packet.ignored_bit)
        packet = p.packet
        publication = {'connected': connected,
                       'fields': {k: bool(packet.status & m) for k, m in FIELDS.items()}}
        if packet.command != self._previous_command:
            self._previous_command = packet.command
            if packet.command:
                publication['keypad_text'] = f'0x{packet.command:02x}'
        if packet.status != self._previous_status:
            self._previous_status = packet.status
            publication['status_text'] = f'0x{packet.status:04x}'
        if self.queue and ((now-self.last_command_ms) & 0xFFFFFFFF) >= 240:
            self.last_command_ms = now
            self.last_command = self.queue.popleft()
            p.queue_write(self.last_command, repeat=2)
            publication['queued_write'] = f'0x{self.last_command:02X}'
        return publication


def reference(status, command=0, ignored_bit=0, polarity='inverted'):
    return Packet(command, status, ignored_bit).describe(polarity)


def make_suite(status, polarity):
    baseline = reference(status, polarity=polarity)
    cases = []
    # Toggle every bit, including bits the source does not name.
    for bit in range(16):
        mask = 1 << bit
        name = next((k for k, m in FIELDS.items() if m == mask), f'unknown_bit_{bit}')
        changed = reference(status ^ mask, polarity=polarity)
        cases.append({'case': name, 'change': f'status XOR 0x{mask:04X}',
                      'wire_xor': f'00 {mask >> 8:02X} {mask & 255:02X}',
                      'reference': changed})
    for key, command in KEYS.items():
        cases.append({'case': f'key_{key}', 'change': f'key={key}, status unchanged',
                      'wire_xor': f'{command << 1:02X} 00 00',
                      'reference': reference(status, command, polarity=polarity),
                      'virtual_output_bits': f'{command:07b}' + '0',
                      'repeat_frames': 2, 'minimum_queue_dispatch_ms': 240})
    return {'baseline': baseline, 'cases': cases,
            'note': 'Synthetic independent changes, not physical observations or generated flash timing'}


def capture_report(path, polarity):
    document = json.loads(path.read_text())
    frames = document['analysis']['frames']
    counts, rejected, transitions = Counter(), [], []
    previous = None
    for index, frame in enumerate(frames):
        if frame.get('pulses') != 24 or not frame.get('hex_msb_first'):
            rejected.append(index)
            continue
        packet = decode(bytes.fromhex(frame['hex_msb_first']), polarity)
        signature = (packet.command, packet.status, packet.ignored_bit)
        counts[signature] += 1
        if signature != previous:
            transitions.append({'start_s': frame['start_s'], **packet.describe(polarity)})
        previous = signature
    return {'capture': str(path), 'rejected_frame_indices': rejected,
            'frame_total': len(frames),
            'patterns': [{'count': n, **Packet(*s).describe(polarity)} for s, n in sorted(counts.items())],
            'transitions': transitions,
            'note': 'Reinterprets existing frame boundaries; does not rerun ISR edge filtering/framing'}


def keypad_references(status, polarity):
    """Every source-supported key, plus idle, with actual virtual writer output."""
    cases = []
    for key, command in [('idle', 0), *KEYS.items()]:
        processor = Processor()
        if key != 'idle':
            processor.queue_write(command, repeat=2)
        drive_frames = []
        # A 60 ms period gives >30 ms edge gaps for the literal source model.
        # This deliberately isn't a simulation of the bench's 32 ms cadence.
        for start in (40000, 100000, 160000):
            drive_frames.append(''.join(str(processor.edge(start+i*500, 0)['drive'])
                                        for i in range(24)))
        cases.append({'key': key, 'command': f'0x{command:02X}',
                      'command_bits_msb_first': f'{command:07b}',
                      'virtual_drive_first_8_edges': drive_frames[0][:8],
                      'virtual_drive_frames': drive_frames,
                      'repeats_remaining': processor.command_repeat,
                      'reference': reference(status, command, polarity=polarity),
                      'ignored_bit_1_alternative': reference(status, command, 1, polarity)})
    return {'status_held_constant': f'0x{status:04X}', 'cases': cases,
            'virtual_timing': {'frame_starts_us': [40000, 100000, 160000],
                               'edge_spacing_us': 500, 'frame_gap_ms': 30},
            'note': 'Synthetic source-supported key outputs, not new measurements. GPIO drive is not wire voltage. '
                    'The 24-bit reference combines a key command with fixed panel status; it is not a claim '
                    'that the keypad transmits all 24 bits. Flash, hold, multi-key and panic behaviour are not defined here.'}


def replay(document, frame_gap_ms):
    model = Component(frame_gap_ms=frame_gap_ms)
    output = []
    previous_time = -1
    for event in document:
        now = event['time_us']
        if type(now) is not int or now < 0 or now < previous_time:
            raise ValueError('Events must be in monotonic time_us order')
        previous_time = now
        kind = event['type']
        if kind == 'press':
            model.press(event['keys'])
            output.append({'time_us': now, 'enqueued': event['keys']})
        elif kind == 'loop':
            output.append({'time_us': now, **model.loop(now // 1000)})
        elif kind == 'edge':
            result = model.processor.edge(now, event['data'])
            packet = result.pop('packet')
            output.append({'time_us': now, **result,
                           'packet': packet.describe('direct') if packet else None})
        else:
            raise ValueError(f'Unknown event type: {kind}')
    p = model.processor
    return {'settings': {'frame_gap_ms': frame_gap_ms, 'minimum_edge_us': 100,
                         'source_timing': frame_gap_ms == 30},
            'events': output, 'counters': {k: getattr(p, k) for k in
            ('interrupts', 'bits_received', 'packets_received', 'packets_with_interference', 'commands_sent')}}


def number(value):
    return int(value, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--polarity', choices=('direct', 'inverted'), default='inverted',
                        help='Wire-to-normalized conversion; replay always uses normalized bits')
    parser.add_argument('--output', type=Path, help='Write JSON here instead of stdout')
    sub = parser.add_subparsers(dest='action', required=True)
    gen = sub.add_parser('generate', help='Make one controlled reference frame')
    gen.add_argument('--status', type=number, default=0)
    gen.add_argument('--key', choices=list(KEYS))
    gen.add_argument('--command', type=number)
    gen.add_argument('--ignored-bit', type=int, choices=(0, 1), default=0)
    gen.add_argument('--set', action='append', default=[], metavar='FIELD=0|1')
    dec = sub.add_parser('decode', help='Decode one three-byte frame')
    dec.add_argument('frame', help='Hex bytes, e.g. "6F C7 E0"')
    suite = sub.add_parser('sweep', help='Baseline plus each status-bit toggle and each key')
    suite.add_argument('--status', type=number, default=0)
    keypad = sub.add_parser('keypad', help='All 12 keys plus idle and virtual output traces')
    keypad.add_argument('--status', type=number, default=0x381F)
    cap = sub.add_parser('capture', help='Decode an existing capture metadata JSON')
    cap.add_argument('path', type=Path)
    events = sub.add_parser('replay', help='Run normalized timestamped events through source model')
    events.add_argument('path', type=Path)
    events.add_argument('--frame-gap-ms', type=int, default=30,
                        help='Source default 30; 5 is an explicit bench adaptation')
    args = parser.parse_args()
    try:
        if args.action == 'generate':
            status = uint(args.status, 16)
            if args.key is not None and args.command is not None:
                raise ValueError('Choose --key or --command, not both')
            for setting in args.set:
                name, value = setting.split('=')
                if name not in FIELDS or value not in ('0', '1'):
                    raise ValueError('Use a source field name and 0 or 1 for --set')
                status = status | FIELDS[name] if value == '1' else status & ~FIELDS[name]
            command = KEYS[args.key] if args.key else (args.command or 0)
            result = reference(status, command, args.ignored_bit, args.polarity)
        elif args.action == 'decode':
            result = decode(bytes.fromhex(args.frame), args.polarity).describe(args.polarity)
        elif args.action == 'sweep':
            result = make_suite(uint(args.status, 16), args.polarity)
        elif args.action == 'keypad':
            result = keypad_references(uint(args.status, 16), args.polarity)
        elif args.action == 'capture':
            result = capture_report(args.path, args.polarity)
        else:
            result = replay(json.loads(args.path.read_text()), args.frame_gap_ms)
        payload = {'source_commit': SOURCE_COMMIT, 'source_url': SOURCE_URL,
                   'polarity': 'normalized event inputs' if args.action == 'replay' else args.polarity,
                   'result': result}
        text = json.dumps(payload, indent=2) + '\n'
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text, encoding='utf-8')
        else:
            print(text, end='')
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
