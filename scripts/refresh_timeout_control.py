"""Stop refresh or read status, preserving host timing and stopped frame count."""
import argparse
import datetime
import json
import time
from pathlib import Path

import serial
from byte_survey_serial import STATUS

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('command', choices=['stop', 'status'])
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
a.output.parent.mkdir(parents=True, exist_ok=True)
with a.output.open('x', encoding='utf-8') as f:
    event = {'command': a.command}
    port = serial.Serial(port=None, baudrate=115200, timeout=0.3, write_timeout=1)
    port.dtr = False
    port.rts = False
    port.port = 'COM10'
    try:
        port.open()
        event['sent_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        port.write((a.command + '\n').encode())
        port.flush()
        response = port.readline().decode(errors='replace')
        event['received_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        event['reply'] = response
        matches = STATUS.findall(response)
        if not matches:
            raise RuntimeError('Missing bench status')
        state, frames, bad, low, tx, rx, pending = matches[-1]
        event['status'] = dict(state=state, frames=int(frames), mismatches=int(bad),
                               clock_low=int(low), tx=tx, rx=rx, pending=pending)
        if state != 'STOP':
            raise RuntimeError('Refresh is not stopped')
        event['ok'] = True
    except BaseException as exc:
        event['ok'] = False
        event['error'] = repr(exc)
    finally:
        port.close()
        json.dump(event, f, indent=2)
print(json.dumps(event))
raise SystemExit(0 if event['ok'] else 1)
