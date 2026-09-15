"""Finite ESP32 bench beep candidates; saves serial evidence and restores baseline."""
import datetime
import json
import re
import time
from pathlib import Path

import serial


def main():
    path = Path('captures/keypad') / ('esp32-beep-probe-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '.json')
    events = []
    with path.open('x', encoding='utf-8') as evidence:
        port = serial.Serial()
        port.port = 'COM10'
        port.baudrate = 115200
        port.timeout = 0.1
        port.write_timeout = 1
        port.dtr = False
        port.rts = False
        identified = False

        def command(text, dwell=0.15):
            started = time.monotonic()
            port.write((text + '\n').encode())
            port.flush()
            time.sleep(dwell)
            reply = port.read(port.in_waiting).decode(errors='replace')
            events.append(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), command=text, host_elapsed=time.monotonic()-started, serial=reply))
            print(text + ': ' + reply.strip(), flush=True)
            return reply

        def check(expected):
            reply = command('status')
            matches = re.findall(r'(RUN|STOP) frames=(\d+) status_mismatches=(\d+) clock_low_at_sample=(\d+) last_tx=([0-9A-F]+) last_rx=([0-9A-F]+)', reply)
            if not matches:
                raise RuntimeError('Missing bench status')
            state, frames, bad, low, tx, rx = matches[-1]
            if state != 'RUN' or tx != expected or rx[-4:] != expected[-4:] or int(bad) or int(low):
                raise RuntimeError('Unexpected readback: ' + reply)

        try:
            port.open()
            time.sleep(1)
            port.reset_input_buffer()
            reply = command('status')
            if 'status_mismatches=' not in reply or 'clock_low_at_sample=' not in reply:
                raise RuntimeError('Expected keypad bench firmware not identified')
            identified = True
            command('frame C7 FF')
            command('start')
            check('FFC7FF')
            time.sleep(3)
            # Hold B3 bit 7 low for different durations; zone marks each test.
            for name, frame, duration in [('zone 1: 100 ms', 'C7 7E', 0.1), ('zone 2: 450 ms', 'C7 7D', 0.45), ('zone 3: 1500 ms', 'C7 7B', 1.5)]:
                print('TEST ' + name, flush=True)
                marker = 'C7 ' + format(int(frame.split()[1], 16) | 0x80, '02X')
                command('frame ' + marker, 1.0)
                # Avoid adding a status round-trip to the requested pulse.
                command('frame ' + frame, duration)
                reply = command('frame ' + marker, 0.75)
                expected = 'FF' + frame.replace(' ', '')
                if 'last_tx=' + expected not in reply or 'last_rx=' + expected not in reply:
                    raise RuntimeError('Candidate readback missing: ' + reply)
                command('frame C7 FF')
                check('FFC7FF')
                time.sleep(3)
        except BaseException as exc:
            events.append(dict(error=str(exc)))
            raise
        finally:
            if identified and port.is_open:
                try:
                    command('frame C7 FF')
                    check('FFC7FF')
                except Exception as exc:
                    events.append(dict(restore_error=str(exc)))
                    print('RESTORE FAILED: ' + str(exc), flush=True)
            port.close()
            json.dump(dict(events=events, observation='Sound response pending user report; durations are host timings.'), evidence, indent=2)
            print('Evidence: ' + str(path), flush=True)


if __name__ == '__main__':
    main()
