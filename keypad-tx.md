# Bus Pirate keypad transmit harness

## ESP32 named output commands

The [ESP32 bench firmware](firmware/keypad_bench/keypad_bench.ino) accepts these
commands over its 115200-baud serial connection. Each starts continuous refresh:

| Command | Behavior |
|---|---|
| `mains Y` / `mains N` / `mains F` | MAINS on / off / software flashing |
| `s1 Y` / `s1 N` / `s1 F` | S1 on / off / software flashing; also contributes to ARMED |
| `s2 Y` / `s2 N` / `s2 F` | Independent S2 on / off / software flashing; also contributes to ARMED |
| `armed Y` or `led ARMED/S1 Y` | Legacy aliases for S1 only; also accept N/F |
| `beep` | Request a 100 ms beep |
| `beep 250` | Request a timed beep of 32–10000 ms |
| `beep Y` / `beep N` / `beep F` | Continuous / off / software pulsing |
| `led MAINS Y`, `led S1 F`, `led S2 N`, `led BEEP N` | Named targets also work with `led` |

Output names and Y/N/F states are case-insensitive. The physical active-low
masks are MAINS `0x2000`, S1 `0x0040`, S2 `0x4000`, and BEEP `0x0080`.
ARMED is the physical OR of S1 and S2, not an independent output or alarm
arming operation. Set both `s1 N` and `s2 N` to extinguish ARMED. A steady-on
S1 or S2 keeps ARMED lit even while the other flashes. `armed` and `armed/s1`
retain their original S1-only semantics for compatibility. All eleven directly
controlled LEDs (zones 1–8, MAINS, S1, S2) now have Y/N/F commands; ARMED is derived.

Zone selection, walking, and button feedback preserve named indicator settings
and their flashing. `keys`, `frame`, and `flashall` still set their own display
presets. F toggles every 500 ms on the shared software flash phase. A timed beep
temporarily overlays the existing BEEP setting and restores it afterward; another
timed beep restarts its duration, and `beep N` cancels it immediately. Key clicks
do not shorten an active timed beep. Timed requests take effect at 32 ms frame
boundaries, so audible durations are approximate. `stop` cancels a timed beep,
disables button feedback, and releases the bus; reset boots stopped. The
keypad latches outputs without refresh: `stop` does not physically clear LEDs
or silence a latched beep. Send `beep N` while refreshing to silence it.

These commands use the recorded continuous-refresh hardware mappings. The
S1/S2 named-command upload and validation are recorded below; timed-beep
duration accuracy has not been measured in this check.

2026-09-17 audit: added the missing independent `s2` / `led S2` Y/N/F target
using physical mask `0x4000`. S1 and the legacy `armed` aliases remain `0x0040`.
The source builds successfully for `esp32:esp32:esp32` with Arduino-ESP32
3.3.11 (282008 bytes flash, 22348 bytes static RAM); existing frame-engine and
key-reader compile-time checks pass. Uploaded to COM10 with esptool hash
verification. Live checks verified `s2 Y/N/F`, case-insensitive `led S2 y`,
and independent S1 control: S2 toggles ARMED with S1 off, while S1 on keeps
ARMED lit during S2 flashing. Serial sampling confirmed both flash phases;
the observer reported ARMED changing during the S2-only flash window.
No bus errors occurred after reboot. Restored FF C7 BF with S2 off and S1 on.
Evidence: [named-command checks](captures/keypad/s2-firmware-20260917).

[scripts/keypad_tx.py](scripts/keypad_tx.py) drives the existing transistor adapter through stock SPI, records simultaneous Data readback, and restores HiZ with the BP buffer supply off afterward. It is a finite experiment harness, not yet a permanent panel controller.

## Current connections

- IO6: Clock transistor drive; IO7: Data transistor drive.
- IO4: Data divider input; IO1: Clock divider input.
- IO5 CS unconnected. Original panel Clock/Data disconnected from test lines.
- External VOUT/VREF lead disconnected from alarm supply; BP internally enabled at 3.3 V / 50 mA.
- Scope CH1 Data / CH2 Clock. Scope setup/triggering is separate from this harness.
- Firmware 93aefde, COM8 ASCII terminal initialized, starting in HiZ; no other serial client using COM8. Python requires pyserial.

## Buffered zone refresh

The old burst-and-hold implementation left most of each second without frames and was visibly flickery. **Zone walks now refresh throughout each stage using a two-command look-ahead queue.** Each compact command contains up to two frames, with a device-side 19 ms delay after each frame. While the BP executes one command, the next is already queued; Python drains readback and replenishes the queue. There is no host dwell sleep.

The verified firmware terminal RX FIFO is only 128 bytes. Compact decimal commands and a queue depth of two stay below that limit. Do not queue arbitrary long eight-frame terminal strings: they can overflow that FIFO. Decimal and hexadecimal readbacks are both supported.

Preview without opening hardware:

```powershell
python scripts/keypad_tx.py --zone-walk --zones 2 5 7 --zone-repeats 3
```

Live run (use a new evidence filename):

```powershell
python scripts/keypad_tx.py --send --zone-walk --zones 2 5 7 --zone-repeats 3 --delay 5 --output captures/keypad/tx-zones257-buffered-next.json
```

Omit `--zones` for 1 through 8. `--zone-repeats` defaults to one. The selected zone is requested Y and other zones N, with the demonstrated ARMED/S1 background fields held fixed. The unexplained B2 08 remains clear. `QUEUE ZONE` marks when a stage enters the queue, slightly ahead of its physical execution; it is not an optical LED timestamp.

`--seconds-per-zone` currently chooses a frame count using the earlier 32.5 ms estimate (31 frames for one requested second). **The first buffered run measured about 1.3 seconds per 31-frame stage from host completion timestamps**, because command interpretation/output still adds overhead. Thus this is nominal dwell, not precise one-second timing. It removes the deliberate long idle period but does not guarantee gap-free 32 ms recurrence. Scope was unavailable during buffered validation; wire timing and visual flicker improvement remain unverified.

After the last zone it refreshes the all-zone-off baseline for eight frames, then cleans up. This mode needs no `--frame`, `--count`, `--phase-frames`, `--period-ms` or `--device-gap-ms` override: the plan reports its actual frame count.

| Selected zone | Requested wire frame |
|---|---|
| 1 | FF C7 BE |
| 2 | FF C7 BD |
| 3 | FF C7 BB |
| 4 | FF C7 B7 |
| 5 | FF C7 AF |
| 6 | FF C7 9F |
| 7 | FF C6 BF |
| 8 | FF C5 BF |

The earlier zone walk visually selected all eight zones correctly, but MAINS behaved unexpectedly. Its repeated 2/5/7 variant was flickery. Do not interpret those results as independent MAINS control.

## Arbitrary finite frames and short device batches

Default invocation without `--send` only prints a plan. `--frame` may repeat to provide phases; `--phase-frames` selects consecutive repetitions per phase. Frames are physical-wire bytes, inverted once to create NPN base-drive bytes. B1 must be FF, releasing the key-response slots.

```powershell
python scripts/keypad_tx.py --send --frame "FF C7 BF" --frame "FF E7 BF" --phase-frames 2 --count 8 --device-gap-ms 19 --output captures/keypad/tx-phases-next.json
```

This older one-command batch remains available, with at most eight frames and no look-ahead. Its frame recurrence was scope-measured at 32.4–32.6 ms. It demonstrated ARMED/S1 steady, MAINS and other LEDs off. Without `--device-gap-ms`, arbitrary frames use host scheduling; a 32 ms request failed correctly after a 47 ms terminal transaction. Do not use that host mode for sustained target-rate refresh.

## Release, readback and cleanup

Stock SPI retains its last MOSI bit. Wire frames ending in bit zero can hold Data low between frames; arbitrary runs reject them unless `--allow-held-low` is explicit. The explicit zone-walk preset includes this deliberate condition for zone 1 (BE). It does not implement a universal release mechanism. Do not press keys during these display tests. A complete sender needs post-frame release verified for every status.

All modes check returned B2/B3 against the request; a different B1 is logged as a possible key response. Readback proves wire levels, not LED interpretation. Buffered mode stops enqueueing on mismatch/error and drains already queued replies before cleanup; at most one look-ahead command normally remains. A single failed command can have partially executed before its response is examined.

JSON reserves a new filename before hardware use and preserves plans, terminal responses, received bytes, batch/stage host timestamps, errors and cleanup results. It never overwrites an existing capture. Host timestamps are not wire-edge timestamps. Ctrl-C triggers attempted supply-off/HiZ cleanup; a lost connection can prevent confirmation, which is prominently reported.

## Validation status

- Scoped single frame: 24 clocks at approximately 2 kHz, correct readback; approximately 1.04 ms byte-boundary intervals remain instead of approximately 0.50 ms.
- Eight-frame batch: all readbacks matched, scoped approximately 32.5 ms frame recurrence, joint LED response observed.
- Buffered 2/5/7 run: 31 frames per zone plus eight restore frames, **101 matching status readbacks**, no cleanup errors. First attempt stopped on decimal formatting; the parser was fixed and the repeat succeeded.
- Buffered scope calls returned USB I/O errors; no fresh waveform or clearing/flicker conclusion is available yet.
- Offline tests cover vectors, parser formats, FIFO bounds, queue replies and release assumptions. No firmware was flashed.

Full chronology and evidence: [command-bytes.md](command-bytes.md).
`n## ESP32 button feedback mode`n`nThe ESP32 bench firmware now accepts `keys` to start continuous refresh with button feedback. It decodes the released first-byte response using the pinned Micron reference mapping. Each recognized new press requests a 100 ms active-low B3 80 beep and holds its zone display until the next press. Keys 1–8 select their zone; 9 selects 8+1, 0 represents 10 and selects 8+2, * represents 11 and selects 8+3, # represents 12 and selects 8+4. Repeated reports of a held key are suppressed until 192 ms without that recognized key; a different recognized key is accepted immediately. Unknown command values are ignored. `stop` disables feedback and releases the bus; reset boots stopped. Display commands remain available while keys mode is active; the next key replaces the zone display.`n`nBuilt and flashed on COM10 with hash verification on 2026-09-15. Compile-time tests in scripts/test_key_reader.cpp exercise all 12 reference codes, ignored-bit variants, repeat filtering, timer wrap, unknown commands, and combination displays. The 14 reference-model tests passed. Initial live check: 72 frames, zero status mismatches, zero low Clock samples. Evidence: captures/keypad/esp32-button-mode-20260915-130027.json. Button mode was left running. Physical button feedback, held-key behavior, and source mappings beyond the previously measured keys still need user testing.`n
`n### Button feedback confirmed`n`nThe user confirmed the running button-feedback behavior was correct. This verifies the combined button-read, short-beep, and zone-display interaction on the physical keypad. No per-key test list or held-key/rapid-repeat observations were supplied, so those details remain uncharacterized. Firmware was left running in keys mode.`n
`n### Button-read regression — 2026-09-15`n`nThe user subsequently reported keys 1,2,4,5,8 not working and 9 selecting zone 3. This supersedes treating the earlier general confirmation as reliable decoding. Two serial captures were taken: button-debug-20260915-132401.json (idle) and button-debug-20260915-132517.json (requested 1–9, 0, *, # sequence; individual press identities not independently timestamped). Response bytes vary within apparent press groups, including unknown values and valid codes for other keys. For example a group includes C9/CB/CF, with CF decoded as key 3. This demonstrates ambiguous received data, not a justified replacement mapping. Status mismatches=31 and clock_low_at_sample=756 were already present at capture start and did not increase during the observed presses; these historical errors cannot be assigned to this failure. Current sampling is 50 us after the programmed Clock release, and matching output-status bytes does not validate keypad-driven response timing or voltage margins. The Rigol connection check found no USB scope. No decoder remapping or firmware change was made; signal/timing investigation needs a connected scope or additional on-device diagnostics.`n
`n### Scope-guided sampling change — 2026-09-15`n`nAfter the user corrected the CH1 physical probe to 10x, a stopped two-channel capture was taken while the user reported holding button 1: captures/keypad/scope-hold1-20260915.json. Data transitions in the response window occur about 40–60 us after Clock rises (10 us screen-sample spacing). The old 50 us sampling point falls in that transition region. This is evidence of inadequate sampling margin, not a complete diagnosis of every observed wrong key code.`n`nChanged FrameEngine sampling to 150 us after programmed Clock release (tick 8), and final Data release to tick 239 after the last sample. Clock edges and 32 ms frame recurrence are unchanged. Compile-time tests verify 24 samples, released key slots, sampling phase, final release, frame-boundary publishing, and stopped outputs; key-reader tests also pass. Built with Arduino-ESP32 3.3.11 and flashed on COM10 with hash verification. Initial 31 frames show zero status mismatches and zero low Clock samples; keys mode left running. Evidence: captures/keypad/esp32-sample150-start-20260915.json. Physical key retest remains pending; no key codes were remapped.`n
`n### Later sampling confirmed by user`n`nAfter the 150 us sampling firmware was uploaded and the previously failing keys were requested for retest, the user reported: "Perfect. Really tight and accurate." This confirms the button-feedback improvement in the physical retest and supports the sampling-margin diagnosis. No individual key log or long-duration reliability measurement was collected for this confirmation. Keys mode remains running.`n
