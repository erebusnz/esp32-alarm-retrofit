# Micron Python reference helper

For measured byte meanings and state-by-state capture evidence, see [command-bytes.md](command-bytes.md). Synthetic reference outputs below are kept separate from hardware-confirmed associations.

[scripts/micron_reference.py](scripts/micron_reference.py) is an offline Python implementation of the protocol logic in [muxa/esphome-micron-alarm](https://github.com/muxa/esphome-micron-alarm/blob/d83a84e0819f472d2f1bed6c33d221a95613b7b7/components/micron/micron.cpp), using its [header constants](https://github.com/muxa/esphome-micron-alarm/blob/d83a84e0819f472d2f1bed6c33d221a95613b7b7/components/micron/micron.h). Source pinned on 2026-09-14 at commit `d83a84e0819f472d2f1bed6c33d221a95613b7b7`; attribution: muxa/esphome-micron-alarm contributors. It requires only the Python standard library and does not open serial ports, drive the keypad or change panel state.

## Generate reference data

All 12 key outputs plus idle are available as a [reference table](reference-data/micron/keypad-outputs.md), [CSV](reference-data/micron/keypad-outputs.csv) and [JSON with virtual drive traces](reference-data/micron/keypad-outputs.json). Regenerate the JSON with `python scripts/micron_reference.py --output reference-data/micron/keypad-outputs.json keypad --status 0x381F`. This command holds status constant, exercises two repeats through the source writer, and records release on the third virtual frame. It includes both alternatives for the ignored command-byte bit.

Commands below run from the repository root. Hex inputs require a `0x` prefix except three-byte frame strings. Global options such as `--output` and `--polarity` go **before** the subcommand.

```powershell
# One observed baseline phase: FF C7 E0 -> normalized status 0x381F.
python scripts/micron_reference.py generate --status 0x381F

# Change only zone 1's source-defined status bit to zero.
python scripts/micron_reference.py generate --status 0x381F --set zone1=0

# Change only the command: key 4, holding status constant.
python scripts/micron_reference.py generate --status 0x381F --key 4

# Independently toggle every status bit, then substitute every key.
python scripts/micron_reference.py --output reference-data/micron/sweep.json sweep --status 0x381F

# Interpret a captured frame through the reference model.
python scripts/micron_reference.py decode "6F C7 E0"

# Reinterpret all already-framed packets in a saved scope/BP metadata file.
python scripts/micron_reference.py --output reference-data/micron/key-3-decoded.json capture captures/keypad/key-3-20260913-233236/capture-00.json
```

`generate --set` accepts `zone1` through `zone5`, `s1`, `s2`, `m`, `beep1`, `beep2`, `beep3`, with values `0` or `1`. Repeat `--set` for multiple changes. For unknown fields, supply the whole `--status`. `--command` accepts any seven-bit decoded command; `--ignored-bit` preserves the first byte's eighth bit, which the source discards. Unknown key characters are rejected, rather than silently mapping to zero as in C++.

`sweep` generates a baseline and **28 independent cases**: all 16 status bits (including unnamed bits) and all 12 keys. Each case includes its controlled change, wire XOR, normalized bytes, wire bytes/bits and source field interpretation. Key cases also include seven virtual output bits followed by release, with the source repeat count and queue interval. These generated cases are mathematical references, not measurements.

The checked-in [sweep](reference-data/micron/sweep.json) uses normalized status `0x381F`. Expected inverted-wire first bytes with a zero ignored bit are:

| Key | Source command | Wire byte 1 |
|---|---|---|
| 1 | `48` | `6F` |
| 2 | `28` | `AF` |
| 3 | `18` | `CF` |
| 4 | `44` | `77` |
| 5 | `24` | `B7` |
| 6 | `14` | `D7` |
| 7 | `42` | `7B` |
| 8 | `22` | `BB` |
| 9 | `12` | `DB` |
| * | `41` | `7D` |
| 0 | `21` | `BD` |
| # | `11` | `DD` |

The first three match the predominant first bytes measured in our button tests. Other transient bytes remain visible as unrecognized commands; the helper does not coerce them into key codes.

## Polarity and field meaning

The core model consumes the logical bits supplied to `MicronDataProcessor::decode`, after any GPIO inversion and interface circuitry. Frame generation and capture interpretation default to a separate **inverted-wire adapter**:

```text
normalized bytes = each captured byte XOR FF
command = normalized byte 1 >> 1
status = normalized byte 2 << 8 | normalized byte 3
```

This adapter reproduces the known 1/2/3 values. It is an empirical mapping for our non-inverting resistor-divider captures, not proof of the other project's physical circuit polarity. `--polarity direct` bypasses it.

Output field names come from the upstream **five-zone Micron Lynx** implementation. They are deliberately not renamed as established indicators on our unidentified eight-zone keypad:

- Our measured zone 7 mask overlaps upstream `beep2` (`0x0100`). Do not interpret zone 7 activity as a verified beep command.
- Our measured zone 8 mask (`0x0200`) and parts of the candidate Mains field (`0x1000`) are unnamed upstream.
- Zone 1's observed additional `0x0800` change is not generated by toggling upstream `zone1` alone.
- Upstream `m` (`0x2000`) is not automatically equivalent to our MAINS label. The observed MAINS transition involved mask `0x3000` in byte-normalized status.
- Y/N/F are observations of LEDs over time, not a source enum. This helper exposes instantaneous booleans and timestamped transitions. It does not invent flash timing or translate F into one static bit.

`capture` preserves each frame's timestamp, returns pattern counts and decoded transitions, and lists rejected non-24-pulse groups. It **uses existing frame boundaries** from `analysis.frames`; it does not reprocess raw samples or apply the source's ISR timing. Original capture files are unchanged.

## Source timing and virtual replay

The `Processor` and `Component` classes model:

- MSB-first 24-bit reception; seven-bit command extraction and 16-bit status.
- An interrupt filter rejecting accepted-edge intervals **less than 100 µs**.
- A new frame only when integer-millisecond edge spacing is **greater than 30 ms** by default.
- Seven command output bits, then inactive output on the eighth edge; two frame repeats when dispatched by `Component.loop`.
- A FIFO command queue dispatched no faster than once every 240 ms.
- The source's connection test (`elapsed < 50 ms`), status clearing on timeout and command/status deduplication.
- Unsigned 32-bit timer subtraction; explicit zero initialization for deterministic runs.

Virtual output is the source GPIO drive boolean, not a physical Data voltage. The model does not simulate transistor inversion, wired bus arbitration, the keypad's actual response, or real-time Python GPIO operation. Source initialization/ESPHome registration, logging and callbacks are replaced by explicit return values; loop scheduling is supplied by the caller. With zero initialization, the source-style connection test can be true during the first 50 ms even without a packet.

**The source frame-gap rule is incompatible with our measured 32 ms repetition / roughly 20 ms inter-burst gap.** Literal replay can decode the first frame and then fail to reset for subsequent frames. The helper preserves this behaviour. Use `--frame-gap-ms 5` only as an explicit bench adaptation; it is not the upstream default. Do not silently change the reference to make the captures fit.

Replay JSON is an ordered array of events. Each has monotonic integer `time_us` and one of:

```json
[
  {"time_us": 0, "type": "press", "keys": "1"},
  {"time_us": 240000, "type": "loop"},
  {"time_us": 280000, "type": "edge", "data": 0}
]
```

`edge` is one selected interrupt edge with **normalized** Data, not a physical clock waveform. The C++ uses a falling-edge interrupt; this helper doesn't equate it with our physical rising edge without a polarity adapter. `press` only enqueues virtual commands. `loop` advances component processing. Simultaneous events are handled in file order. Nothing runs against wall-clock time or hardware.

```powershell
python scripts/micron_reference.py --output reference-data/micron/replay-source.json replay reference-data/micron/events.json
python scripts/micron_reference.py --output reference-data/micron/replay-bench.json replay reference-data/micron/events.json --frame-gap-ms 5
```

The supplied event fixture has three baseline frames 32 ms apart and a queued virtual key 1. Literal source timing receives one packet and starts one of the two requested writes; the bench gap adaptation receives three packets and completes both writes. This fixture isolates the timing mismatch; it does not predict panel behaviour when keys are sent.

## Verification

```powershell
python -m unittest discover -s scripts -p test_micron_reference.py -v
```

Tests cover known physical key vectors, all status values in both polarities, independent changes, timing boundaries, partial frames, glitch filtering, timer wrap, repeats/release, command scheduling, timeout/deduplication and saved zone captures. No instrument connection is needed.
