# Keypad raw-byte survey — 2026-09-17

All 256 physical-wire values were tested in each output-byte position on COM10:
**512 byte-position cases**, with `xiao_observer.check_leds(panel="main_panel")`
called separately for every trial before advancing to the next value.
After calibration corrections and exact-value repeats, every case has a known
result for all ten tagged LEDs. No new electrical readback or low-clock errors
occurred. These are steady-refresh observations, not an exhaustive test of all
65,536 B2/B3 pairs or every possible timing/history sequence.

## Measured mapping

Physical-wire zero activates the following outputs; one deactivates them.

| Byte | Mask | Effect | Evidence |
|---|---|---|---|
| B2 | `01` | Zone 7 | Optical, all 256 B2 values |
| B2 | `02` | Zone 8 | Optical, all 256 B2 values |
| B2 | `20` | MAINS | Optical, all 256 B2 values; combined-state checks |
| B2 | `40` | S2; also lights ARMED | ARMED optical; S2 user observations and held combined-state confirmation |
| B3 | `01` | Zone 1 | Optical, all 256 B3 values |
| B3 | `02` | Zone 2 | Optical, all 256 B3 values |
| B3 | `04` | Zone 3 | Optical, all 256 B3 values |
| B3 | `08` | Zone 4 | Optical, all 256 B3 values after six repeats |
| B3 | `10` | Zone 5 | Optical, all 256 B3 values |
| B3 | `20` | Zone 6 | Optical, all 256 B3 values |
| B3 | `40` | S1; also lights ARMED | ARMED optical; S1 user observations and held combined-state confirmation |
| B3 | `80` | Beeper | User reported sounding below `80`, silent above; retest on/off also reported |

ARMED follows `(B2 & 0x40) == 0 OR (B3 & 0x40) == 0` in the tested
combinations. Turning either S1 or S2 off alone therefore does not necessarily
turn ARMED off. S1 and S2 are independently selectable; no separate ARMED bit
was identified. This is an indicator behavior, not an alarm arming operation.

B2 masks **`04`, `08`, `10`, `80` showed no effect on the tagged LEDs** in the
full B2 sweep with B3=FF, or in all 16 combinations of those four bits with
B3=80 and the remaining B2 bits clear (all tagged LEDs lit). This does not
prove that those bits are unused for sound, internal state, or other timings.
In particular, B2 `08` is not required to follow zone 1 in these static tests.

**Sound follow-up:** each of those four bits was then toggled individually from
B2 C7 with the beeper off (B3 FF) and on (B3 7F). The user reported silence
throughout the off sequence and the same steady tone in all four
reference-candidate-reference on comparisons. No tagged-LED changes or new
bus errors occurred. [Sound-test evidence](captures/keypad/sound-bits-20260917/README.md).
This excludes a perceptible effect in these tests, not every combination or
possible audio/timing effect.

## Coverage and method

- B2 sweep: `FF 00 FF` through `FF FF FF`.
- B3 sweep: `FF C7 00` through `FF C7 FF`.
- 32 interaction cases: B2 in `84 87 A4 A7 C4 C7 E4 E7`, B3 in `80 BF C0 FF`.
- 16 further cases: all combinations of B2 masks `04 08 10 80`, B3 fixed at `80`.
- Initial, all-off, all-on, uncertainty repeats, held confirmation, and restore
  checks bring the recorded total to **608 paired serial/optical trials**.
- B1 is always FF: its eight response slots are released for the keypad.
  It was not swept or treated as an output command.
- COM10 runs at 115200 baud. Firmware `frame B2 B3` commands select raw wire
  output bytes; the serial link itself accepts ASCII commands, not bare binary.
- The bench firmware continuously refreshes each frame at its nominal 32 ms
  recurrence. The helper waits at least 350 ms after the frame command before
  status validation; command/read overhead adds further settling time.
- Ascending sweeps use three fresh camera samples per value. Controls and
  interaction cases use five, and final zone-4 repeats use ten. A 20-sample
  held check was also saved for an earlier MAINS ambiguity.
- No baseline reset occurs between adjacent sweep values. This characterizes
  the recorded sequence, not all histories or single-shot commands.
- The existing counters began at 6763 status mismatches and 162312 low-clock
  samples and stayed there. Validation checks absolute counters against these
  starting values, as well as requested/transmitted/received output bytes.

## Optical corrections and physical observations

The user established these held calibration states before samples were saved:
both MAINS/ARMED on at `FF C7 BF`; MAINS off with ARMED on at `FF 2F FF`;
ARMED off with MAINS on at `FF 4F FF`; zone 4 off at `FF C7 C9`; and MAINS off
with S1, S2 and ARMED all on at `FF A7 BF`. Final observer profile: 185.

Adjacent lit indicators raise an unlit region's measured brightness. This
produced intermediate readings rather than evidence of flashing. Original
unknowns remain in the evidence; exact-value repeat files resolve the sweep
and interaction uncertainties. The CSV selects the latest repeat/verified
trial and names its source. There are **zero known LED disagreements** with
the mapping across all saved trials, including original conclusive readings.

S1, S2 and sound were reported by the user; they are not among the ten tagged
LEDs. Reports during moving sequences are approximate block associations, not
exact timestamps. The user explicitly noted delayed typing during interaction
checks. The held `FF A7 BF` confirmation is tied to an exact frame: S1, S2,
ARMED on, MAINS off. The user also reported beep on then off during the
`49/4B` to `C8..CB` retests, consistent with B3 `80`.

## Limits and final state

**Refresh-loss follow-up:** all ten LEDs retained the all-on display through
camera samples received 60.4–67.5 seconds after stopping the frame engine, with
the frame counter unchanged. An explicit clear frame turned them off, and the
off display also persisted after stopping. The user confirmed the beeper kept
sounding with refresh stopped. [Refresh-timeout experiment](captures/keypad/refresh-timeout-20260917/README.md).
Treat outputs as latched over this interval; loss of refresh is not an off command.

This completes the single-byte-value survey and selected interactions. It does
not establish every possible pair, transient, autonomous flash rate, startup
state, long-term reliability, or audio characteristic. Short camera sampling
windows cannot rule out blinking between frames or slow changes. No separate
flash-mode byte was established. Camera exposure was not locked.

Restored `FF C7 BF`, continuous static refresh: all zones off, MAINS and ARMED
on (observed), beeper bit inactive, S1 selected and S2 inactive by the inferred
mapping. No firmware was flashed or changed by this survey.

## Evidence

- [Per-byte results CSV](captures/keypad/byte-survey-20260917/summary.csv)
- [Coverage and bit-model summary](captures/keypad/byte-survey-20260917/summary.json)
- [All-trial validation](captures/keypad/byte-survey-20260917/validation.json)
- [Trial evidence directory](captures/keypad/byte-survey-20260917)
- [Physical reports](captures/keypad/byte-survey-20260917/user-observations.json)
- [Serial helper](scripts/byte_survey_serial.py)
- [Summary generator](scripts/summarize_byte_survey.py)
- [Evidence validator](scripts/validate_byte_survey.py)
