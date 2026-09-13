"""Passive BP5 SUMP capture. Requires HiZ and SUMP already selected.

IO1=Clock, IO2=Data, via verified dividers. VOUT lead unconnected.
Opening SUMP enables the BP's internal 3.3 V buffer supply automatically.
Requires pyserial. Firmware protocol checked against BP commit 93aefde.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
import time

import serial


def analyze(samples, rate):
    rising = [i for i in range(1, len(samples))
              if samples[i] & 2 and not samples[i-1] & 2]
    groups = []
    for i in rising:
        if not groups or (i - groups[-1][-1]) / rate > 0.005:
            groups.append([])
        groups[-1].append(i)
    frames = []
    for index, group in enumerate(groups):
        # Require complete gaps on both sides, discarding boundary groups.
        if index == 0 or index == len(groups)-1:
            continue
        delay = round(rate * 0.00005)
        bits = ''.join('1' if samples[min(i+delay, len(samples)-1)] & 4 else '0'
                       for i in group)
        frames.append({'start_s': group[0]/rate, 'pulses': len(group),
                       'bits': bits,
                       'hex_msb_first': ' '.join(f'{int(bits[j:j+8], 2):02X}'
                                                for j in range(0, len(bits), 8))
                       if len(bits) % 8 == 0 else None})
    intervals = [(b-a)/rate for a,b in zip(rising, rising[1:]) if (b-a)/rate < .005]
    return {'clock_rising_edges': len(rising),
            'within_burst_period_median_s': sorted(intervals)[len(intervals)//2] if intervals else None,
            'frame_counts': dict(Counter(f['hex_msb_first'] or f['bits'] for f in frames)),
            'pulse_counts': dict(Counter(f['pulses'] for f in frames)), 'frames': frames}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='COM9')
    parser.add_argument('--rate', type=int, default=100000)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--trigger-clock-high', action='store_true',
                        help='Wait for IO1 high before capturing (panel startup)')
    args = parser.parse_args()
    if not 10000 <= args.rate <= 1000000 or 100000000 % args.rate:
        parser.error('Rate must divide 100 MHz and be between 10 kHz and 1 MHz')
    count = 131072
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.with_suffix('.bin').exists() or args.output.with_suffix('.json').exists():
        parser.error('Output already exists')
    with serial.Serial(args.port, 115200, timeout=.5) as port:
        time.sleep(2)
        port.reset_input_buffer()
        port.write(bytes([0]*5 + [2]))
        identity = port.read(4)
        if identity != b'1ALS':
            raise RuntimeError(f'Unexpected SUMP identity: {identity!r}')
        def command(op, value):
            port.write(bytes([op]) + struct.pack('<I', value))
        command(0x80, 100000000 // args.rate - 1)
        command(0x81, ((count//4 - 1) << 16) | (count//4 - 1))
        command(0x82, 0x38)  # Only channel group 0 (IO0-7), no RLE.
        for op in (0xC0, 0xC4, 0xC8, 0xCC):
            command(op, 0)  # Unconditional capture; no target bus commands.
        if args.trigger_clock_high:
            command(0xC0, 2)
            command(0xC1, 2)
            command(0xC2, 0x08000000)
        started = datetime.now(timezone.utc).isoformat()
        port.write(b'\x01')
        port.flush()
        args.output.with_suffix('.armed').write_text(started + '\n')
        print('ARMED: waiting for Clock high' if args.trigger_clock_high else 'CAPTURING', flush=True)
        raw = bytearray()
        deadline = time.monotonic() + count / args.rate + (120 if args.trigger_clock_high else 15)
        while len(raw) < count and time.monotonic() < deadline:
            raw.extend(port.read(min(16384, count-len(raw))))
        port.write(b'\x00')
    if len(raw) != count:
        raise RuntimeError(f'Incomplete capture: {len(raw)}/{count} samples')
    # Firmware logic_analyzer_dump decrements its pointer: newest sample first.
    samples = bytes(reversed(raw))
    args.output.with_suffix('.bin').write_bytes(samples)
    result = {'started_utc': started, 'sample_rate_hz': args.rate,
              'trigger': 'IO1 high; started_utc is arm time, not trigger time' if args.trigger_clock_high else 'unconditional',
              'sample_count': count, 'duration_s': count/args.rate,
              'format': 'chronological, one byte per sample, bit n = IOn',
              'mapping': {'IO1': 'Clock', 'IO2': 'Data'},
              'decode': f'Data sampled {round(args.rate * 0.00005) / args.rate * 1e6:g} us after Clock rising; high=1; byte grouping tentative',
              'analysis': analyze(samples, args.rate)}
    args.output.with_suffix('.json').write_text(json.dumps(result, indent=2)+'\n')
    summary = {k:v for k,v in result['analysis'].items() if k != 'frames'}
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
