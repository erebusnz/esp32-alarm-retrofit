# Raw output-byte survey, 2026-09-17

Single-byte survey complete; see [full report](../../../raw-byte-survey.md).
COM10, 115200 baud. Each serial trial is followed by
`xiao_observer.check_leds(panel="main_panel", samples=3)` before the next frame.
The initial and all-off/all-on controls used five samples and all passed.

First pass: B2=00..FF with B3=FF, then B3=00..FF with B2=C7.
B1 remains FF to release keypad response slots. Values are physical wire bytes.
This tests 512 byte-position cases, not all 65,536 output-byte combinations.
Frames refresh continuously at the firmware's nominal 32 ms period. Trials run
in ascending order without baseline resets between values; history effects and
short/slow transients need follow-up, not assumptions of stateless behavior.

The user confirmed MAINS and ARMED both on at FFC7BF, enabling their missing
ON calibration samples. The resulting observer profile is version 181.
Existing error counters were 6763 mismatches and 162312 low-clock samples;
they were stable before testing. New increases invalidate a trial.

S2 was reported lit by the user during the first B2 block (00..0F).
No precise byte was synchronized to this report. S1 and S2 are not tagged in
main_panel and must not be presented as automated observations. Sound is also
not measured by this LED observer.

Files named B2-XX/B3-XX pair serial evidence with full observer output.
Null LED values mean unknown, never off or confirmed flashing. Later repeat
and verified trials resolve all 512 primary cases. The summary CSV identifies
the selected trial; original evidence is preserved. Calibration progressed
from profile 181 to 185 after user-established held OFF states with neighboring
indicators lit. The full report describes selected interactions and limits.
