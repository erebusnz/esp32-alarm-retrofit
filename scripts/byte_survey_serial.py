"""One bounded COM10 raw-frame trial; optical observation is done by xiao_observer.

Does not claim LED meanings from serial readback. Run under the survey orchestrator,
which must call check_leds(main_panel) before changing to the next trial.
"""
import argparse
import datetime
import json
import re
import time
from pathlib import Path

import serial

STATUS = re.compile(r'(RUN|STOP) frames=(\d+) status_mismatches=(\d+) clock_low_at_sample=(\d+) last_tx=([0-9A-F]+) last_rx=([0-9A-F]+).*pending=([0-9A-F]+)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('b2', type=lambda v: int(v, 16))
    parser.add_argument('b3', type=lambda v: int(v, 16))
    parser.add_argument('--initialize', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not all(0 <= v <= 255 for v in (args.b2, args.b3)):
        parser.error('Bytes must be 00..FF')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    event = {'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'wire': f'FF{args.b2:02X}{args.b3:02X}', 'transcript': []}
    with args.output.open('x', encoding='utf-8') as evidence:
        port = serial.Serial(port=None, baudrate=115200, timeout=0.08, write_timeout=1)
        port.dtr = False
        port.rts = False
        port.port = 'COM10'

        def command(value, dwell=0.08):
            port.write((value + '\n').encode('ascii'))
            port.flush()
            time.sleep(dwell)
            reply = port.read(8192).decode(errors='replace')
            event['transcript'].append({'command': value, 'reply': reply})
            if 'ERR' in reply:
                raise RuntimeError(reply)
            return reply

        def status():
            matches = STATUS.findall(command('status'))
            if not matches:
                raise RuntimeError('No valid bench status')
            state, frames, bad, low, tx, rx, pending = matches[-1]
            return dict(state=state, frames=int(frames), mismatches=int(bad),
                        clock_low=int(low), tx=tx, rx=rx, pending=pending)

        try:
            port.open()
            event['before'] = status()
            if args.initialize:
                command('stop')  # Disable key feedback and timed beep overlays.
            command(f'frame {args.b2:02X} {args.b3:02X}')
            if args.initialize or event['before']['state'] == 'STOP':
                command('start')
            time.sleep(0.35)
            after = event['after'] = status()
            before = event['before']
            if (after['state'] != 'RUN' or after['tx'] != event['wire'] or
                    after['rx'][-4:] != event['wire'][-4:] or
                    after['pending'] != event['wire'] or after['frames'] <= before['frames'] or
                    after['mismatches'] != before['mismatches'] or
                    after['clock_low'] != before['clock_low']):
                raise RuntimeError('Frame readback or bus-error delta failed validation')
            event['ok'] = True
        except BaseException as exc:
            event['ok'] = False
            event['error'] = repr(exc)
            if port.is_open:
                try:
                    command('stop')
                except Exception as cleanup:
                    event['cleanup_error'] = repr(cleanup)
        finally:
            port.close()
            event['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            json.dump(event, evidence, indent=2)
    print(json.dumps(event))
    return 0 if event['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
