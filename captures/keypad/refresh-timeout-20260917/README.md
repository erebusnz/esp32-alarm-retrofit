# Refresh timeout experiment — 2026-09-17

**No automatic clearing was observed within one minute after refresh stopped.**
The keypad retained both lit and unlit display states. The user also confirmed
the beeper continued sounding after refresh stopped. An explicit new frame was
required to request a different output state in these tests.

## Display retention

Sent `FF 84 80` through COM10 at 115200 baud, continuously refreshed, and
confirmed all ten tagged LEDs on with `xiao_observer.check_leds(main_panel)`.
Sent firmware `stop` at 10:10:58.716 UTC. This disables the frame engine and
releases the Clock/Data transistor drivers; it does not send an all-off frame.

Every sampled LED remained on in these actual host-received camera windows:

| Seconds after stop command | Result |
|---|---|
| 0.58–1.83 | All ten on |
| 2.41–5.29 | All ten on |
| 19.48–22.18 | All ten on |
| 30.51–34.36 | All ten on |
| 60.40–67.53 | All ten on |

Frame count stayed **131824** from the stop acknowledgment through the final
status check at 68.49 seconds. No refresh frames were counted during this hold.
The `lit-15s` filename describes its nominal schedule; its actual first camera
frame arrived at 19.48 seconds. Timing summary records the actual windows.

Resumed with `FF E7 FF`; all ten LEDs then measured off. Stopped refresh again:
all stayed off in immediate samples and a later window ending about 15 seconds
after stop. Frame count stayed **131915**. No spontaneous reillumination was
observed in the sampled windows.

## Beeper retention

Resumed with raw `FF C7 7F` (beeper commanded on, zones/S1/S2 off, MAINS on),
observed the LEDs, allowed listening time, then stopped at 10:13:01.344 UTC.
Frame count stayed **132115**, including a status check about 56 seconds later.
The user subsequently reported **"sounding"** while refresh remained stopped.
This is a user listening observation, not a timestamped audio recording or an
exact beeper timeout measurement. The LED observer continued to see MAINS on
and the other nine tagged LEDs off.

## Interpretation and limits

- Outputs appear to latch the last received state over the tested interval;
  do not rely on loss of refresh to blank LEDs or silence the beeper.
- This establishes no observed timeout within the sampled minute, not proof
  that no longer timeout exists or that no brief blinking occurred between
  camera samples. Camera timestamps are host receipt times, not wire edges.
- `stop` can interrupt a frame; the experiment did not synchronize to a frame
  boundary or scope the released bus. Firmware STOP and stable frame counters
  establish that the frame engine stopped. No single-frame sufficiency or
  minimum refresh rate was tested.
- Every transmitted raw frame was checked with the required
  `xiao_observer.check_leds(panel="main_panel")`; all observations were conclusive.
- Error counters stayed at 6763 status mismatches and 162312 low-clock samples:
  **zero new errors**. No firmware was flashed or modified.

Restored continuous `FF C7 BF`: all zones off, MAINS/ARMED on (observed),
beeper commanded off. Original and final serial/observer evidence is saved in
this directory. The stop/status helper is `scripts/refresh_timeout_control.py`.
