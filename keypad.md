# Legacy alarm keypad reverse engineering

Status: investigation in progress. Measured signal characteristics and byte associations are recorded below; a complete protocol/interface specification is not yet verified. Related: [outputs and connectors](outputs-and-connectors.md).

Current consolidated byte/bit mappings, exact state comparisons, and evidence links: [command-bytes.md](command-bytes.md). This file retains the chronological experiment history; early setup notes describe the situation at that time.

Offline reference model: [micron-reference.md](micron-reference.md), [Python helper](scripts/micron_reference.py), and [generated controlled-change cases](reference-data/micron/sweep.json). This ports an external five-zone Lynx implementation for comparison; its field meanings are not automatically verified for this keypad. The measurement log below retains the original observations and hypotheses.

## Known connections

The user reports four connections. This table does not imply physical connector order.

| Label | Reported function | Verified details |
|---|---|---|
| +12V | Keypad supply | Actual voltage and current not measured |
| 0V | Supply return | Scope grounding suitability not yet confirmed |
| Data | Data signal | Levels, direction and encoding unknown |
| Clock | Clock signal | Levels, source and timing unknown |

The keypad is branded **Micron**, with no model marking reported. Original panel make/model, terminal order, wire colours and PCB markings are not yet recorded. The Data/Clock labels alone do not establish a standard protocol.

## Measurement setup

- Instrument identified on 2026-09-13: Rigol DS1104Z, firmware 00.04.05.SP1, USB connection through rigol-mcp.
- Ask the user to connect or move probes; wait for confirmation before measuring the requested signals.
- Proposed first connection: CH1 to Clock, CH2 to Data, both probes at 10×, DC coupling, probe ground clips to the same verified 0V reference.
- Before connection, confirm that bonding the alarm 0V to scope protective earth is appropriate. Scope channel grounds are common; do not attach them to Data, Clock or +12V.
- Record whether the keypad is connected to its original panel or powered alone, plus its supply arrangement and operating state for each capture.

## Investigation sequence

### Additional instrument: Bus Pirate

USB enumeration and terminal `i` query on 2026-09-13 confirmed:

- Bus Pirate 5 REV10; serial `2C35145F68A863E4`.
- Firmware main branch `93aefde`, built Apr 7 2026 11:23:36.
- COM8 terminal; COM9 binary interface; USB VID:PID `1209:7331`.
- Active mode: HiZ. Active binary mode: BPIO2 flatbuffer interface.
- Terminal startup required choosing ASCII mode. Serial connection closed after identification; no bus protocol or power output was enabled.

Intended use is passive Clock/Data logic capture after suitable input level conversion. No Bus Pirate probe connection has been requested or confirmed. The observed 13–14 V bus must not be connected directly to its I/O. Passive capture setup and input conditioning remain to be established.

### Capture plan

Proposed temporary receive-only adapter (not built or validated): one resistor divider per signal, 39 kΩ from the alarm signal to the sense node and 10 kΩ from that node to alarm 0V, preferably 1% resistors. Clock sense node would feed BP IO0; Data sense node would feed BP IO1. Join BP GND to alarm 0V. Ideal divider ratio is 10/49: 12 V becomes 2.45 V, 14 V becomes 2.86 V and 15 V becomes 3.06 V. Each divider loads the bus by approximately 0.29 mA at 14 V; verify this does not materially change the original signal.

The Bus Pirate IO buffers require a powered VREF/VOUT rail. Proposed configuration is its internal supply set to 3.3 V to power its own buffers, VOUT/VREF left externally unconnected, pull-ups disabled and both capture pins configured as inputs. Never connect VOUT/VREF to alarm +12V. Keep the Bus Pirate USB-powered while signal leads are attached.

Before attaching BP IO leads, ask the user to connect scope probes to both divider outputs and confirm the output levels and edges. Compare the original bus before/after loading. This adapter is for controlled bench capture of the measured signals; it provides no isolation or dedicated transient protection and is not the final field interface.

Hardware basis: [Bus Pirate 5 REV10 hardware documentation](https://docs.buspirate.com/docs/hardware/bp5rev10/hardware/) describes the VREF-powered buffers and the approximately 5 V limit imposed by other input circuitry.

1. Capture idle Clock and Data together; establish voltage levels, activity and approximate timing.
2. Resolve clock pulses, data transitions, burst boundaries and repetition intervals with shorter captures.
3. Compare idle traffic with one identified key press at a time, including press and release.
4. Determine framing, sampling edge, bit order and message meaning from repeated observations.
5. Establish signal direction, output topology and power demand before designing the replacement interface.

Keep observations separate from hypotheses. Do not connect either signal directly to ESP32 GPIO until electrical compatibility is established.

## Measurement log

### Indicator notation

User-defined shorthand: **F = flashing, Y = steady on, N = off**. S1 and S2 are separate indicators from numbered zones 1–8. Record MAINS and ARMED separately. A reported flashing state does not identify the LED's instantaneous phase at a sampled frame.

### Bus Pirate capture cue

The user prefers the Bus Pirate RGB status as the cue for pressing a test key. Verified against installed firmware commit `93aefde`, [logicanalyzer.c](https://github.com/DangerousPrototypes/BusPirate5-firmware/blob/93aefde/src/binmode/logicanalyzer.c): **red = armed, yellow = capture in progress, green = capture complete / dumping data**. For untriggered button tests, agree the key before starting; the user taps it once when the LEDs first turn yellow. Repeated capture buffers may cycle colours again; those later yellow intervals are not requests for more presses. For a power-on-triggered test, red is the appropriate cue to apply power because the instrument is waiting for the trigger.

### 2026-09-13: first traffic captures

The user confirmed ready after the requested CH1 Clock / CH2 Data connections, with 10× probes. They subsequently confirmed connection to the original panel and described LEDs flashing S1, Mains, Armed and S6, “all alarming.” Key activity during capture was not specified. Treat these as alarm-state traffic, not idle/disarmed traffic.

Raw paired screen-buffer samples: [baseline JSON](captures/keypad/2026-09-13-baseline.json). Each pair was read from the same stopped acquisition. These are 1200-point screen buffers, not full acquisition-memory exports.

| Capture | Timebase | Sample spacing | Vertical setup | Trigger |
|---|---|---|---|---|
| wide | 5 ms/div | 50 µs | Both 5 V/div, −5 V offset, DC, 10× | CH1 rising, 6 V; run then stop |
| fine | 200 µs/div | 2 µs | Both 2 V/div, −7 V offset, DC, 10× | CH1 rising, readback 2.4 V; single |
| burst | 2 ms/div | 20 µs | Both 2 V/div, −7 V offset, DC, 10× | CH1 falling, 6 V; single |

Observed:

- Clock and Data both swing from near 0 V to above 12 V. Wide-capture extrema: Clock 0.20–14.0 V; Data 0.20–13.2 V. Fine-capture extrema: Clock 0.56–13.68 V; Data 0.48–12.96 V. These are sampled extrema, not calibrated plateau measurements or supply-voltage measurements.
- Clock has pulse bursts separated by a long high interval. Within the fine capture, successive rising crossings of a 6 V analysis threshold are 500 µs apart: approximately 2 kHz during the burst.
- At that threshold, Clock is high for approximately 212 µs and low for approximately 288 µs in the fine capture. Slow edges or ringing can affect threshold-derived widths; occasional extra crossings require caution.
- Data changes approximately with falling Clock edges in the observed excerpts and remains unchanged over multiple clock pulses. The receiving sampling edge is not yet established.

Working hypotheses, requiring further captures:

- The wide capture is consistent with 24 clock pulses per burst and roughly 32 ms between bursts (about 12 ms of clock slots and 20 ms gap). Threshold recrossings in the coarse samples prevent treating a raw edge count as a reliable pulse count.
- Rising-edge sampling is a candidate because observed Data changes lie near falling Clock edges. No bit order, framing, message semantics, bus direction or output topology has been established.

The measured bus voltages preclude a direct ESP32 GPIO connection. Interface design remains pending.

### 2026-09-13: additional alarm-state captures

Setup unchanged physically. Two more single acquisitions used CH1 falling-edge trigger at 6 V, 5 ms/div, +25 ms horizontal offset, both channels 2 V/div with −7 V offset, DC coupling and 10× attenuation. Each screen buffer has 1200 samples spaced 50 µs apart. Saved data: [alarm-state JSON](captures/keypad/2026-09-13-alarm-state.json).

- Three complete bursts across these two acquisitions each contain **24 Clock low pulses**. Low-pulse detection uses below 4 V to enter, above 8 V to exit and at least two samples per pulse to reject brief threshold recrossings.
- Two complete consecutive bursts in the second acquisition start at approximately +0.05 ms and +32.05 ms: **32 ms repetition interval**. The approximately 0.5 ms clock period is consistent with the earlier fine capture.
- For an exploratory decode, Data is sampled two screen samples (100 µs) after Clock first exceeds 8 V on each rising edge. High is represented as 1, low as 0, using a 6 V Data threshold.

| Capture / complete burst | Observed bits, chronological order | Groups of eight, first bit treated as MSB |
|---|---|---|
| First / one | `11111111 10000111 00000000` | `FF 87 00` |
| Second / first | `11111111 10000111 00000000` | `FF 87 00` |
| Second / second | `11111111 10000111 10000000` | `FF 87 80` |

Byte grouping and polarity are analytical conventions, not verified protocol fields. Bit 17 in chronological one-based order differs between the two patterns. A relationship to LED flashing is a hypothesis only; there is no synchronized LED observation or field mapping yet. The actual receiver sampling edge, bus direction and whether one burst combines transmissions from multiple devices remain unknown.

Next comparison: capture a user-confirmed silenced/disarmed state and record exactly which indicators change. Do not infer LED bit assignments from this alarm state alone.

### 2026-09-13: divider output check

The user requested a check of their assembled adapter and confirmed proceeding after instructions to probe the divider outputs with 10× probes, ground clips on alarm 0V and BP inputs disconnected. Exact installed resistor values have not been independently verified.

Saved paired stopped captures: [divider check JSON](captures/keypad/2026-09-13-divider-check.json). Both channels were DC coupled, 1 V/div, −2 V offset, 10×. Trigger was CH1 falling at 1.5 V. Wide capture: 5 ms/div, +25 ms offset, 50 µs/sample. Fine capture: 200 µs/div, +1 ms offset, 2 µs/sample.

**Observed mapping is CH1 Data and CH2 Clock, opposite the requested mapping.** CH2 has successive falling edges 500 µs apart; CH1 remains unchanged across multiple clock slots.

| Observed signal | Wide sampled minimum / maximum | Fine sampled minimum / maximum |
|---|---|---|
| Data, CH1 | 0.12 / 2.60 V | 0.08 / 2.60 V |
| Clock, CH2 | 0.08 / 2.68 V | 0.04 / 2.68 V |

These sampled levels are consistent with successful attenuation for a 3.3 V logic input. Clock bursts and approximately 2 kHz within-burst timing remain visible. The fine capture shows brief threshold recrossings at rising edges; do not count these as extra clock bits. Full edge integrity and operation with the Bus Pirate attached remain to be verified. No simultaneous upstream/downstream comparison was taken, so loading of the original bus is not quantified. No BP signal lead connection is recorded yet.

### 2026-09-13: first Bus Pirate captures

The user confirmed **IO1 = Clock, IO2 = Data**, connected after the divider check. This supersedes the proposed IO0/IO1 assignment above. No new LED-state report accompanied the connection; the last reported state was alarming with flashing indicators.

The Bus Pirate remains in HiZ. Its binary interface was changed from BPIO2 to SUMP for this session without saving the preference. In HiZ the pins are inputs and pull-ups are disabled. SUMP automatically powers the IO buffers at 3.3 V while COM9 is open, then disables that supply on close. No protocol transactions were sent to the alarm bus. The SUMP identity reply was `1ALS`.

Capture utility: [capture_keypad.py](scripts/capture_keypad.py), requires Python and pyserial. It assumes HiZ/SUMP are already selected and the verified divider wiring is in place. It saves chronological samples (one byte per sample, bit n = IOn) and a tentative decode. The installed firmware's [SUMP implementation](https://github.com/DangerousPrototypes/BusPirate5-firmware/blob/93aefde/src/binmode/sump.c) uses a 100 MHz divider convention; its [dump implementation](https://github.com/DangerousPrototypes/BusPirate5-firmware/blob/93aefde/src/binmode/logicanalyzer.c) sends newest samples first, which the utility reverses.

| Capture | Duration | Complete interior bursts | Result |
|---|---|---|---|
| [100 ksample/s metadata](captures/keypad/2026-09-13-buspirate-baseline.json), [samples](captures/keypad/2026-09-13-buspirate-baseline.bin) | 1.31072 s | 39 | All 24 pulses |
| [200 ksample/s metadata](captures/keypad/2026-09-13-buspirate-baseline-200k.json), [samples](captures/keypad/2026-09-13-buspirate-baseline-200k.bin) | 0.65536 s | 18 | All 24 pulses |

Both captures show a 500 µs median within-burst rising-edge interval. The 100 ksample/s capture has a 32 ms median burst interval and a repeating four-message cycle:

```text
FF C7 E0
FF E7 E0
FF E7 80
FF C7 80
```

Data is sampled 50 µs after each Clock rising edge; high=1 and groups of eight are displayed MSB-first by convention. The second capture reproduces all four patterns. The first pattern occurred 10 times, second 10, third 10 and fourth 9 in the first capture. Boundary groups are excluded. These patterns differ from the earlier scope alarm-state patterns; indicator/state changes, electrical loading and decode differences have not yet been separated. Do not assign LED meanings yet.

A scope check with COM9 open was attempted using the last known probe mapping, but the scope remained waiting for a trigger and returned no waveform. Scope acquisition was then stopped. Loaded analog levels remain unverified; current probe placement needs confirmation before another scope check. Both serial ports were closed after acquisition, leaving the binary mode selected as SUMP.

### 2026-09-13: indicator state 01

The user supplied this explicit indicator state, superseding the earlier ambiguous description of “S6”:

| S1 | S2 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | MAINS | ARMED |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F | N | Y | Y | Y | Y | Y | F | N | N | F | F |

A fresh capture immediately after that report used IO1 Clock / IO2 Data at 100 ksample/s for 1.31072 s. Files: [metadata and tentative decode](captures/keypad/2026-09-13-indicators-01.json), [chronological samples](captures/keypad/2026-09-13-indicators-01.bin). All 39 complete interior bursts contained 24 clock pulses. The same four patterns were reproduced: `FF E7 E0` (10), `FF E7 80` (10), `FF C7 80` (10), `FF C7 E0` (9). Capture starts at an arbitrary phase of the repeating cycle.

Under the current MSB-first grouping, the variable masks across those patterns are byte 2 `0x20` and byte 3 `0x60` (bytes numbered 1–3); byte 1 is always `FF`. This is an observed bit variation, not an LED assignment. Four indicators are reported flashing but only three individual bits vary under this decode; direct one-bit-per-indicator mapping has not been demonstrated. A controlled change to one known indicator is needed to distinguish status fields from scan phases or other protocol fields.

### 2026-09-13: indicator state 02 — zone 1 off

The user reports the same state as 01 except **zone 1 changed Y → N**. S1=F, S2=N, zones 2–5=Y, zone 6=F, zones 7–8=N, MAINS=F, ARMED=F.

Capture: [metadata and decode](captures/keypad/2026-09-13-indicators-02.json), [samples](captures/keypad/2026-09-13-indicators-02.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; 39 complete interior bursts, all 24 pulses, median clock period 500 µs. Patterns pair by their existing cycle-variable bits as follows (not synchronized LED phase observations):

| State 01: zone 1 Y | State 02: zone 1 N | XOR |
|---|---|---|
| `FF C7 80` | `FF CF 81` | `00 08 01` |
| `FF C7 E0` | `FF CF E1` | `00 08 01` |
| `FF E7 80` | `FF EF 81` | `00 08 01` |
| `FF E7 E0` | `FF EF E1` | `00 08 01` |

All four patterns acquire **byte 2 mask `0x08` and byte 3 mask `0x01`** when zone 1 is reported off. Both bits changed 0 → 1. These correspond to chronological bits 13 and 24 with the current decode. This is a candidate zone-1-associated change, not proof that either bit directly drives the LED: two fields changed, and zone state versus display command or check bits remains unresolved. Reversing zone 1 to Y while preserving other indicators is the next control to test reproducibility.

### 2026-09-13: indicator state 03 — zone 1 reverted

The user confirmed zone 1 returned to Y, with other indicators unchanged from state 01. Capture: [metadata and decode](captures/keypad/2026-09-13-indicators-03.json), [samples](captures/keypad/2026-09-13-indicators-03.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 39 complete interior bursts contain 24 pulses, with a 500 µs median clock period.

The pattern set exactly matches state 01: `FF C7 80`, `FF C7 E0`, `FF E7 80`, `FF E7 E0`. Byte 2 `0x08` and byte 3 `0x01` both returned to 0. The Y → N → Y control therefore reproduces the association of zone 1's reported state with both bits. Their roles remain unassigned; this does not yet distinguish display data, zone status, redundancy or check bits.

Next control: leave zone 1 at Y and change zone 2 alone from Y to N to compare its associated bit changes.

### 2026-09-13: indicator state 04 — zone 2 off

The user reports zone 2=N, with zone 1=Y and all other indicators unchanged from state 01. Capture: [metadata and decode](captures/keypad/2026-09-13-indicators-04.json), [samples](captures/keypad/2026-09-13-indicators-04.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 40 complete interior bursts contain 24 pulses, with a 500 µs median clock period.

Patterns: `FF C7 82`, `FF C7 E2`, `FF E7 82`, `FF E7 E2`, each observed 10 times. Relative to state 01, every corresponding pattern has XOR **`00 00 02`**: only byte 3 mask `0x02` changes 0 → 1 (chronological bit 23). Byte 2 does not change in this test.

Working interpretation: byte 3 bits 0 and 1 are candidates for zone 1 and zone 2 state, respectively, with 1 associated with the LED reported off. Zone 1 additionally changed byte 2 `0x08`; zone 2 did not. This argues against assuming byte 2 is a simple copy of the same zone mask. No checksum or LED-command interpretation is established. Zone 2's reverse control remains pending.

Next comparison: restore zone 2 to Y and change zone 3 alone to N, leaving other indicators as in state 01. This tests the candidate sequential zone-bit layout while checking that zone 2's bit clears.

### 2026-09-13: indicator state 05 — zone 3 off

The user reports zone 3=N. Zone 2 restored to Y is inferred from the requested sequence; all other indicators are assumed unchanged from state 01. Capture: [metadata](captures/keypad/2026-09-13-indicators-05.json), [samples](captures/keypad/2026-09-13-indicators-05.bin); verification repeat: [metadata](captures/keypad/2026-09-13-indicators-05-repeat.json), [samples](captures/keypad/2026-09-13-indicators-05-repeat.bin). Both are IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s, with 39 complete 24-pulse bursts each and median clock period 500 µs.

The usual patterns are `FF C7 84`, `FF C7 E4`, `FF E7 84`, `FF E7 E4`: XOR **`00 00 04`** relative to corresponding state-01 patterns. Byte 3 `0x04` (chronological bit 22) changes 0 → 1, while zone 2's candidate `0x02` has cleared. Byte 2 remains unchanged from state 01. This supports the candidate sequential zone layout: zone n corresponds to byte 3 bit n−1, tested so far for zones 1–3, with 1 associated with off in these tests.

The first capture also contains one `FF C7 C4` frame, which differs from `FF C7 E4` by `0x20` in byte 3, outside the tested zone-3 bit. The repeat contains only the usual four patterns. Preserve the extra frame as observed; it could reflect flash-phase timing, another status change or acquisition/decoding behaviour, and is not assigned a cause. It also means byte 3 `0x20` and `0x40` are not invariably equal in the recorded data.

Next comparison: restore zone 3 to Y and change zone 4 alone to N, leaving all other indicators as in state 01.

### 2026-09-13: indicator state 06 — zone 4 off

The user explicitly reports zone 3=Y and zone 4=N; other indicators are unchanged by the test sequence. Capture: [metadata](captures/keypad/2026-09-13-indicators-06.json), [samples](captures/keypad/2026-09-13-indicators-06.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 39 complete bursts have 24 pulses, with a median clock period of 500 µs.

Patterns: `FF C7 88` (10), `FF C7 E8` (10), `FF E7 E8` (10), `FF E7 88` (9). Relative to corresponding state-01 patterns, XOR is **`00 00 08`**. Byte 3 `0x08` (chronological bit 21) changes 0 → 1 for zone 4 off, and zone 3's candidate `0x04` clears. Byte 2 remains unchanged from state 01. The sequential byte-3 mapping is now supported for zones 1–4; zone 1's additional byte-2 `0x08` association remains unexplained.

Next comparison: restore zone 4 to Y and change zone 5 alone to N, leaving all other indicators as in state 01.

### 2026-09-13: indicator state 07 — zone 5 off

The user explicitly reports zone 4=Y and zone 5=N; other indicators are unchanged by the test sequence. Capture: [metadata](captures/keypad/2026-09-13-indicators-07.json), [samples](captures/keypad/2026-09-13-indicators-07.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 39 complete bursts have 24 pulses, with a median clock period of 500 µs.

Patterns: `FF C7 90` (10), `FF C7 F0` (10), `FF E7 F0` (10), `FF E7 90` (9). Relative to corresponding state-01 patterns, XOR is **`00 00 10`**. Byte 3 `0x10` (chronological bit 20) changes 0 → 1 for zone 5 off, and zone 4's candidate `0x08` clears. Byte 2 remains unchanged from state 01.

The candidate byte-3 zone mapping now has controlled-change evidence for zones 1–5: masks `0x01`, `0x02`, `0x04`, `0x08`, `0x10`, respectively, with 1 associated with the indicator reported off in these tests. These observations do not establish whether the field represents underlying zone state or directly controls the LEDs. Zone 1's additional byte-2 `0x08` change remains unexplained.

Next comparison: restore zone 5 to Y, and if possible change zone 6 from F to a stable N or Y. Record its actual state and any other indicators that change; its flashing baseline cannot be treated as a steady bit value.

### 2026-09-13: zone 6 resistor attempts

The user reports that zone 6 continued flashing with 0 Ω, 4.7 kΩ and 9.4 kΩ resistors. No synchronized capture was taken for those individual configurations, and the final fitted resistance was not reported. This does not establish zone thresholds or the cause of flashing. A latched alarm or other status is a possibility, not a finding. Zone 6 remains F for subsequent comparisons.

### 2026-09-13: indicator state 08 — zone 7 on

The user reports zone 7=Y, changed from N. Zone 5 restored to Y is inferred from the requested sequence; zone 6 remains F and other indicators are assumed unchanged from state 01. Capture: [metadata](captures/keypad/2026-09-13-indicators-08.json), [samples](captures/keypad/2026-09-13-indicators-08.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 39 complete bursts have 24 pulses, with a median clock period of 500 µs.

Patterns: `FF E6 80` (10), `FF C6 80` (10), `FF C6 E0` (10), `FF E6 E0` (9). Relative to corresponding state-01 patterns, XOR is **`00 01 00`**. **Byte 2 `0x01` clears 1 → 0** when zone 7 changes N → Y (chronological bit 16). Byte 3's pattern set matches state 01, including cleared zone-5 candidate `0x10`.

This result does **not** follow the extrapolated zone-n → byte-3-bit-(n−1) rule for all eight zones. That sequential layout is supported only for zones 1–5 so far. Zone 7 instead associates with byte 2 `0x01`; it has not yet undergone a reverse control. No mapping for zone 6 or 8 is established, and the roles of byte 3's phase-varying `0x20`/`0x40` remain unresolved.

Next comparison: restore zone 7 to N and change zone 8 to Y, leaving other indicators unchanged, to test zone 8 and check that zone 7's candidate bit returns to 1.

### 2026-09-13: indicator state 09 — zone 8 on

The user explicitly reports zone 7=N and zone 8=Y; other indicators are unchanged by the test sequence. Capture: [metadata](captures/keypad/2026-09-13-indicators-09.json), [samples](captures/keypad/2026-09-13-indicators-09.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 40 complete bursts have 24 pulses, with a median clock period of 500 µs.

Patterns: `FF C5 80`, `FF C5 E0`, `FF E5 E0`, `FF E5 80`, each observed 10 times. Relative to corresponding state-01 patterns, XOR is **`00 02 00`**. **Byte 2 `0x02` clears 1 → 0** when zone 8 changes N → Y (chronological bit 15). Zone 7's byte-2 `0x01` returns to 1, consistent with its Y → N reversal. Byte 3's pattern set remains unchanged from state 01.

Current controlled-change associations, using the tentative MSB-first grouping:

| Indicator | Byte | Mask | Observed steady-state association | Control evidence |
|---|---|---|---|---|
| Zone 1 | 3 | `0x01` | Y=0, N=1 | Y → N → Y; byte 2 `0x08` also changed |
| Zone 2 | 3 | `0x02` | Y=0, N=1 | Off test; clears in subsequent zone-3 test |
| Zone 3 | 3 | `0x04` | Y=0, N=1 | Off test; clears in subsequent zone-4 test |
| Zone 4 | 3 | `0x08` | Y=0, N=1 | Off test; clears in subsequent zone-5 test |
| Zone 5 | 3 | `0x10` | Y=0, N=1 | Off test; clears in subsequent zone-7 test |
| Zone 6 | — | — | F persists | Unmapped |
| Zone 7 | 2 | `0x01` | Y=0, N=1 | N → Y → N; reversal combined with zone-8 change |
| Zone 8 | 2 | `0x02` | Y=0, N=1 | N → Y; reverse control pending |

These are associations with reported indicator states, not yet proven direct LED commands. Next control: restore zone 8 to N and check return to the original pattern set before moving to key presses or other indicators.

### 2026-09-13: indicator state 10 — zone 7 on, zone 8 off

The user explicitly reports **7=Y, 8=N**, matching state 08 rather than the original baseline. Other indicators are unchanged by the test sequence. Capture: [metadata](captures/keypad/2026-09-13-indicators-10.json), [samples](captures/keypad/2026-09-13-indicators-10.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 40 complete bursts have 24 pulses, with a median clock period of 500 µs.

Patterns are exactly the state-08 set: `FF C6 E0`, `FF E6 E0`, `FF E6 80`, `FF C6 80`, each 10 times. Compared with state 09, byte 2 `0x01` clears for zone 7=Y and `0x02` sets for zone 8=N. This reproduces the zone-7 association and provides the zone-8 reverse control, though the two indicators changed together. The current state is 7=Y, 8=N; do not label this as a return to state 01.

### 2026-09-13: indicator state 11 — baseline restored

After pausing to restore the original state, the user explicitly reports **7=N, 8=N**. Remaining indicators are assumed to match state 01 by context. Capture: [metadata](captures/keypad/2026-09-13-indicators-11.json), [samples](captures/keypad/2026-09-13-indicators-11.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 40 complete bursts have 24 pulses and median clock period 500 µs.

All four original patterns return, each 10 times: `FF C7 80`, `FF C7 E0`, `FF E7 80`, `FF E7 E0`. This exactly matches the state-01 pattern set. Relative to state 10, only byte 2 `0x01` sets again, providing another zone-7 reversal with zone 8 held N. The restored baseline can now be used for subsequent controlled tests.

### 2026-09-13: DC input experiment — transient MAINS Y

The user tested DC at the original panel's nominal 16.5 VAC input. An 18 V DC starting point had been suggested conditionally for a conventional bridge input; the actual applied voltage, current limit and rectifier topology were not confirmed. Replacement-board power design notes do not establish the original panel's circuit.

The user's final corrected observation is **MAINS starts Y, then changes to F after a few seconds**. This supersedes both the initial steady-Y report and the intervening N → F report. DC has therefore not been shown to clear the Mains indication persistently.

A capture completed after the initial report but before these corrections: [metadata](captures/keypad/2026-09-13-indicators-12.json), [samples](captures/keypad/2026-09-13-indicators-12.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 40 complete bursts contain 24 pulses, with a 500 µs median clock period. Each original pattern occurs 10 times: `FF C7 80`, `FF C7 E0`, `FF E7 80`, `FF E7 E0`.

The capture was not synchronized to startup or the visible Y → F transition. Its pattern set matches the flashing baseline, so it cannot be used as a confirmed MAINS Y capture or to assign a Mains bit. Delayed missing-AC detection is a hypothesis; supply sag or another fault has not been excluded. A controlled startup capture and power measurements would be needed to distinguish these possibilities.

The user subsequently confirmed testing **18 V DC and then 19 V DC**. At both settings MAINS changed Y → F after a few seconds, while the bench supply remained in **constant-voltage (CV) mode throughout**. This provides no evidence of bench-supply current limiting and strengthens the missing-AC-transition hypothesis, but does not prove the detection circuit or verify internal regulated rails. Further increasing DC voltage is not justified as a way to clear the indication. Stable operation from the specified isolated 16.5 VAC source would provide a more useful comparison; obtain a fresh indicator report and capture after any power-source change.

### 2026-09-13: indicator state 13 — transformer-powered MAINS Y

The user reports MAINS=Y using the powered transformer. Other indicators were not freshly confirmed. Capture: [metadata](captures/keypad/2026-09-13-indicators-13.json), [samples](captures/keypad/2026-09-13-indicators-13.bin). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s.

**This capture is not valid for message interpretation.** The analyzer found 843 Clock rising edges and irregular groups of 1–23 pulses, with no expected 24-pulse interior group. Its emitted bit strings and hex groups must not be treated as valid messages. A 500 µs median short edge interval remains visible, but framing is inconsistent with earlier captures. Electrical levels, grounding, capture integrity or changed signalling need investigation before decoding; no cause is established.

The reported MAINS=Y on AC, compared with delayed F at 18/19 V DC, further supports an AC-sensitive detection mechanism. It does not identify a bus bit. Next step: ask the user to connect 10× scope probes to Clock and Data divider outputs, grounds at alarm 0V, to verify levels with AC power and BP connected. Neither AC input terminal is the scope ground reference.

### 2026-09-13: power interruption and battery startup capture

After the AC experiment, the user reported all lights going out while a multimeter still indicated approximately 16 VAC. Measurement location and cause were not confirmed. A ground loop had been suspected, but neither grounding damage nor a failed board was established. The user subsequently restored battery-input power. The [battery check capture](captures/keypad/2026-09-13-battery-check.json) again produced 39 complete 24-pulse messages with the original four patterns; [raw samples](captures/keypad/2026-09-13-battery-check.bin). Thus keypad communication resumed on battery, without establishing the condition of the AC power circuitry.

At the user's request, [capture_keypad_startup.py](scripts/capture_keypad_startup.py) recorded repeated 6.5536 s buffers at 20 ksample/s, keeping COM9 and the internal buffer supply active between buffers. See [startup session notes](captures/keypad/startup-20260913-231735/README.md) and the adjacent raw/decoded capture files. There are download/rearm gaps; this is not an uninterrupted stream. The user reported MAINS F during acquisition; the visible transition was not precisely timestamped.

Two similar startup sequences were recorded, followed by the usual flashing baseline. After initial transients, the early stable frame pair is **`FF D7 E0` / `FF D7 80`**. Later it changes to the known `FF C7 80`, `FF C7 E0`, `FF E7 80`, `FF E7 E0` set. Buffer 05 captures that change between frame starts at 2.11015 s (`D7`) and 2.14210 s (`E7`).

**Candidate Mains-related field:** byte 2 mask `0x30` is `0x10` in the early stable interval and alternates `0x00`/`0x20` in the later interval. This is consistent with the reported MAINS Y → F behaviour. It does not yet establish direct LED control, a dedicated flash bit or causality: other startup states were not held constant or visually logged. The 23-pulse startup group and other initial transient frames remain undecoded.

### 2026-09-13: controlled battery startup — 10.49-second capture

The user requested a clearer sequence: panel off, user ready, capture armed, assistant requests power-on, then user reports MAINS F. This sequence was followed. A single IO1-high-triggered capture waited for startup and recorded 131072 samples at 12.5 ksample/s (10.48576 s), without inter-buffer gaps. COM9 closed normally after completion. Files: [metadata and decode](captures/keypad/2026-09-13-startup-controlled-01.json), [chronological samples](captures/keypad/2026-09-13-startup-controlled-01.bin).

All **324 complete interior bursts** contain 24 pulses. Sampling resolution is 80 µs; Data is read one sample (80 µs) after detected Clock rising edges. The reported 480 µs median clock interval is quantization of the approximately 500 µs clock, not evidence of a changed bus rate. Burst spacing remains approximately 32 ms.

After initial transient frames, byte 2 stays `D7` from frame start **0.64000 s through 3.87176 s**. The next frame at **3.90376 s** has `E7`, followed by the established `C7`/`E7` alternating sequence. Early stable messages are `FF D7 E0` / `FF D7 80`; later messages match the original flashing baseline, with one additional `FF E7 C0` phase variant. Times are relative to the hardware-triggered sample window, not exact application of battery power or a synchronized visual LED timestamp.

This reproduces the candidate Mains-associated transition about **3.9 seconds after the Clock-high trigger**. Byte 2 mask `0x30` goes from stable `0x10` to alternating `0x00`/`0x20`. The final F state is user-confirmed, and the early Y association follows the reported startup behaviour; exact LED timing and exclusive ownership of these bits remain unproven.

### 2026-09-13: first button test — key 1

The requested action was a single short tap of `1` after the recording cue. The user reported **an immediate beep followed, after some seconds, by a long beep**. No further digits were requested and indicator changes were not reported.

Capture: [metadata](captures/keypad/2026-09-13-key-1-01.json), [samples](captures/keypad/2026-09-13-key-1-01.bin), IO1 Clock / IO2 Data, 10 ksample/s, 13.1072 s. All 408 complete interior bursts have 24 pulses. Sample spacing is 100 µs, and the decoder's nominal 50 µs offset rounds to zero samples at this rate; transient values require higher-rate verification.

The usual first byte `FF` changes during two separated activity groups:

- First group begins at 9.8237 s with `67 E7 E0`, followed by frames beginning `6F`, interspersed with ordinary `FF` traffic. Examples include `6F 67 00`, `6F E7 80`, `6F 47 00`, `6F C7 E0`.
- Second group begins at 12.7995 s, about **2.98 seconds later**, again with `6F` frames, then `27 C7 E0`, `27 E7 E0`, `27 E7 80` in the final analyzed frames. The capture ends during this activity.

The two-group timing is consistent with the reported immediate and delayed long beeps, but the individual beep edges were not recorded. Incomplete-entry timeout or rejection is a hypothesis for the delayed beep, not a verified panel behaviour. Byte 1 carries activity associated with this test, but `6F`, `67` and `27` are not yet assigned as key codes, beep commands or bus-direction fields.

A subsequent [100 ksample/s capture](captures/keypad/2026-09-13-key-1-followup.json), [samples](captures/keypad/2026-09-13-key-1-followup.bin), contains 40 complete 24-pulse frames and exactly the original four `FF`-prefixed patterns. Thus the changed traffic was transient and baseline traffic subsequently returned. Further individual-key comparisons should include several seconds after the tap to capture the delayed feedback.

### 2026-09-13: button test — key 2

The requested action was one short tap of `2`. The user reported **beep, pause, then long beep**, matching the qualitative feedback for key 1. Capture: [metadata](captures/keypad/2026-09-13-key-2-01.json), [samples](captures/keypad/2026-09-13-key-2-01.bin), 10 ksample/s, 13.1072 s, IO1 Clock / IO2 Data. All 408 complete interior bursts have 24 pulses.

Byte 1 first changes at **11.4091 s**, with three `87` frames, followed mostly by `AF` through 11.9531 s, with one `A7`. The remaining analyzed frames return to the ordinary `FF` baseline. This differs from the key-1 activity (`67`, predominantly `6F`, then `27`), supporting a key-associated role for byte 1, without yet identifying a complete key-code field. `87 67 00` also has a byte-2 high-bit clearing and byte-3 zero similar to a transient in the key-1 capture; association with beep control remains a hypothesis.

Only about 1.7 seconds remained after the first changed frame, so the reported delayed long beep was **not reliably captured or time-correlated**. The same 100 µs sampling / zero-sample decoder offset limitation applies. Use a longer capture session for the next test to allow for user reaction time plus the delayed feedback, and verify candidate codes at a higher rate before final assignment.

### 2026-09-13: button test — key 3 and delayed feedback

The user was cued to tap `3` once and reports **beep then long beep**. [Session notes and captures](captures/keypad/key-3-20260913-233236/README.md) cover three 10.48576 s windows at 12.5 ksample/s, with approximately 0.96 s download/rearm gaps. Each window has 326 complete 24-pulse frames, 978 total. Data is decoded 80 µs after detected Clock rising edges.

In buffer 00, **byte 1 is `CF` for 29 consecutive frames**, from 5.89408 through 6.79008 s, then returns to `FF`. Most frames retain the ordinary status patterns. One early frame is `CF 67 60`.

In buffer 01, byte 1 remains `FF`, but 14 consecutive frames from 3.01928 through 3.43528 s have **byte 2 `47`/`67` and byte 3 `00`/`60`**: mask `0x80` is cleared in both bytes relative to corresponding baseline phases. These frames occupy approximately 0.448 s including the final frame's slot. Their start is about 8.58 s after the first `CF` frame using software start timestamps and sample offsets. This is consistent with delayed beep-related control separate from the key-associated first byte; neither exact sound timing nor signal direction was measured. The earlier key-1 two-group separation does not establish a universal three-second timeout.

The final buffer returns to baseline traffic, apart from occasional previously seen byte-3 `C0` phase variants. Current key-associated byte-1 observations:

| Requested key | Predominant non-idle byte 1 | Other observed values / limits |
|---|---|---|
| 1 | `6F` | `67`, `27`; coarse short capture |
| 2 | `AF` | `87`, `A7`; delayed-beep interval missed |
| 3 | `CF` | 29 consecutive frames; separate later control change captured |

These are empirical associations, not final key codes. A matrix encoding, press/release flag, response timing or bidirectional bus behaviour has not been established.

### 2026-09-14: external implementation as a reference

At the user's request, an offline Python helper was created from the protocol logic and constants of `muxa/esphome-micron-alarm`, pinned to commit `d83a84e0819f472d2f1bed6c33d221a95613b7b7`. See [reference documentation](micron-reference.md) for commands, source links and differences. No hardware was driven during this work.

An inverted-wire adapter gives **command = ((wire byte 1 XOR FF) >> 1)** and **status = ((wire byte 2 XOR FF) << 8) | (wire byte 3 XOR FF)**. Predominant observed first bytes `6F`, `AF`, `CF` become source key codes `48`, `28`, `18` for 1, 2, 3. The [key-3 reinterpretation](reference-data/micron/key-3-decoded.json) identifies all 29 `CF` frames as key 3; original captures are preserved.

The helper generates all status-bit changes and all 12 key references independently, can reinterpret our capture metadata, and models timestamped receive/write/queue/timeout behaviour. Its strict source frame-gap threshold (>30 ms between accepted edges in integer milliseconds) fails to delimit our roughly 20 ms gaps; a separate explicit 5 ms override is available for bench simulations. Both versions of a deterministic three-frame experiment are saved under [reference-data/micron](reference-data/micron).

The upstream component exposes five zone masks. Its `beep2` overlaps our zone-7 association and some observed bits have no upstream names, so these labels remain reference-only. Reference data does not settle the eight-zone layout or the meaning of flashing indicators. Thirteen tests cover golden key values, status round trips, timing boundaries, filtering, virtual command repeats, queue/timeout behaviour and saved controlled-zone changes.

All 12 individual key outputs plus idle were subsequently generated using the helper's `keypad` command: [table](reference-data/micron/keypad-outputs.md), [CSV](reference-data/micron/keypad-outputs.csv), [JSON](reference-data/micron/keypad-outputs.json). These include 7-bit commands, virtual two-frame repeats and release, and 24-bit reference frames with normalized status fixed at `0x381F`. No hardware output was performed. A fourteenth test validates all keys, both ignored-bit alternatives, repeat completion and the released frame.

### 2026-09-14: disarmed baseline after reset attempt

The user attempted a factory reset and subsequently reports the panel **disarmed**. The reset procedure and successful restoration of factory defaults have not been verified. Treat this as a new experimental baseline, separate from earlier tests.

| S1 | S2 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | MAINS | ARMED |
|---|---|---|---|---|---|---|---|---|---|---|---|
| N | N | Y | Y | Y | Y | Y | F | N | N | F | N |

The Bus Pirate was found in HiZ/BPIO2; the first capture attempt failed its SUMP identity check and produced no waveform file. The interface was returned to SUMP without saving the setting, then capture succeeded with the existing IO1 Clock / IO2 Data connections.

Files: [metadata](captures/keypad/2026-09-14-disarmed-baseline-01.json), [samples](captures/keypad/2026-09-14-disarmed-baseline-01.bin), [reference-model interpretation](reference-data/micron/disarmed-baseline-01.json). At 100 ksample/s for 1.31072 s, all 39 complete bursts contain 24 pulses, with median clock period 500 µs.

Patterns: `FF C7 C0` (10), `FF C7 E0` (10), `FF E7 E0` (10), `FF E7 C0` (9). Command remains idle. **Wire byte 3 `0x40` is now always 1**, whereas it varied in the earlier flashing-S1/ARMED baseline. After inversion, source field `s1` (`0x0040`) is therefore always false, consistent with the reported S1=N. Byte 3 `0x20` and byte 2 `0x20` still vary. ARMED and S1 both changed from F to N, so this comparison alone does not assign a separate ARMED field or establish the exact flashing-bit layout.

### 2026-09-14: armed baseline — all numbered indicators off

After attempting to re-arm, the user reports **MAINS=F, ARMED=Y, S1=Y, S2=N, zones 1–8=N**. S2=N was confirmed in a follow-up for this capture.

Files: [metadata](captures/keypad/2026-09-14-armed-baseline-01.json), [samples](captures/keypad/2026-09-14-armed-baseline-01.bin), [reference interpretation](reference-data/micron/armed-baseline-01.json). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; 39 complete 24-pulse bursts, median clock period 500 µs.

Only two patterns occur: **`FF C7 BF`** (20) and **`FF E7 BF`** (19). Inverted normalized status values are `0x3840` and `0x1840`; command is zero. Relative to the preceding disarmed baseline:

- Wire byte 3 bits `0x01`–`0x10` are now all 1, consistent with the established zone 1–5 off associations.
- Wire byte 3 `0x20` stops varying and remains 1. This supports **zone 6 associated with byte 3 `0x20`**, with raw 1 for off, but multiple indicators changed together so this is not an isolated zone-6 control.
- Wire byte 3 `0x40` becomes consistently 0, decoding to upstream `s1=true`, consistent with S1=Y. ARMED also changed to Y, so the same ambiguity about a separate ARMED bit remains.
- Wire byte 2 `0x01` and `0x02` remain 1, consistent with zones 7 and 8 off.
- The only varying bit in this capture is wire byte 2 `0x20`, consistent with MAINS being the only reported flashing indicator. S2=N also matches upstream `s2=false` (normalized mask `0x4000` clear). An instantaneous waveform bit is not itself proof of the visible flash rate or mechanism.

This state gives supporting evidence for the complete candidate numbered-zone layout: zones 1–6 at byte 3 masks `0x01`–`0x20`, zones 7–8 at byte 2 masks `0x01`–`0x02`. Physical inputs versus displayed zone states still need to be distinguished; arming may change how the keypad displays zones.

### 2026-09-14: alarm triggered on zone 6

The user reports triggering the alarm on zone 6 from the preceding armed state:

| S1 | S2 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | MAINS | ARMED |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F | N | N | N | N | N | N | F | N | N | F | F |

Files: [metadata](captures/keypad/2026-09-14-zone6-alarm-01.json), [samples](captures/keypad/2026-09-14-zone6-alarm-01.bin), [reference interpretation](reference-data/micron/zone6-alarm-01.json). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 39 complete bursts have 24 pulses, median clock period 500 µs.

Patterns: **`FF E7 FF`** (10), **`FF E7 9F`** (10), **`FF C7 9F`** (10), **`FF C7 FF`** (9). Byte 1 remains idle. Byte 2 still alternates `C7`/`E7`, and its zone-7/8 bits remain 1. Byte 3's low five bits remain 1, consistent with numbered indicators 1–5 off.

Relative to the steady armed state's byte 3 `BF`, byte 3 now alternates `FF`/`9F`. Its candidate zone-6 bit **`0x20` changes from steady 1 to varying 0/1**, consistent with 6=N → F. Its source S1 bit **`0x40` changes from steady 0 to varying 0/1**, consistent with S1=Y → F. Both bits vary together in these frames. This adds controlled alarm-event evidence for the zone-6 association, but their joint change does not independently separate the zone-6 and S1 assignments. ARMED also changes Y → F and remains correlated with S1; no separate ARMED field has been established.

### 2026-09-14: disarmed after zone-6 alarm

Following the requested disarm test, the user reports MAINS=F, ARMED=N, S1=N, S2=N, zones 1–5=Y, zone 6=F, zones 7–8=N. No additional wiring change was reported. Files: [metadata](captures/keypad/2026-09-14-disarmed-after-zone6-alarm-01.json), [samples](captures/keypad/2026-09-14-disarmed-after-zone6-alarm-01.bin), [reference interpretation](reference-data/micron/disarmed-after-zone6-alarm-01.json). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; 39 complete 24-pulse bursts, median clock period 500 µs.

The pattern set **exactly returns to the earlier disarmed baseline**: `FF E7 C0` (11), `FF C7 C0` (10), `FF C7 E0` (10), `FF E7 E0` (8). Unequal counts reflect the sampled phase/timing and do not change the pattern-set match.

Zone 6 still flashes while ARMED and S1 are off. In the corresponding traffic, wire byte 3 **`0x20` still varies while `0x40` stays 1** (normalized source S1=false). This separates the zone-6 flashing-associated bit from S1/ARMED activity and further supports the zone-6 `0x20` mapping. S1 and ARMED remain mutually correlated, so this test does not distinguish their encoding. The persistence of zone-6 flashing after disarm does not alone distinguish stored alarm memory, input/tamper condition or another fault; its underlying cause remains unresolved.

Next useful controlled test: change only the physical zone-6 input to its verified normal condition while disarmed, record the actual resistance/connection, and report whether the flashing changes. Do not assume any of the earlier tried resistor values is the panel's normal condition without verification.

### 2026-09-14: zone-6 EOL restored, then disarm/arm

The user added the EOL resistor to zone 6 and then disarmed/armed the panel. The resistor value was not specified. Final reported state: **MAINS=F, ARMED=Y, S1=Y; S2 and zones 1–8=N**. No intermediate state was captured, so the effect of restoring the resistor cannot be separated from the arm/disarm cycle.

Files: [metadata](captures/keypad/2026-09-14-armed-zone6-eol-restored-01.json), [samples](captures/keypad/2026-09-14-armed-zone6-eol-restored-01.bin), [reference interpretation](reference-data/micron/armed-zone6-eol-restored-01.json). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; 39 complete 24-pulse bursts with median clock period 500 µs.

Patterns **`FF C7 BF`** (19) and **`FF E7 BF`** (20) exactly match the earlier steady armed baseline. Wire byte 3 `0x20` is again steadily 1, consistent with zone 6 off; `0x40` is steadily 0, consistent with S1 on. Only byte 2 `0x20` varies, as before with MAINS flashing.

The visible zone-6 flashing is absent in this final armed state. This supports recovery to the earlier displayed armed state, but does not establish that stored tamper/alarm memory was cleared rather than hidden during arming. The user proposed tamper memory as the cause of persistent zone-6 flashing; the cause is still a hypothesis. Disarming again without touching the restored resistor would test whether the disarmed display now clears or still recalls the event.

### 2026-09-14: disarmed with zone 6 no longer flashing

After the requested disarm, the user reports **MAINS=F, ARMED=N, S1=N, S2=N, zones 1–5=Y, zones 6–8=N**. No further EOL change was reported. Files: [metadata](captures/keypad/2026-09-14-disarmed-zone6-cleared-01.json), [samples](captures/keypad/2026-09-14-disarmed-zone6-cleared-01.bin), [reference interpretation](reference-data/micron/disarmed-zone6-cleared-01.json). IO1 Clock / IO2 Data, 100 ksample/s, 1.31072 s; all 39 complete bursts contain 24 pulses, median clock period 500 µs.

Only **`FF C7 E0`** (20) and **`FF E7 E0`** (19) occur. Compared with the earlier disarmed zone-6-flashing state, the reported indicators differ only at zone 6 (F → N), and **wire byte 3 `0x20` stops varying and stays 1**. Byte 3 is now steady `E0`; source S1 remains false. This provides a comparison isolating the zone-6-associated bit from S1/ARMED, supporting zone 6 = byte 3 mask `0x20`, raw 1 for off.

Zone-6 flashing no longer appears even when disarmed, so it was not merely hidden by the preceding armed display. Restoring the EOL plus the intervening arm/disarm sequence cleared the displayed condition. The observations still do not identify whether that condition was specifically tamper memory, alarm memory or an active fault, or which step cleared it. This is the new disarmed baseline with all reported flashing confined to MAINS.

For each capture, record the setup, user action, channel mapping, probe attenuation, timebase, trigger, measured levels/timing and any saved waveform paths. Label tentative decodes as hypotheses until reproduced.


### Controlled startup repeat 02 — 2026-09-14

The user requested startup bytes, powered the panel off, and replied ready. Passive Clock-high-triggered capture was armed before the power-on instruction. User then replied F (MAINS flashing); no synchronized LED time or full new LED vector was recorded. Saved [JSON](captures/keypad/2026-09-14-startup-controlled-02.json) and [raw samples](captures/keypad/2026-09-14-startup-controlled-02.bin): 12.5 kHz, 10.48576 s, 324 complete retained frames. Stable `FF D7 E0` from 0.64040–3.87216 s changes to `FF E7 E0` at 3.90416 s and then alternates with `FF C7 E0`. B1 remains FF; B3 remains E0 after startup transients. Detailed chronological runs, histogram, masks and limitations are in [command-bytes.md](command-bytes.md#startup-repeat-2026-09-14-controlled-capture-02). This repeats the earlier roughly 3.9-second B2 transition without establishing exact LED timing.


## Disarmed zone-1 EOL test — 2026-09-14

The user confirmed the clean disarmed baseline (MAINS F, ARMED/S1/S2 N, zones 1–5 Y, 6–8 N), proposed adding an EOL resistor to zone 1, then reported **MAINS F, ARMED N, S1 N, S2 N, zone 1 N, zones 2–5 Y, zones 6–8 N**. Resistor value was not specified.

[Capture JSON](captures/keypad/2026-09-14-disarmed-zone1-eol-01.json) and [raw samples](captures/keypad/2026-09-14-disarmed-zone1-eol-01.bin): 100 kHz, 1.31072 s, 39 complete 24-pulse frames, 500 µs median within-burst clock period. Exact histogram: `FF CF E1` ×20 and `FF EF E1` ×19.

| Matched MAINS phase | Clean disarmed baseline | Zone 1 N | Wire XOR | Normalized status before → after |
|---|---|---|---|---|
| B2 bit 20 clear | `FF C7 E0` | `FF CF E1` | `00 08 01` | `381F` → `301E` |
| B2 bit 20 set | `FF E7 E0` | `FF EF E1` | `00 08 01` | `181F` → `101E` |

Comparison uses [disarmed zone-6-cleared baseline](captures/keypad/2026-09-14-disarmed-zone6-cleared-01.json), reaffirmed visually immediately before this experiment. **Both B3 mask 01 and B2 mask 08 change**, reproducing the earlier zone-1 test in a disarmed state with zone 6 no longer flashing. Only zone 1 changed in the reported LED vector. B3 01 remains the zone-1 association; B2 08 is a repeatable accompanying status change whose meaning remains unresolved. It could summarize a condition not represented as a separate LED; this experiment does not assign that meaning. MAINS-associated B2 20 continues varying; B1 remains FF. No return-to-baseline capture has yet been taken for this repeat.


## Disarmed zone-2 EOL test — 2026-09-14

The user moved the EOL test from zone 1 to zone 2 and reported **MAINS F, ARMED N, S1 N, S2 N, zone 1 Y, zone 2 N, zones 3–5 Y, zones 6–8 N**. The resistor value and any intermediate arm/disarm actions were not specified.

[Capture JSON](captures/keypad/2026-09-14-disarmed-zone2-eol-01.json) and [raw samples](captures/keypad/2026-09-14-disarmed-zone2-eol-01.bin): 100 kHz, 1.31072 s, 39 complete 24-pulse frames, 500 µs median within-burst clock period. Exact histogram: `FF C7 E2` ×20 and `FF E7 E2` ×19.

| Reference state | Reference frames | Zone 2 N frames | Phase-matched XOR B1 B2 B3 |
|---|---|---|---|
| Clean disarmed baseline, zones 1–5 Y | `FF C7 E0` / `FF E7 E0` | `FF C7 E2` / `FF E7 E2` | `00 00 02` |
| Previous zone 1 N, zone 2 Y | `FF CF E1` / `FF EF E1` | `FF C7 E2` / `FF E7 E2` | `00 08 03` |

Normalized status is `381D` / `181D`. Relative to the clean baseline, only B3 mask `02` changes, confirming the zone-2 Y→N association. Relative to the [zone-1 EOL capture](captures/keypad/2026-09-14-disarmed-zone1-eol-01.json), B3 `01` clears as zone 1 returns Y, B3 `02` sets as zone 2 becomes N, and **B2 `08` clears**. The unexplained B2 bit therefore does not follow the moved EOL resistor to zone 2 in this test. It remains associated with the tested zone-1 condition; a unique zone-1 meaning or an aggregate condition is not yet established. B2 `20` remains the only varying bit, consistent with MAINS being the only reported flashing LED.


## Disarmed zone-3 EOL test — 2026-09-14

The user moved the EOL test to zone 3 and reported **MAINS F, ARMED N, S1 N, S2 N, zones 1–2 Y, zone 3 N, zones 4–5 Y, zones 6–8 N**. Resistor value and intermediate actions were not specified.

[Capture JSON](captures/keypad/2026-09-14-disarmed-zone3-eol-01.json) and [raw samples](captures/keypad/2026-09-14-disarmed-zone3-eol-01.bin): 100 kHz, 1.31072 s, 39 complete 24-pulse frames, 500 µs median within-burst clock period. Exact histogram: `FF C7 E4` ×20 and `FF E7 E4` ×19. No other retained frame patterns occurred.

| Reference state | Reference frames | Zone 3 N frames | Phase-matched XOR B1 B2 B3 |
|---|---|---|---|
| Clean disarmed baseline, zones 1–5 Y | `FF C7 E0` / `FF E7 E0` | `FF C7 E4` / `FF E7 E4` | `00 00 04` |
| Previous zone 2 N, zone 3 Y | `FF C7 E2` / `FF E7 E2` | `FF C7 E4` / `FF E7 E4` | `00 00 06` |

Normalized status is `381B` / `181B`. Relative to the [clean baseline](captures/keypad/2026-09-14-disarmed-zone6-cleared-01.json), only B3 `04` changes, reproducing the zone-3 Y→N association. Relative to the [zone-2 EOL test](captures/keypad/2026-09-14-disarmed-zone2-eol-01.json), B3 `02` clears as zone 2 returns Y and B3 `04` sets as zone 3 becomes N. **B2 `08` stays clear**, so the extra bit observed with zone 1 N has not followed the resistor to either zone 2 or zone 3. Its meaning remains unresolved. B2 `20` is the only varying bit, consistent with MAINS being the only reported flashing LED.


## Disarmed zone-4 EOL test — 2026-09-14

The user reported moving the EOL resistor to zone 4 and observed **MAINS F, ARMED N, S1 N, S2 N, zones 1–3 Y, zone 4 N, zone 5 Y, zones 6–8 N**. Resistor value was not specified.

[Capture JSON](captures/keypad/2026-09-14-disarmed-zone4-eol-01.json) and [raw samples](captures/keypad/2026-09-14-disarmed-zone4-eol-01.bin): 100 kHz, 1.31072 s, 39 complete 24-pulse frames, 500 µs median within-burst clock period. Exact histogram: `FF C7 E8` ×19 and `FF E7 E8` ×20. No other retained frame patterns occurred.

| Reference state | Reference frames | Zone 4 N frames | Phase-matched XOR B1 B2 B3 |
|---|---|---|---|
| Clean disarmed baseline, zones 1–5 Y | `FF C7 E0` / `FF E7 E0` | `FF C7 E8` / `FF E7 E8` | `00 00 08` |
| Previous zone 3 N, zone 4 Y | `FF C7 E4` / `FF E7 E4` | `FF C7 E8` / `FF E7 E8` | `00 00 0C` |

Normalized status is `3817` / `1817`. Relative to the [clean baseline](captures/keypad/2026-09-14-disarmed-zone6-cleared-01.json), only B3 `08` changes, reproducing the zone-4 Y→N association. Relative to the [zone-3 EOL test](captures/keypad/2026-09-14-disarmed-zone3-eol-01.json), B3 `04` clears as zone 3 returns Y and B3 `08` sets as zone 4 becomes N. **B2 `08` stays clear**; this is a different bit from the zone-4 bit in B3. The unexplained B2 bit has not followed the resistor to zones 2, 3 or 4. Its meaning remains unresolved. B2 `20` is the only varying bit, consistent with MAINS being the only reported flashing LED.


## Disarmed zone-5 EOL test — 2026-09-14

The user reported moving the EOL resistor to zone 5 and observed **MAINS F, ARMED N, S1 N, S2 N, zones 1–4 Y, zone 5 N, zones 6–8 N**. Resistor value was not specified.

[Capture JSON](captures/keypad/2026-09-14-disarmed-zone5-eol-01.json) and [raw samples](captures/keypad/2026-09-14-disarmed-zone5-eol-01.bin): 100 kHz, 1.31072 s, 40 complete 24-pulse frames, 500 µs median within-burst clock period. Exact histogram: `FF C7 F0` ×20 and `FF E7 F0` ×20. No other retained frame patterns occurred.

| Reference state | Reference frames | Zone 5 N frames | Phase-matched XOR B1 B2 B3 |
|---|---|---|---|
| Clean disarmed baseline, zones 1–5 Y | `FF C7 E0` / `FF E7 E0` | `FF C7 F0` / `FF E7 F0` | `00 00 10` |
| Previous zone 4 N, zone 5 Y | `FF C7 E8` / `FF E7 E8` | `FF C7 F0` / `FF E7 F0` | `00 00 18` |

Normalized status is `380F` / `180F`. Relative to the [clean baseline](captures/keypad/2026-09-14-disarmed-zone6-cleared-01.json), only B3 `10` changes, reproducing the zone-5 Y→N association. Relative to the [zone-4 EOL test](captures/keypad/2026-09-14-disarmed-zone4-eol-01.json), B3 `08` clears as zone 4 returns Y and B3 `10` sets as zone 5 becomes N. **B2 `08` stays clear**. Across this disarmed EOL series, the extra B2 `08` change accompanied zone 1 N only; it did not follow the resistor to zones 2–5. That repeatable association does not establish the bit's underlying meaning. B2 `20` is the only varying bit, consistent with MAINS being the only reported flashing LED.


## Combined zones 1–2 EOL, zone 7 Y — 2026-09-14

The user explicitly reported resistors on zones 1 and 2, no resistor on zones 6 and 7, then supplied the full LED vector: **MAINS F, ARMED N, S1 N, S2 N, zones 1–2 N, zones 3–5 Y, zone 6 N, zone 7 Y, zone 8 N**. Resistor values and current placement on zones 3/4/5/8 were not explicitly reported. Do not infer those placements from LED states.

[Capture JSON](captures/keypad/2026-09-14-disarmed-zones12-eol-zone7-open-01.json) and [raw samples](captures/keypad/2026-09-14-disarmed-zones12-eol-zone7-open-01.bin): 100 kHz, 1.31072 s, 40 complete 24-pulse frames, 500 µs median within-burst clock period. Exact histogram: `FF CE E3` ×20 and `FF EE E3` ×20. No other retained frame patterns occurred.

| Clean disarmed baseline | Combined state | Phase-matched XOR B1 B2 B3 | Normalized status before → after |
|---|---|---|---|
| `FF C7 E0` | `FF CE E3` | `00 09 03` | `381F` → `311C` |
| `FF E7 E0` | `FF EE E3` | `00 09 03` | `181F` → `111C` |

Compared with the [clean baseline](captures/keypad/2026-09-14-disarmed-zone6-cleared-01.json), B3 `03` sets for zones 1 and 2 Y→N; B2 `01` clears for zone 7 N→Y; B2 `08` sets as in the isolated zone-1 N tests. These changes combine exactly as predicted from the individual observations. The earlier two-zone prediction `FF CF E3` / `FF EF E3` assumed zone 7 remained N; accounting for its reported Y gives the measured `FF CE E3` / `FF EE E3`.

The extra B2 `08` remains set with both zones 1 and 2 N. This supports combining the existing mappings but does not establish that bit's underlying meaning. B2 `20` is still the only varying bit. Zone 6 is reported N despite its resistor being absent, and its B3 `20` remains set; therefore resistor absence alone is not sufficient to predict its LED state. This does not resolve zone-6 configuration, delay, tamper or memory semantics.

A possible subsequent isolation test is to remove only zone 1's resistor, leaving all other wiring unchanged. **If** only zone 1 returns Y and all other reported LEDs stay the same, the predicted frames are `FF C6 E2` / `FF E6 E2`, with XOR `00 08 01` from this capture. This is a prediction, not a performed test.


## Zone 1 restored Y with zone 2 N and zone 7 Y — 2026-09-14

Following the request to remove only zone 1's resistor, the user reported **MAINS F, ARMED N, S1 N, S2 N, zone 1 Y, zone 2 N, zones 3–5 Y, zone 6 N, zone 7 Y, zone 8 N**. Only zone 1 changed in the reported LED vector. The physical removal was not separately explicitly confirmed; it is the context of this test, not an independently verified wiring observation.

[Capture JSON](captures/keypad/2026-09-14-disarmed-zone1-restored-zone2-eol-zone7-open-01.json) and [raw samples](captures/keypad/2026-09-14-disarmed-zone1-restored-zone2-eol-zone7-open-01.bin): 100 kHz, 1.31072 s, 39 complete 24-pulse frames, 500 µs median within-burst clock period. Exact histogram: `FF C6 E2` ×20 and `FF E6 E2` ×19. No other retained frame patterns occurred. These are exactly the previously predicted patterns.

| Previous combined state | Zone 1 restored Y | Phase-matched XOR B1 B2 B3 | Normalized status before → after |
|---|---|---|---|
| `FF CE E3` | `FF C6 E2` | `00 08 01` | `311C` → `391D` |
| `FF EE E3` | `FF E6 E2` | `00 08 01` | `111C` → `191D` |

Relative to the [combined zones 1–2 test](captures/keypad/2026-09-14-disarmed-zones12-eol-zone7-open-01.json), B3 `01` and B2 `08` both clear while the other reported LEDs remain unchanged. Zone-2 B3 `02` stays set and zone-7 B2 `01` stays clear. This reverses the paired zone-1-associated change while holding zone 2 N and zone 7 Y, strengthening its repeatability across different background states. B2 `08` is still an accompanying status bit of unresolved meaning, not a separately identified LED or a proven duplicate zone-1 bit. B2 `20` remains the only varying bit.


## Zone 3 unconnected versus shorted to common — 2026-09-14

The user identified zone 3 as unconnected in the [previous capture](captures/keypad/2026-09-14-disarmed-zone1-restored-zone2-eol-zone7-open-01.json), which is used as the open baseline. After being instructed to short zone 3, the user explicitly confirmed **zone 3 shorted to common** and reported the identical LED vector: **MAINS F, ARMED N, S1 N, S2 N, zone 1 Y, zone 2 N, zones 3–5 Y, zone 6 N, zone 7 Y, zone 8 N**.

[Shorted capture JSON](captures/keypad/2026-09-14-disarmed-zone3-shorted-01.json) and [raw samples](captures/keypad/2026-09-14-disarmed-zone3-shorted-01.bin): 100 kHz, 1.31072 s, 39 complete 24-pulse frames, 500 µs median within-burst clock period. All retained frames are in the two patterns below.

| Zone 3 connection | Wire frame histogram | Normalized status |
|---|---|---|
| Unconnected (previous capture, user clarified) | `FF C6 E2` ×20; `FF E6 E2` ×19 | `391D` / `191D` |
| Shorted to common (explicit user confirmation) | `FF C6 E2` ×20; `FF E6 E2` ×19 | `391D` / `191D` |

**No steady-state byte difference was observed.** Both pattern sets and their counts match; phase-matched XOR is `00 00 00`. B3 `04` remains clear, consistent with zone 3 Y in both cases. B2 `20` is the only varying bit, as before. Identical histograms do not assert identical raw samples or absolute timing.

This result applies to the reported disarmed state and the sampled 1.31072-second post-change window. The capture was started after the short and LED report; it did not record the transition. It does not establish that the panel treats open and short identically internally, while armed, or after longer delays. The earlier EOL test produced zone 3 N with B3 `04` set, under a different background LED state; the EOL resistance remains unspecified. Current evidence therefore distinguishes the EOL-associated LED state from these open/short observations, but does not identify a separate steady open-versus-short status bit.


## Armed zone-3 EOL baseline before short test — 2026-09-14

The user planned an armed test with an EOL resistor on zone 3, followed by a short over that resistor. For the baseline the user corrected an initial S1 N report to **MAINS F, ARMED Y, S1 Y, S2 N, all zones 1–8 N**, and requested a new capture (user message time label: 11:31 AM, not a synchronized sample timestamp). EOL resistance was not specified. The short was to remain off during baseline acquisition.

[Corrected-state capture JSON](captures/keypad/2026-09-14-armed-zone3-eol-baseline-01.json) and [raw samples](captures/keypad/2026-09-14-armed-zone3-eol-baseline-01.bin): 100 kHz, 1.31072 s, 40 complete 24-pulse frames, 500 µs median within-burst clock period. Histogram: `FF C7 BF` ×20 and `FF E7 BF` ×20. Normalized status is `3840` / `1840`. The pattern set matches the previous armed baselines; only B2 `20` varies.

The immediately preceding [capture with the misleading s1-off filename](captures/keypad/2026-09-14-armed-zone3-eol-s1-off-01.json) contains `FF C7 BF` ×20 and `FF E7 BF` ×19. Its metadata now records the user's correction. **It must not be used as evidence that S1 and ARMED were independently varied.** The filename is retained to preserve the original raw-capture pairing.

No short-over-EOL transition has yet been recorded for this experiment. This capture is the armed reference for that next step.


## Armed zone-3 short-over-EOL transition — 2026-09-14

[Session evidence and per-buffer histograms](captures/keypad/zone3-armed-short-20260914-113316/README.md). Three 12.5 kHz buffers of 10.48576 s retained 978 complete frames, with approximately 0.96 s gaps between buffers. User was instructed to apply the short across zone 3's EOL once on yellow capture light, subsequently sent “go”, and then reported **zone 3 F**. Other LEDs and beeps were not freshly reported; the physical short timestamp was not measured.

Buffers 00 and 01 contain only `FF C7 BF` / `FF E7 BF`, matching the armed EOL baseline. In [buffer 02](captures/keypad/zone3-armed-short-20260914-113316/capture-02.json), the final baseline frame is at 2.57528 s, the first `FF C7 FF` frame at 2.60728 s, and the first B3 `BB` frame at 2.67128 s. Times are relative to that buffer, not the beginning of the session or the instant of applying the short. The change occurs within recorded data.

B1 remains `FF` and B2 remains `{C7,E7}`. B3 changes from fixed `BF` to `{FF,BB}`. Matching B2 phases: `BF XOR FF = 40`; `BF XOR BB = 04`; the two new phases differ by `44`. Zone-3 B3 `04` therefore varies, consistent with the user's zone 3 F report. B3 `40` also varies, in opposite phase; its association with S1/ARMED is known from earlier experiments but their current visible states were not yet reported. Normalized statuses are `3800` / `1800` for B3 FF and `3844` / `1844` for B3 BB.

This records a response during the planned armed short-over-EOL test. Unlike the earlier disarmed steady open/short comparison, the armed baseline here included an EOL resistor. It does not establish that armed open and armed short differ, or distinguish alarm from tamper semantics.


## Confirmed zone-3 short alarm LED state — 2026-09-14

After the transition session the user reported S1 F and zone 3 F, then requested this fresh capture with the complete state: **MAINS F, ARMED F, S1 F, S2 N, zones 1–2 N, zone 3 F, zones 4–8 N**.

[Capture JSON](captures/keypad/2026-09-14-armed-zone3-short-alarm-01.json) and [raw samples](captures/keypad/2026-09-14-armed-zone3-short-alarm-01.bin): 100 kHz, 1.31072 s, 39 complete 24-pulse frames, 500 µs median within-burst clock period. Histogram: `FF E7 FF` ×10; `FF E7 BB` ×10; `FF C7 BB` ×10; `FF C7 FF` ×9. This exactly matches the post-transition pattern set from the [longer session](captures/keypad/zone3-armed-short-20260914-113316/README.md), now supported by a full LED report and finer sample resolution.

Against the [armed EOL baseline](captures/keypad/2026-09-14-armed-zone3-eol-baseline-01.json), B3 changes from `BF` to `{FF,BB}`: phase-matched XOR is `40` or `04`, and the two new B3 phases differ by `44`. B3 `04` varying corresponds to zone 3 F; B3 `40` varying corresponds to the jointly reported S1 F / ARMED F. B2 `20` continues varying with MAINS F. S1 and ARMED still co-vary, so no independent ARMED bit is established. Captured bit phases were not synchronized with visible LED phases.

All other zone bits remain in their off-associated states. The full report supports interpreting this as the indicated alarm state following the planned armed short test; it does not independently classify the panel's internal alarm versus tamper processing.


### User clarification: one immediate zone-3 short transition

The user clarified that the final full state — **MAINS F, ARMED F, S1 F, S2 N, zone 3 F, all other zones N** — was the only observed state transition and occurred immediately upon shorting zone 3. The earlier partial reports (zone 3 F, then S1 F / zone 3 F) described that same outcome, not a sequence of additional transitions. This clarification retrospectively labels the post-short portion of the transition recording.

The alternating B3 `FF` / `BB` values are captured phases within that one reported flashing state, not evidence of separate user-visible alarm transitions. “Immediately” is the user's timing observation; acquisition offsets do not measure the short-to-response latency because the physical short was not independently timestamped.


## Disarmed after zone-3 short alarm: zone 3 still F — 2026-09-14

The user reported disarming, with **MAINS F, ARMED N, S1 N, S2 N, zones 1–2 Y, zone 3 F, zones 4–5 Y, zone 6 N, zone 7 Y, zone 8 N**. The user finally clarified that the zone-3 short had been removed and its EOL remained connected throughout; exact removal timing and resistor placement elsewhere were not freshly reported. Zone 2 is now Y rather than the earlier disarmed zone-2 N reference; preserve this reported difference without assuming a wiring change.

[Capture JSON](captures/keypad/2026-09-14-disarmed-after-zone3-short-01.json) and [raw samples](captures/keypad/2026-09-14-disarmed-after-zone3-short-01.bin): 100 kHz, 1.31072 s, 39 complete 24-pulse frames, 500 µs median within-burst clock period. Histogram: `FF C6 E0` ×10; `FF C6 E4` ×10; `FF E6 E4` ×10; `FF E6 E0` ×9. Normalized statuses are `391F`, `391B`, `191B`, `191F`, respectively.

B3 is now `{E0,E4}`: **only B3 `04` varies**, while B3 `40` remains set. This isolates the continued zone-3 F indication from the now-off S1 and ARMED indicators. B2 `{C6,E6}` continues varying only at `20`, consistent with MAINS F; B2 `01` remains clear for zone 7 Y. B3 bits `01`, `02`, `08`, `10` remain clear for zones 1, 2, 4, 5 Y; `20` remains set for zone 6 N.

The [armed short alarm](captures/keypad/2026-09-14-armed-zone3-short-alarm-01.json) had B3 `{FF,BB}` with bits `04` and `40` varying; disarming leaves only the zone-3 bit varying. These are pattern-set comparisons, not assertions of synchronized LED phase. Continued flashing after disarming establishes persistence of the indication; it does not by itself distinguish alarm memory, tamper memory, or an ongoing input fault. Final user clarification establishes that the EOL remained connected and the short was removed; the clearing action remains untested.


### Clarification: zone-3 short removed

The user confirmed that the short had been removed by the disarmed, zone-3-F observation and [capture](captures/keypad/2026-09-14-disarmed-after-zone3-short-01.json). Thus the persistent flashing was observed after both disarming and removal of the deliberate short. Exact removal timing relative to disarming was not recorded. The final correction below confirms the EOL remained connected throughout. This strengthens the retained alarm/tamper indication hypothesis but does not establish its internal classification. Earlier uncertainty about whether the deliberate short remained is resolved by this clarification.


### Final wiring correction: zone-3 EOL remained connected throughout

The user explicitly corrected the earlier answer about resistor removal: **the zone-3 EOL resistor was left connected throughout the test; only the parallel short was removed**. Therefore the [disarmed zone-3-F capture](captures/keypad/2026-09-14-disarmed-after-zone3-short-01.json) represents EOL connected, deliberate short removed, and zone 3 still flashing. The earlier reply implying an open loop was mistaken and is superseded by this correction. No EOL reconnection is required for the proposed next check.

This supports a retained alarm/tamper indication after the tested loop configuration was restored, rather than an indication explained by the deliberate short or an absent EOL. It does not establish whether the panel calls that indication alarm memory or tamper memory, nor identify the action required to clear it. Exact short-removal timing relative to disarming was not recorded.


### Pause: replacement-board LED inventory

Added the [Y/N/F inventory](command-bytes.md#led-control-inventory-for-a-replacement-board), distinguishing capture-supported mappings, joint S1/ARMED observations, guesses and unknowns. No output state has yet been verified through our own transmitter. Zone 3 has captured Y/N/F; zone 6 has N/F; zones 1/2/4/5/7/8 have Y/N; MAINS F is associated with varying B2 20, its steady states remain unresolved; S2 assignment remains source-derived.


### Proposed transistor output interface

Added the [Bus Pirate transistor output-stage proposal](command-bytes.md#proposed-bus-pirate-transistor-output-interface): two NPN open-collector channels, proposed component values, receive dividers, inversion, pull-up loading, line ownership, timing and bench verification. This is documentation only; no output mode was configured or signal driven.


### Bus Pirate transmit firmware audit

Live terminal identification reconfirmed BP5 REV10 / 93aefde in HiZ; current binary mode is BPIO2, so SUMP must be selected again before using passive capture scripts. Source audit verified stock SPI/3WIRE IO6 Clock, IO7 MOSI, IO4 MISO, IO5 CS and simultaneous transfer primitives. Identified inverted read-fill hazard, fixed 3WIRE sampling phase and pending SPI timing/release checks. See [firmware verification](command-bytes.md#bus-pirate-firmware-verification-2026-09-14). No output mode or waveform enabled; physical loopback remains pending user wiring confirmation.


### Transmitter wiring confirmation

The user confirmed moving Data sense from IO2 to IO4 and disconnecting the original panel's Clock and Data from the test lines. Confirmed test mapping: IO1 Clock sense, IO4 Data sense, IO6 Clock transistor drive, IO7 Data transistor drive. IO5 is reserved by stock SPI/3WIRE and must remain unconnected to the keypad. This confirms wiring intent; transistor polarity, pull-ups, actual static levels and waveforms still need measurement. No transmitter output has yet been enabled. Scope connection confirmation is required before measuring with the Rigol.


### Static transistor test: crossed drive/sense association — 2026-09-14

User asked to proceed without the requested scope connection. Scope was not used. First attempted commands in HiZ were rejected and had no effect ([attempt log](reference-data/buspirate/static-transistor-check-2026-09-14.json)). Entered DIO via the mode menu, disabled internal pull-ups, set IO6/IO7 low, and enabled BP buffer supply at 3.3 V with 50 mA current limit. [Executed DIO test log](reference-data/buspirate/static-transistor-dio-check-2026-09-14.json).

| Drive state | IO1 sense voltage | IO4 sense voltage |
|---|---|---|
| IO6 low, IO7 low: both transistors released | 2.4 V | 2.6 V |
| IO7 high, IO6 low | 0.0 V | 2.6 V |
| IO6 high, IO7 low | 2.4 V | 0.0 V |
| Both returned low | 2.4 V | 2.6 V |

These are rounded BP ADC readings at the divider sense nodes, not direct collector voltages or logic-threshold/rise-time measurements. Both channels show inversion and release, but the measured association is **IO7→IO1 and IO6→IO4**, opposite the declared IO6 Clock→IO1 / IO7 Data→IO4 mapping. This could be swapped drive connections or swapped sense labels; determine the actual keypad terminal identities before changing wiring. If IO1 is physically Clock and IO4 physically Data, swap only IO6/IO7 drive leads to obtain the intended stock-mode mapping.

BP output-high pins read approximately 2.6 V under base load; the buffer rail read 3.2–3.3 V. The supply-off sense values before the test were approximately 2.0/2.1 V versus 2.4/2.6 V when powered, indicating power-dependent loading worth checking before finalizing the receive interface. Do not extrapolate full bus levels from an unverified divider ratio.

After the test both drive pins were set low, buffer supply disabled, and mode returned to HiZ. No 24-bit frames or clock waveform were sent. Firmware waveform/phase and keypad output control remain unverified; the next step is resolving the drive/sense mapping.


### Static transistor repeat: corrected mapping confirmed — 2026-09-14

After the user adjusted wiring and requested another check, repeated the DIO test at 3.3 V / 50 mA with internal pull-ups disabled. [Full command/ADC log](reference-data/buspirate/static-transistor-dio-check-02-2026-09-14.json).

| Drive state | IO1 Clock sense | IO4 Data sense |
|---|---|---|
| IO6 low, IO7 low (released) | 2.4 V | 2.6 V |
| IO6 high, IO7 low | 0.0 V | 2.6 V |
| IO6 low, IO7 high | 2.4 V | 0.0 V |
| Both returned low | 2.4 V | 2.6 V |

**The intended mapping now checks out:** IO6 drives the channel sensed at IO1 (Clock); IO7 drives the channel sensed at IO4 (Data). Both transistors independently pull low and release. This resolves the crossed drive/sense association from the prior test, subject to the user-provided keypad terminal identities. Voltages are rounded ADC measurements at divider outputs, not direct collector measurements. No scope, 24-bit frame, or timed clock waveform was used. At completion both outputs were set low, BP supply disabled, and mode returned to HiZ. Dynamic timing, receive sampling and LED control remain to be verified.


### Scope confirmation of transistor static levels — 2026-09-14

User connected the scope and explicitly identified **CH1 Data, CH2 Clock**. Scope configuration read back 10x probe factors and DC coupling; configured both channels to 5 V/div, offset -7 V. Physical probe-switch factors were not independently inspected. Tested DIO with BP buffers at 3.3 V / 50 mA, pull-ups disabled. [Measurement results](reference-data/buspirate/scope-static-transistors-2026-09-14.json).

| Output state | CH1 Data VAVG | CH2 Clock VAVG |
|---|---:|---:|
| Both released | 13.09 V | Initial built-in measurement invalid; not used |
| IO6 asserted: Clock low | 13.09 V | 0.30 V |
| IO7 asserted: Data low; Clock released | 0.10 V | 12.20 V |

The valid measurements confirm the corrected mapping and approximate static collector levels. Wide vertical scale limits low-level accuracy; these are not saturation-voltage specifications. The initial waveform means with BP supply off were approximately 13.08 V Data and 12.17 V Clock, consistent with the subsequent released levels. Flat-trace small-Vpp warnings indicate noise/quantisation, not a meaningful signal frequency. The invalid first Clock VAVG is retained in the evidence, not interpreted as a voltage.

Both lines were released, BP supply disabled and mode returned to HiZ after the test. No frame transmission, edge timing or sampling-phase validation was performed in this static check.


### First scoped SPI transmission and simultaneous readback — 2026-09-14

With user-confirmed panel signal disconnection and CH1 Data / CH2 Clock, entered stock SPI interactively: requested **2 kHz, 8-bit MSB-first, CPOL 0, CPHA 1 (trailing), active-low CS**. Enabled BP buffer supply at 3.3 V / 50 mA; internal pull-ups off. IO6 Clock drive, IO7 Data drive, IO4 Data sense, IO5 CS unconnected to keypad. The setup transcript briefly did not return a prompt; Ctrl-C followed by `i` confirmed active SPI with these settings before power was enabled. No firmware was flashed. Stock mode setup may save its SPI settings file.

Sent one full-duplex terminal transaction **`{ 0x00 0x38 0x40 }`**. The intended physical wire frame after NPN inversion was `FF C7 BF`, one previously observed armed-display phase. BP reported **`TX: 0x00(0xFF) 0x38(0xC7) 0x40(0xBF)`**: readback matched the intended physical frame through the separate divider input. [Terminal transaction](reference-data/buspirate/spi-frame-01-2026-09-14.json).

The scope was single-triggered on physical Clock falling at 6 V, 2 ms/div, offset 10 ms, both channels DC/10x and 2 V/div. [Raw paired scope data](reference-data/buspirate/spi-frame-01-scope-2026-09-14.json) and [analysis](reference-data/buspirate/spi-frame-01-analysis-2026-09-14.json):

- 24 falling and 24 rising Clock edges, idle high.
- Physical-rising-edge Data samples taken 40 microseconds later decode **FF C7 BF**.
- Screen resolution 20 microseconds; individual within-byte intervals quantize to 0.48/0.52 ms. The first-to-last rising edge within each byte spans 3.48 ms for seven periods, approximately 0.497 ms per bit / 2.01 kHz. This supports the requested approximately 2 kHz rate, not a precision frequency measurement.
- **Byte-boundary rising-edge intervals are 1.04 ms** (edges 8→9 and 16→17), longer than the approximately 0.50 ms normal interval. The last rising edge is at 12.78 ms relative to the first falling-edge trigger. Therefore stock terminal full-duplex SPI does not reproduce the original uninterrupted 24-pulse burst exactly.
- The final transmit byte 40 ends in a zero bit, leaving the Data transistor released. This does not validate release after arbitrary frames ending in a one drive bit.

This advances SPI from source-only support to **measured frame generation plus simultaneous wire readback** at approximately 2 kHz through the transistor interface. It does not yet confirm LED response, keypad-driven key replies, continuous 32 ms scheduling, or tolerance of the byte-boundary gaps. A custom/buffered sender may still be needed to remove these gaps and guarantee Data release for every frame. No repeat loop was run; the test frame's armed-display association is not a claim that the disconnected original panel was armed by this transmission.

At completion disabled BP supply and returned to HiZ ([cleanup log](reference-data/buspirate/spi-frame-01-cleanup-2026-09-14.json)). Scope retains the captured frame. The physical connection and transmitter timing are now partly verified; full keypad emulation remains under test.


### First transmission: user-confirmed display outcome

The user reported the following states around the first scoped SPI test. These are retrospective visual observations, not synchronized LED samples.

| LED | Keypad first powered | After transmission test |
|---|---|---|
| MAINS | N | N |
| ARMED | N | N |
| S1 | N | N |
| S2 | N | N |
| 1 | Y | N |
| 2 | N | N |
| 3 | Y | N |
| 4 | N | N |
| 5 | N | N |
| 6 | Y | N |
| 7 | N | N |
| 8 | N | N |

The [scoped transaction](reference-data/buspirate/spi-frame-01-2026-09-14.json) generated and read back `FF C7 BF`. The display changed from zones 1/3/6 lit to **all LEDs off**. That is the first user-confirmed display change associated with our transmission test, but it does not establish individual LED control or fully explain causation because only a before/after observation is available and the BP supply was disabled afterward.

The same byte pattern occurred under the original panel with MAINS F, ARMED Y, S1 Y and all zones N. Our isolated test did **not** reproduce ARMED Y or S1 Y. MAINS F also cannot be inferred from sending one static phase once. Do not promote B3 40 to transmitter-verified S1/ARMED control based on this test. Candidate explanations requiring tests include the measured inter-byte gaps, lack of continuous frames, keypad initialization/latching or timing expectations, and incomplete field interpretation. None is established by this outcome.

Zone 6 Y was seen at power-up, but without a corresponding controlled bus frame; its proposed steady-Y bit recipe remains unverified. This startup display is not a new encoded status reference. Next useful experiment is repeatable controlled transmission with verified continuous framing and an immediate LED report before stopping the sender, then isolate one zone bit while keeping other transmitted fields fixed.


### Python transmit harness

Added [keypad_tx.py](scripts/keypad_tx.py) and its [usage guide](keypad-tx.md) for finite SPI frame experiments: offline plans by default, explicit send, phase sequences, host scheduling/readback logs, mismatch/overrun abort, and attempted power-off/HiZ cleanup. It rejects frames that retain Data low by default and preserves key-response slots as released. The known stock SPI byte gaps remain. Offline tests passed; a live end-to-end harness run has not yet been performed. This does not supersede the earlier measured single-frame test or promote LED control to verified.


### Live harness: device batch and confirmed joint LED response

The first [host-scheduled run](captures/keypad/tx-armed-phases-01.json) stopped after one correctly read-back `FF C7 BF` frame: terminal round-trip duration was 47 ms, exceeding the requested 32 ms. Cleanup succeeded. This establishes that waiting for the terminal response per frame cannot sustain the target cadence in this test.

Added `--device-gap-ms` to execute a bounded batch as one terminal syntax program. Firmware executes `D:n` delays locally before printing results. This avoids a USB round trip between frames, but retains the stock SPI inter-byte gaps. Batches are capped at eight frames; responses are checked after the whole batch, so a mismatch cannot abort frames already executed within that batch.

Ran [eight-frame device batch](captures/keypad/tx-armed-phases-device-01.json): C7 twice, E7 twice, C7 twice, E7 twice, all with wire B1 FF / B3 BF, using 19 ms device-side delays between transactions. All eight readbacks matched; no run or cleanup errors. [Scope traces](reference-data/buspirate/spi-device-batch-scope-2026-09-14.json) and [timing analysis](reference-data/buspirate/spi-device-batch-analysis-2026-09-14.json) show first-rising-edge frame intervals of **32.6, 32.4, 32.6 ms** at 100 microsecond sample resolution. Three complete visible bursts each have 24 pulses; the fourth is cut off by the screen window and has 23 visible rising edges. The scope window covers part of the batch, while all eight full-duplex responses are logged. The chosen delay gives approximately 32.5 ms recurrence, not an exact 32 ms guarantee.

The user reported:

| LED | Before batch | After batch |
|---|---|---|
| MAINS | N | N |
| ARMED | N | Y |
| S1 | N | Y |
| S2 | N | N |
| Zones 1, 3, 6 | Y | N |
| Zones 2, 4, 5, 7, 8 | N | N |

**This is a transmitter-demonstrated joint display outcome:** ARMED/S1 steady, MAINS/S2 and all zones off. It strengthens the feasibility of panel emulation through the transistor adapter. It does not yet isolate individual LED recipes or independent S1 versus ARMED control. In particular, the user corrected the MAINS report to **N**, whereas the original panel's sustained C7/E7 pattern was associated with MAINS **F**. The short eight-frame run and retrospective observation do not validate flash timing or show which individual frame caused each LED state. Do not relabel this outcome as MAINS F.

The prior single-frame all-off outcome is preserved; this batch produced a different result. Timing, repetition and display-update semantics still require controlled tests. Both transistor drive slots and sense paths are operational for these transactions, but key presses and arbitrary post-frame Data release are untested. Final state: BP supply disabled, HiZ confirmed; scope retains the batch capture.


### Correction to eight-frame batch LED report

The user corrected the final observation to **MAINS N, ARMED Y, S1 Y, S2 N, all zones 1–8 N**. This supersedes the earlier MAINS Y report. No synchronized timing establishes a separate MAINS transition, so none is inferred. The demonstrated joint result is ARMED/S1 steady with all other LEDs off; MAINS illumination/flashing remains unverified for this sender.


### Zone-walk harness preset

Added `--zone-walk`: request zones 1–8 Y individually, one second each, holding the ARMED/S1 reference fields fixed. Eight-frame refresh burst per stage, then hold, with final all-zone-off baseline restore. [Usage and exact frames](keypad-tx.md#zone-walk-1-through-8-one-second-each). Zone-1 held-low behaviour is an explicit preset limitation. Offline tests cover frames, dwell and restore; no live zone walk performed yet.


### First live zone walk — 2026-09-14

Ran [tx-zone-walk-01.json](captures/keypad/tx-zone-walk-01.json): eight zone stages in order, each requesting one zone Y with an eight-frame refresh burst, followed by an eight-frame all-zone-off reference restore. All **72 status readbacks matched**. No run or cleanup errors; BP returned to HiZ with its buffer supply off. No fresh scope acquisition was made during this run.

Measured host dwell range: 1.000000–1.015000 seconds per zone. These are host scheduling measurements, not visible LED dwell measurements. User visual confirmation of which LEDs lit is pending; matched wire readback alone does not validate the LED mappings.


### Zone-walk repeat 02

Repeated the same zones 1–8 sequence at one second per stage after a five-second countdown. [Run evidence](captures/keypad/tx-zone-walk-02.json): all 72 status readbacks matched, including the baseline restore; no run or cleanup errors. Final state HiZ, BP buffer supply off. User visual LED report pending.


### Zone walk 02: visual sequence confirmed, MAINS side effect

User confirmed **the zones 1–8 sequence was OK**, and reported MAINS **N during zones 2 and 7, Y during all other stages**. This observation is attached to [repeat 02](captures/keypad/tx-zone-walk-02.json); repeat 01 remains without a separate visual confirmation. Other indicators were not freshly reported for each stage.

| Selected zone (sequence confirmed) | Wire frame | Normalized status | Reported MAINS |
|---|---|---|---|
| 1 | `FF C7 BE` | `3841` | Y |
| 2 | `FF C7 BD` | `3842` | N |
| 3 | `FF C7 BB` | `3844` | Y |
| 4 | `FF C7 B7` | `3848` | Y |
| 5 | `FF C7 AF` | `3850` | Y |
| 6 | `FF C7 9F` | `3860` | Y |
| 7 | `FF C6 BF` | `3940` | N |
| 8 | `FF C5 BF` | `3A40` | Y |

**Steady zone selection is now demonstrated through our transmitter for all eight zones in this sequence**, including zone 6 Y, which previously lacked a controlled reference. This does not validate arbitrary simultaneous combinations, flashing commands, or independence from other LEDs. B2 `08` remained clear for the whole walk, including zone 1; zone-1 selection therefore does not require toggling that companion bit in this tested background. It still may represent another panel condition, and its meaning is not established.

Both candidate MAINS bits B2 `20` and B2 `10` were zero in every transmitted walk frame. Nevertheless, the user observed MAINS changes. Thus treating B2 `20` alone as a complete direct MAINS control is not justified. The original-panel MAINS flash correlation remains recorded, but the transmitter result exposes additional behaviour to resolve.

Zone 2 changes B3 `02`; zone 7 changes B2 `01`. There is no shared changed bit between these two frames that alone explains MAINS N. Their occurrence at different times in a fixed sequential walk also leaves time-dependent display behaviour, refresh/latching, or framing effects confounded with payload. Do not assign either zone bit a MAINS function from this observation.

Next controlled distinction: revisit the same payloads in a different order and hold each longer, recording whether MAINS remains fixed or changes within the dwell. That separates a repeatable payload association from a time-dependent state. No extra transmission was performed in response to this visual report.


### Repeated zone order 2 → 5 → 7

At user request, ran 2,5,7 three times at one second per stage, preserving other transmitted fields and the same eight-frame burst/hold method. [Run evidence](captures/keypad/tx-zones257-repeat-01.json): 80 matching status readbacks (nine stages plus restore), no run/cleanup errors, final HiZ and BP supply off. No new scope capture. User MAINS/zone observations pending; no payload/timing conclusion yet. Harness now accepts `--zones 2 5 7 --zone-repeats 3`.


### Repeated 2/5/7 result: flickering, no stable MAINS association

The user described the [2→5→7 repeat](captures/keypad/tx-zones257-repeat-01.json) as “pretty flickery” and said MAINS went on and off a few times. They did not confirm fixed MAINS N on 2/7 and Y on 5. No stable per-zone MAINS mapping can be inferred from this run.

Each one-second stage currently sends only eight frames (roughly a quarter-second burst), then waits through the remainder of the dwell. These long refresh gaps differ substantially from the original panel's continuously recurring frames. Interrupted refresh is a plausible cause of flickering, but no controlled continuous-refresh comparison has established that cause. Stock SPI inter-byte gaps also remain. Matched readback verifies transmitted bits, not correct display update timing.

Before assigning more MAINS semantics, test sustained device-side refresh for the whole dwell with measured frame intervals, then change the zone payload while maintaining that refresh. This observation is recorded as qualitative flicker, not a new flash-command mapping. No further hardware run was performed for this report.


### Buffered refresh replaces burst-and-hold

User reported the display was clearing and requested a buffer that keeps sending the current state. Replaced live zone-walk scheduling with a two-command look-ahead queue: up to two compact frames per command, 19 ms local delay after each frame, continuous queue replenishment and no deliberate host dwell sleep. The firmware's RX FIFO is 128 bytes; compact decimal commands keep both outstanding payloads below that capacity. Long verbose batch strings must not be pipelined into that small FIFO.

[First buffered attempt](captures/keypad/tx-zones257-buffered-01.json) sent correct bytes but stopped because its decimal response format was not supported by the original hex-only parser. The queued response was drained and cleanup succeeded. Updated the parser with a regression test.

[Successful buffered repeat](captures/keypad/tx-zones257-buffered-02.json) ran zones 2,5,7 with 31 frames each and eight restore frames: **101 matching status readbacks**, no run or cleanup errors, final HiZ and BP supply off. Host batch-completion gaps ranged 46–94 ms for one/two-frame commands. Stage first/last completion times were 0.125–1.360 s, 1.438–2.657 s and 2.750–3.953 s. This is approximately 1.3 seconds per nominal one-second stage, not exact one-second timing. Terminal processing overhead remains.

The Rigol timebase/trigger and follow-up state calls returned USB I/O errors. **No scoped buffered timing or visual flicker improvement was verified.** Queueing removes the deliberate three-quarter-second silence but does not prove faithful continuous 32 ms frame spacing, eliminate stock SPI byte gaps or validate MAINS semantics. The user observation of clearing is recorded; refresh interruption as its cause remains a hypothesis pending comparison. [Current harness guide](keypad-tx.md).


### Buffered 2/5/7 repeat 03

Repeated 2→5→7 three times using queued refresh, 31 frames per stage and eight restore frames. [Run evidence](captures/keypad/tx-zones257-buffered-03.json): all 287 status readbacks matched, nine stages completed, no run or cleanup errors. Final HiZ and BP supply off. No new scope capture; user assessment of flicker/clearing pending.

### ESP32 continuous refresh — 2026-09-15

Buffered BP repeat 03 was subsequently judged worse by the user. The standalone firmware/keypad_bench/keypad_bench.ino was compiled using Arduino-ESP32 3.3.11 and flashed on COM10 with hash verification. GPIO25/26 drive Clock/Data transistor bases; GPIO32/33 sense Clock/Data through dividers.

The hardware timer schedules 500 us bits and 32 ms frames, with display changes at frame boundaries. These are programmed timings; no fresh scope measurement was made. Running walk 2 5 7 produced 111 frames at the first check, with zero status mismatches and zero low Clock samples. Wire frames: zone 2 FF C7 BD, zone 5 FF C7 AF, zone 7 FF C6 BF.

User confirmed a steady sequence, no flickering, and MAINS staying on. This is a hardware-verified visual improvement over BP refresh. It does not isolate the exact BP timing defect or prove independent MAINS control.

A subsequent full LED sweep uses baseline FF C7 FF, zones 1–8 individually, joint ARMED/S1 FF C7 BF, S2 candidate FF 87 FF, and MAINS candidate FF E7 FF, with baseline intervals between status stages. See captures/keypad/esp32-full-led-sweep-01.json for serial evidence. Visual results of this full sweep remain pending; candidate controls must not be treated as verified.

### ESP32 status LED controls visually confirmed — full sweep 02

Evidence: captures/keypad/esp32-full-led-sweep-02.json. Continuous refresh remained active; final counters showed 5789 cumulative frames, zero status mismatches and zero low Clock samples.

User reported the status stages in order: S1 + ARMED, then S2 + ARMED, then MAINS off.

| Physical wire frame | Change from FF C7 FF | User-confirmed outcome |
| --- | --- | --- |
| FF C7 BF | Clear B3 mask 40 | S1 + ARMED illuminate |
| FF 87 FF | Clear B2 mask 40 | S2 + ARMED illuminate |
| FF E7 FF | Set B2 mask 20 | MAINS turns off |

These results demonstrate steady paired activation under ESP32 continuous refresh. They supersede treating S2 activation as an unverified candidate for this setup. ARMED appears to accompany either S1 or S2 activation; an OR relationship is a hypothesis, not yet an exhaustive truth table. Independent ARMED control, simultaneous S1/S2 activation and status flashing remain unverified. MAINS Y was previously confirmed during continuous FF C7 BD / FF C7 AF / FF C6 BF refresh; this sweep demonstrates its off control by setting B2 mask 20. No new scope capture was taken.

The user reported the three status stages only; do not infer new zone-by-zone visual confirmation from this report.

### All-LED synthetic flashing visually confirmed

After uploading the flashall command and leaving it running independently on the ESP32, the user confirmed the result looked good. This confirms the combined all-LED flashing display using FF 84 80 / FF E7 FF at 500 ms per phase with continuous refresh. The first post-start check showed 71 frames, zero status mismatches and zero low Clock samples. Flashing was left running.

This verifies software-generated flashing of the combined display; it does not establish a native keypad flash command or independent ARMED control.
