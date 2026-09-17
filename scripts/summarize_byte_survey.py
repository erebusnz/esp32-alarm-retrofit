"""Summarize measured LEDs, preserving unknown states and exact trial coverage."""
import csv
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
names = [str(v) for v in range(1, 9)] + ['MAINS', 'ARMED']
rows = []
for position in (2, 3):
    for value in range(256):
        stem = f'B{position}-{value:02X}'
        for suffix in ('-repeat', '-verified'):
            if (root / (f'B{position}-{value:02X}' + suffix + '-observer.json')).exists():
                stem = f'B{position}-{value:02X}' + suffix
        optical = root / (stem + '-observer.json')
        electrical = root / (stem + '-serial.json')
        if not optical.exists() or not electrical.exists():
            continue
        obs = json.loads(optical.read_text(encoding='utf-8'))
        serial = json.loads(electrical.read_text(encoding='utf-8'))
        rows.append(dict(position=position, value=f'{value:02X}', trial=stem, wire=serial['wire'],
                         serial_ok=serial['ok'], profile=obs.get('profile_version'),
                         **{n: {True: 'ON', False: 'OFF', None: 'UNKNOWN'}[obs['leds'][n]] for n in names}))
with (root / 'summary.csv').open('w', newline='', encoding='utf-8') as output:
    writer = csv.DictWriter(output, fieldnames=['position', 'value', 'trial', 'wire', 'serial_ok', 'profile'] + names)
    writer.writeheader()
    writer.writerows(rows)
summary = {'trials': len(rows), 'coverage': {}, 'active_low_candidates': {}}
for position in (2, 3):
    selected = [r for r in rows if r['position'] == position]
    summary['coverage'][f'B{position}'] = len(selected)
    for led in names:
        known = [r for r in selected if r[led] != 'UNKNOWN']
        candidates = []
        if len({r[led] for r in known}) == 2:
            for bit in range(8):
                if all((r[led] == 'ON') == (not (int(r['value'], 16) & (1 << bit))) for r in known):
                    candidates.append(f'{1 << bit:02X}')
        summary['active_low_candidates'][f'B{position}/{led}'] = {
            'masks_matching_all_known_cases': candidates,
            'known': len(known), 'unknown': len(selected) - len(known)}
(root / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
print(json.dumps(summary, indent=2))
