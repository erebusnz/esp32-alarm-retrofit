"""Repeated passive capture buffers; HiZ/SUMP and divider wiring required."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
import time
import serial
from capture_keypad import analyze

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--buffers', type=int, default=20)
parser.add_argument('--rate', type=int, default=20000)
parser.add_argument('--label', default='startup')
args = parser.parse_args()
if not 1 <= args.buffers <= 20 or not 10000 <= args.rate <= 100000 or 100000000 % args.rate:
    parser.error('Invalid buffer count or sample rate')
if not args.label or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in args.label):
    parser.error('Label must contain lowercase letters, digits or hyphens')
root = Path(__file__).resolve().parents[1] / 'captures' / 'keypad'
folder = root / (args.label + '-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
folder.mkdir(parents=True, exist_ok=False)
rate, count = args.rate, 131072
print(f'Saving to {folder}', flush=True)
with serial.Serial('COM9', 115200, timeout=.5) as port:
    time.sleep(2)
    port.reset_input_buffer()
    port.write(bytes([0]*5 + [2]))
    if port.read(4) != b'1ALS':
        raise RuntimeError('SUMP identity check failed')
    def command(op, value):
        port.write(bytes([op]) + struct.pack('<I', value))
    for number in range(args.buffers):
        command(0x80, 100000000 // rate - 1)
        command(0x81, ((count//4 - 1) << 16) | (count//4 - 1))
        command(0x82, 0x38)
        for op in (0xC0, 0xC4, 0xC8, 0xCC):
            command(op, 0)
        started = datetime.now(timezone.utc).isoformat()
        port.write(b'\x01')
        port.flush()
        (folder / 'recording.armed').write_text(started+'\n')
        print(f'CAPTURING {number:02d} {started}', flush=True)
        raw = bytearray()
        deadline = time.monotonic() + count/rate + 10
        while len(raw) < count and time.monotonic() < deadline:
            raw.extend(port.read(min(16384, count-len(raw))))
        if len(raw) != count:
            port.write(b'\x00')
            raise RuntimeError(f'Incomplete capture {number}: {len(raw)}')
        samples = bytes(reversed(raw))
        stem = folder / f'capture-{number:02d}'
        stem.with_suffix('.bin').write_bytes(samples)
        analysis = analyze(samples, rate)
        result = {'started_utc': started, 'sample_rate_hz': rate,
                  'sample_count': count, 'duration_s': count/rate,
                  'mapping': {'IO1':'Clock', 'IO2':'Data'},
                  'format':'chronological; byte per sample; bit n=IOn',
                  'session_label':args.label,
                  'state_observation':'User action and indicator timing to be correlated separately',
                  'decode_offset_us':round(rate * 0.00005)/rate*1e6,
                  'analysis': analysis}
        stem.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps({'capture':number, 'pulse_counts':analysis['pulse_counts'],
                          'patterns':analysis['frame_counts']}), flush=True)
    port.write(b'\x00')
print('SESSION COMPLETE', flush=True)
