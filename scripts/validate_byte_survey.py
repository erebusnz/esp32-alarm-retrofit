"""Compare all saved optical evidence with the inferred static LED bit model."""
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
disagreements = []
unknowns = []
errors = []
total = 0
for path in sorted(root.glob('*-serial.json')):
    obs_path = path.with_name(path.name.replace('-serial.json', '-observer.json'))
    if not obs_path.exists():
        errors.append(f'Missing observer: {path.name}')
        continue
    serial = json.loads(path.read_text(encoding='utf-8'))
    obs = json.loads(obs_path.read_text(encoding='utf-8'))
    b2, b3 = bytes.fromhex(serial['wire'])[1:]
    expected = {str(n + 1): not bool(b3 & (1 << n)) for n in range(6)}
    expected.update({'7': not bool(b2 & 1), '8': not bool(b2 & 2),
                     'MAINS': not bool(b2 & 0x20),
                     'ARMED': not bool(b2 & 0x40) or not bool(b3 & 0x40)})
    total += 1
    for led, value in obs['leds'].items():
        if value is None:
            unknowns.append({'trial': path.stem, 'led': led})
        elif value != expected[led]:
            disagreements.append({'trial': path.stem, 'led': led,
                                  'observed': value, 'expected': expected[led]})
    if not serial['ok'] or serial['after']['mismatches'] != 6763 or serial['after']['clock_low'] != 162312:
        errors.append(f'Bus validation failed: {path.name}')
result = dict(paired_trials=total, model_disagreements=disagreements,
              original_and_repeat_unknowns=unknowns, electrical_or_pairing_errors=errors)
(root / 'validation.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(dict(paired_trials=total, model_disagreements=disagreements,
                     unknown_readings=len(unknowns), errors=errors), indent=2))
raise SystemExit(bool(disagreements or errors))
