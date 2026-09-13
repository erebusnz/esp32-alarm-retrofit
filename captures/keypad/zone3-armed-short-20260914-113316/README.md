# Armed zone-3 short-over-EOL session

Three passive 12.5 kHz buffers, 10.48576 s each, 80 µs post-rising-edge data sampling. Each retained 326 complete frames (978 total). Approximately 0.96 s gaps separate buffers; this is not a continuous 31.46-second acquisition. Host start times are in each JSON.

User instructed to short zone 3 to common across its EOL resistor once on yellow capture light. After acquisition user reported zone 3 F; remaining LEDs and beeps were not freshly reported. No synchronized physical short timestamp was obtained.

| Buffer | Frame histogram |
|---|---|
| [00](capture-00.json) | FF C7 BF ×163; FF E7 BF ×163 |
| [01](capture-01.json) | FF C7 BF ×163; FF E7 BF ×163 |
| [02](capture-02.json) | FF C7 BF ×40; FF E7 BF ×40; FF C7 FF ×62; FF E7 FF ×62; FF C7 BB ×61; FF E7 BB ×61 |

In buffer 02, BF is last seen at 2.57528 s; FF first appears at 2.60728 s; BB first appears at 2.67128 s. These are frame-start offsets within buffer 02. FF and BB then alternate in groups, with FF last seen at 10.44656 s. The transition is inside a captured buffer, not a save gap.

B1 remains FF; B2 remains C7/E7. B3 changes from fixed BF to FF/BB. BF XOR FF = 40; BF XOR BB = 04; FF XOR BB = 44. Thus zone-3 bit 04 and S1/ARMED-associated bit 40 vary in opposite phases. Zone 3 F is user-confirmed; the other flashing indicator cannot be assigned without a new LED report. Normalized status becomes 3800/1800 (B3 FF) and 3844/1844 (B3 BB).

Raw .bin siblings preserve each buffer. This session records bus response during the planned armed short test; it does not yet compare armed open with armed short or identify tamper versus alarm semantics.

Subsequent full LED report: MAINS F, ARMED F, S1 F, S2 N, zone 3 F, all other zones N. A [fresh 100 kHz capture](../2026-09-14-armed-zone3-short-alarm-01.json) confirmed the same post-transition pattern set. This report was obtained after this session, not synchronized to its frame timestamps.


### User clarification: one immediate zone-3 short transition

The user clarified that the final full state — **MAINS F, ARMED F, S1 F, S2 N, zone 3 F, all other zones N** — was the only observed state transition and occurred immediately upon shorting zone 3. The earlier partial reports (zone 3 F, then S1 F / zone 3 F) described that same outcome, not a sequence of additional transitions. This clarification retrospectively labels the post-short portion of the transition recording.

The alternating B3 `FF` / `BB` values are captured phases within that one reported flashing state, not evidence of separate user-visible alarm transitions. “Immediately” is the user's timing observation; acquisition offsets do not measure the short-to-response latency because the physical short was not independently timestamped.
