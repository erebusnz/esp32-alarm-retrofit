# Keypad output references

Generated from [micron_reference.py](../../scripts/micron_reference.py), pinned to the source commit recorded in [JSON](keypad-outputs.json). [CSV](keypad-outputs.csv) provides the same overview for comparison.

Status is held at normalized 0x381F, which appears as C7 E0 on the inverted wire adapter. Drive bits are virtual GPIO output, MSB first: seven command bits followed by inactive output. Each key repeats twice; the third virtual frame is released. Full traces and the ignored-bit alternative are in the JSON.

| Key | Command | 7 command bits | Drive + release | Expected wire frame |
|---|---|---|---|---|
| idle | 0x00 | 0000000 | 00000000 | FF C7 E0 |
| 1 | 0x48 | 1001000 | 10010000 | 6F C7 E0 |
| 2 | 0x28 | 0101000 | 01010000 | AF C7 E0 |
| 3 | 0x18 | 0011000 | 00110000 | CF C7 E0 |
| 4 | 0x44 | 1000100 | 10001000 | 77 C7 E0 |
| 5 | 0x24 | 0100100 | 01001000 | B7 C7 E0 |
| 6 | 0x14 | 0010100 | 00101000 | D7 C7 E0 |
| 7 | 0x42 | 1000010 | 10000100 | 7B C7 E0 |
| 8 | 0x22 | 0100010 | 01000100 | BB C7 E0 |
| 9 | 0x12 | 0010010 | 00100100 | DB C7 E0 |
| * | 0x41 | 1000001 | 10000010 | 7D C7 E0 |
| 0 | 0x21 | 0100001 | 01000010 | BD C7 E0 |
| # | 0x11 | 0010001 | 00100010 | DD C7 E0 |

These are synthetic references, not newly measured outputs. The 24-bit frame combines the command with fixed panel status; it does not imply that the keypad drives all 24 bits. Long holds, multiple simultaneous keys, panic combinations and flash timing are not specified by this model.

Regenerate the JSON from the repository root:

    python scripts/micron_reference.py --output reference-data/micron/keypad-outputs.json keypad --status 0x381F

The model uses 60 ms virtual frame spacing so its literal >30 ms reset condition works. This is not the measured 32 ms bus cadence. See [the helper guide](../../micron-reference.md) for timing and polarity details.
