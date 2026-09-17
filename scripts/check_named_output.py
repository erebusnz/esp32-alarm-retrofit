"""Live named-command check; follow each call with xiao_observer.check_leds."""
import argparse
import datetime
import json
import time
from pathlib import Path

import serial
from byte_survey_serial import STATUS

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('command')
p.add_argument('--expect', nargs='+', required=True, help='Expected six-digit physical frames')
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
a.output.parent.mkdir(parents=True, exist_ok=True)
with a.output.open('x', encoding='utf-8') as f:
    event = {'command': a.command, 'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'replies': []}
    port = serial.Serial(port=None, baudrate=115200, timeout=0.05, write_timeout=1)
    port.dtr = False
    port.rts = False
    port.port = 'COM10'
    try:
        port.open()
        port.write((a.command + '\n').encode())
        time.sleep(0.15)
        event['ack'] = port.read(8192).decode(errors='replace')
        if 'ERR' in event['ack']:
            raise RuntimeError(event['ack'])
        seen = set()
        for _ in range(10 if len(a.expect) > 1 else 2):
            port.write(b'status\n')
            reply = port.readline().decode(errors='replace')
            event['replies'].append(reply)
            state, count, bad, low, tx, rx, pending = STATUS.findall(reply)[-1]
            if state != 'RUN' or tx not in a.expect or rx[-4:] != tx[-4:] or int(bad) or int(low):
                raise RuntimeError('Unexpected frame or bus error: ' + reply)
            seen.add(tx)
            time.sleep(0.15)
        if seen != set(a.expect):
            raise RuntimeError('Not all expected phases seen: ' + str(seen))
        event['seen'] = sorted(seen)
        event['ok'] = True
    except BaseException as exc:
        event.update(ok=False, error=repr(exc))
        if port.is_open:
            port.write(b'beep N\n')
    finally:
        port.close()
        json.dump(event, f, indent=2)
print(json.dumps(event))
raise SystemExit(0 if event['ok'] else 1)
