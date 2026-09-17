# Unknown B2 bits versus sound — 2026-09-17

**Completed:** none of the four individual bit toggles produced a user-audible
change. Beeper-OFF tests were silent throughout; all four beeper-ON comparisons
were reported as the same steady tone throughout. All 23 serial/observer pairs
(including final restore) passed. No new bus errors or tagged-LED changes during
the sound comparisons were observed. Restored FF C7 BF, with beeper off.

| B2 toggle | Candidate | B3 FF: beep off | B3 7F: beep on |
|---|---|---|---|
| 04 | C3 | Silent | Same steady tone |
| 08 | CF | Silent | Same steady tone |
| 10 | D7 | Silent | Same steady tone |
| 80 | 47 | Silent | Same steady tone |

This tests one-bit changes from B2 C7, not every combination of the unknown
bits or longer-term effects. Listening cannot rule out small frequency/volume
differences below perception. No audio was recorded. See listening-results.json
for the user's reports and paired trial JSON files for electrical/LED evidence.

COM10 at 115200 baud; each transmitted raw frame followed by
`xiao_observer.check_leds(panel="main_panel", samples=5)`.
Sound observations are supplied by the user, not measured by the LED camera.

Reference B2 is C7. Toggle masks 04, 08, 10, 80 individually to obtain
C3, CF, D7, 47 respectively. All other bits remain fixed. B3 FF commands
beeper off; B3 7F commands beeper on. These patterns command all zones and
S1/S2 off, with MAINS on. No key presses are part of this test.

The OFF sequence was C7, C3, CF, D7, 47, C7, with B3 FF throughout.
The user confirmed it was **silent throughout**.

Each ON comparison uses reference, candidate, reference, then mute. The first
three states include 6.5 seconds of additional listening time after optical
observation and evidence saving. Actual stage times are bounded by the serial
and observer timestamps, not a precision audio clock. The camera checks five
fresh frames per stage; it cannot establish audio frequency or cadence.

Initial error counters: 6763 status mismatches, 162312 low-clock samples.
The helper verifies frame readback and within-trial error deltas; the
orchestrator additionally checks against these absolute starting counters.
