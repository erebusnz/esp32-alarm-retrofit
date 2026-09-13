# Micron command bytes and observed states

This is the consolidated byte/bit reference for the unmarked Micron keypad under investigation. Updated through disarming after the zone-3 short alarm on 2026-09-14. **Measured associations are distinguished from external-source predictions and unresolved hypotheses.** A status bit describes observed display behaviour; it does not by itself identify an electrical zone condition, tamper, alarm memory, or bus transmitter.

## Where the evidence is saved

| Location | Contents |
|---|---|
| [keypad.md](keypad.md) | Chronological experiment log, user-reported LEDs, wiring, actions, qualifications |
| [captures/keypad](captures/keypad) | Raw `.bin` samples and matching `.json` metadata, decoded frames and counts |
| [reference-data/micron](reference-data/micron) | Synthetic controlled-change cases and capture interpretations through the external model |
| [micron-reference.md](micron-reference.md) | Python helper usage, provenance, source-versus-bench differences |
| This document | Current byte meanings, state comparisons, exact deltas, evidence links and open questions |

Capture JSON stores `analysis.frames` with `start_s`, `pulses`, `bits`, and `hex_msb_first`; `analysis.frame_counts` preserves the histogram. The companion `.bin` contains chronological samples, one byte per sample, bit n = IO n. Current capture wiring is **IO1 Clock, IO2 Data**, through the verified low-voltage sense outputs. Metadata timestamps are UTC; filenames/session labels need not have the same calendar date as UTC.

## Conventions and framing

- User shorthand: **F = flashing, Y = steady, N = off**. An inferred state is explicitly marked below.
- Hex bytes below are physical-wire values, high = 1, chronological bytes **B1 B2 B3**, each MSB first. Bits within a byte are `b7` through `b0`.
- Captured frames normally contain 24 clock pulses, about 500 µs apart, recurring about every 32 ms with an approximately 20 ms gap. These measurements do not establish direction or which device drives each portion.
- The source comparison uses inverted bytes: `normalized_byte = wire_byte XOR FF`; `command = (B1 XOR FF) >> 1`; `status = ((B2 XOR FF) << 8) | (B3 XOR FF)`.
- B1 bit 0 is ignored by the source decoder. Its role on this hardware is not established. No checksum has been identified.
- Most short captures use 100 kHz sampling and sample Data 50 µs after the physical Clock rising edge. The capture script groups edges separated by more than 5 ms and omits partial boundary groups. Long captures use coarser settings noted below.

Example: `FF C7 E0` gives command `00`, normalized bytes `00 38 1F`, and status `381F`. `FF E7 E0` gives status `181F`; the sole changed wire bit is B2 mask `20`.

**F is not yet a decoded flash-mode field.** We observe particular bits changing across frames while the user reports flashing LEDs. LED phase was not synchronized to sample timestamps. Compare whole pattern sets, or match the other varying bits before computing an XOR; arbitrary frames from two captures can produce misleading deltas.

## LED control inventory for a replacement board

Inventory at the pause after the zone-3 armed short/disarm tests. **No LED has yet been verified by transmitting from our own board.** “Known” below means capture-supported association with an observed display state, not proven independent output control. All masks and 0/1 values refer to physical-wire B2/B3, not inverted normalized status.

- **K**: capture-supported state/bit association.
- **K joint**: observed only with S1 and ARMED together; independent control unresolved.
- **G**: guessed/extrapolated recipe, not measured for that LED/state.
- **?**: no usable recipe. Merely observing an LED off does not establish its controlling bit.
- **Vary**: the bit varies in captured frames during visible flashing. This is not proof that arbitrary toggling produces the desired flash, or that there is no separate flash-mode mechanism.

| LED | Candidate wire field | Y: steady | N: off | F: flashing | Limits for a new sender |
|---|---|---|---|---|---|
| MAINS | B2 `20`; startup candidate B2 `10` | **G:** startup B2 masked by `30` = `10` | **?** | **K:** B2 `20` varies; B2 `10` is 0 in established F captures | Startup Y mapping is confounded; steady AC Y capture invalid. Do not assume ordinary active-low LED behaviour. |
| ARMED | B3 `40`, jointly associated with S1 | **K joint:** 0 | **K joint:** 1 | **K joint:** varies | No independent ARMED field identified. The temporary S1 N / ARMED Y report was corrected. |
| S1 | B3 `40` | **K joint:** 0 | **K joint:** 1 | **K joint:** varies | S1 and ARMED always co-vary in confirmed reports; cannot promise separate control. |
| S2 | B2 `40` from external source | **G:** 0 | **G:** 1; consistent with observed N | **G:** vary | Only N observed; no controlled change validates the source assignment. |
| 1 | B3 `01`, accompanied by B2 `08` | **K:** B3 bit 0, B2 `08` clear in tests | **K:** B3 bit 1, B2 `08` set in tests | **G:** vary B3 `01`; companion-bit behaviour unknown | We have not isolated B3 `01` from the accompanying B2 change by transmission. Preserve the measured pair when replaying references. |
| 2 | B3 `02` | **K:** 0 | **K:** 1 | **G:** vary | Y/N isolated and combined with other zones; F not tested. |
| 3 | B3 `04` | **K:** 0 | **K:** 1 | **K:** varies | All three observed; F isolated after disarm while S1/ARMED N. |
| 4 | B3 `08` | **K:** 0 | **K:** 1 | **G:** vary | Y/N tested; F not tested. |
| 5 | B3 `10` | **K:** 0 | **K:** 1 | **G:** vary | Y/N tested; F not tested. |
| 6 | B3 `20` | **G:** 0 | **K:** 1 | **K:** varies | No steady Y reference; F/N isolated after restoring EOL and cycling arm/disarm. |
| 7 | B2 `01` | **K:** 0 | **K:** 1 | **G:** vary | Measured zone mapping overrides external source name beep2; F not tested. |
| 8 | B2 `02` | **K:** 0 | **K:** 1 | **G:** vary | Y/N tested; F not tested. |

Evidence: [initial zone changes](#initial-controlled-indicator-changes), [armed/disarmed and zone-6 states](#arm-alarm-disarm-and-zone-6-clearing), [MAINS startup](#mains-startup-transition-and-excluded-capture), [isolated zone-3 flashing](captures/keypad/2026-09-14-disarmed-after-zone3-short-01.json), and [zone-1 paired-bit reversal](captures/keypad/2026-09-14-disarmed-zone1-restored-zone2-eol-zone7-open-01.json).

For implementation, retain the measured whole-frame sequences as replay references. A per-LED API can expose these candidate masks, but must not mark guessed states, independent S1/ARMED control, or flashing synthesis as validated. We still need to verify the panel-to-keypad driving arrangement, electrical output stage, frame/edge timing and actual visible responses when sending. Source key-write logic describes key emulation and does not by itself validate a replacement panel's LED-driving implementation. No hardware transmission is being performed as part of this inventory.

## Proposed Bus Pirate transistor output interface

**Design proposal, not built or transmission-tested.** Purpose: let a Bus Pirate 5 emulate a panel's Clock/Data voltage levels for this keypad. It complements the existing divider inputs; dividers alone cannot translate a 3.3 V output up to the approximately 13–14 V measured on the original bus.

### Circuit: two NPN open-collector stages

Use one identical circuit for Clock and one for Data. The NPN sinks current to make a low; a resistor to the keypad's DC supply produces the high when the transistor is off. This is conditional on the keypad accepting this drive arrangement; the original output topology and bus ownership remain unverified.

```text
                    Keypad DC +12 V rail (measured bus supply)
                                |
                           Rp 4.7 kohm
                                |
                                +-------- Clock OR Data terminal
                                |                  |
                                C                  +--39k--+--> BP sense input
BP drive pin --- Rb 1k ---+--- B  Q (2N3904)                 |
                         |      E                         10k
                       Rbe      |                          |
                       47k      |                          |
                         |      |                          |
BP GND ------------------+------+--------------------------+--- keypad 0V
```

This diagram is one channel, repeated twice. The 39k/10k branch represents the existing receive divider, with the scope-verified sense levels; actual installed resistor values should be checked before relying on the calculated values below. The transistor collector connects to the high-voltage line, never directly to a BP input. The emitter connects to 0V. Verify the exact manufacturer's transistor pinout before assembly.

| Part | Two-channel quantity | Proposed value / role |
|---|---:|---|
| Q | 2 | 2N3904 NPN, one per line |
| Rb | 2 | 1 kohm base current limiting resistor |
| Rbe | 2 | 47 kohm base-to-emitter resistor, holds transistor off when drive is high impedance |
| Rp | Up to 2 | 4.7 kohm, 0.25 W pull-up to keypad DC supply; fit only after identifying existing pull-ups |
| Sense dividers | 2 | Existing receive paths, retained for checking actual line levels |

The onsemi 2N3904 has a 40 V collector-emitter rating and specifies a maximum saturation voltage of 0.2 V at 10 mA collector / 1 mA base current. Check the actual part and package datasheet; this rating alone does not make the adapter a surge-protected field interface. [Manufacturer datasheet](https://www.onsemi.com/download/data-sheet/pdf/2n3904-d.pdf).

The following are design calculations, not measured performance. At 14 V with a 4.7k pull-up, the low-state pull-up current is approximately 3 mA and resistor dissipation approximately 42 mW. A nominal 3.3 V BP drive through 1k supplies roughly 2.5 mA base current assuming 0.8 V VBE, before allowing for BP output resistance and voltage drop. That provides margin for the proposed resistor load; an existing active driver is not a resistor load and must not be opposed by this transistor.

The sense divider loads the high state: with only Rp=4.7k and a 49k divider to ground, a 14 V supply gives approximately 12.77 V on the line and 2.61 V at the sense input; at 12 V, approximately 10.95 V and 2.23 V. Keypad input loading may lower these further. Do not assume these are acceptable high levels without measuring the connected keypad's response. The unloaded keypad rail must also be measured; neither the AC transformer input nor BP VOUT is the pull-up supply.

### Pin allocation and logic polarity

Retain **IO1 = Clock sense, IO2 = Data sense**. Proposed new logical roles are IO3 = Clock transistor drive and IO4 = Data transistor drive, subject to the chosen firmware mode's actual pin allocation. These are planning assignments, not configured outputs. A stock protocol mode may require different pins; establish its pin map before wiring.

Configure the BP buffer supply to 3.3 V, drive pins as push-pull logic outputs, and internal pull-ups off. Keep the external VOUT/VREF lead unconnected to the alarm supply. BP5 specifies a 1.65–5 V I/O operating range: its I/O and VOUT/VREF must not be connected directly to this 12–14 V bus. [BP5 specifications](https://docs.buspirate.com/docs/hardware/bp5rev10/introduction/).

| BP drive pin | Transistor | Bus result |
|---|---|---|
| 0 V | Off | Released; high if the pull-up and loads permit |
| 3.3 V | On | Pulled low |
| High impedance, BP pull-up disabled | Held off by Rbe | Released; verify on power-up/mode changes |

Thus `drive = NOT desired_wire_level`. Releasing the **bus** means BP output low (or verified high impedance), not BP output high. Invert Clock as well as Data when generating physical waveform levels. Do not confuse this electrical inversion with the normalized status-byte conversion; perform the conversion once at each defined layer. For example, wire byte FF means the transistor is off for all eight bit positions if we own those slots, not eight sink pulses.

### Pull-ups, line ownership and timing

For the first replacement-panel test, disconnect the original panel's **Clock and Data drivers** from the keypad; merely powering that panel off does not establish electrical isolation of its outputs. Supply the keypad separately at its established DC input and retain an appropriate common 0V. This circuit is not galvanically isolated. The earlier suspected ground-loop incident remains relevant when bonding USB ground, supply return and scope earth.

Identify whether the keypad already supplies pull-ups before fitting Rp. Additional parallel pull-ups increase sink current. If the original interface needs an actively driven high or a different idle topology, revise the output stage rather than treating this proposal as already compatible. Check both high and low levels under the actual load and at the end of the actual cable.

Keep receive sensing separate from transistor drive, particularly for Data. The 24-bit frame can contain contributions from multiple devices; B1 is associated with key responses and must not be treated as an arbitrary panel-owned output byte. Establish the Clock source and Data ownership windows, release Data for keypad responses, and use sense input to observe them. The source helper models key transmission, not a complete panel sender.

Observed targets are about 500 microseconds between clock pulses, 24 pulses per burst, approximately 32 ms recurrence and a roughly 20 ms inter-burst gap. Use captured edge timing and idle levels to design a local buffered/PIO waveform generator; do not rely on separate PC/USB commands for each edge. Neither the existing passive SUMP scripts nor the offline reference helper transmits. A suitable BP firmware mode, pin allocation and its ability to sense and transmit in the required sequence still need verification.

Pull-up rise time depends on total cable/input capacitance. For the simplified resistor network above, R effective is approximately 4.29k and 10–90 percent rise time is approximately `2.2 * R * C`: about 9.4 microseconds at 1 nF or 94 microseconds at 10 nF. These illustrative values are not measured bus capacitance. Check rise/fall times, settling at the sample edge, and transistor turn-off/storage effects before choosing the final Rp.

### Bring-up sequence

1. Assemble and check one stage off-bus, with a current-limited DC supply and known pull-up load. Keep the transistor released by default. Establish the intended ground arrangement first.
2. Ask the user to connect scope probes before any new scope measurement, as required for this session. Measure collector and sense-node high/low levels with static BP low/high drive, then verify the pulse waveform. Repeat for the other stage.
3. Confirm original panel Clock/Data isolation, keypad power, existing pull-ups and wiring. Connect the keypad only after the standalone stage behaves as calculated; recheck levels with the keypad load.
4. Implement the verified ownership/timing sequence, then replay a known steady display reference. Compare measured wire bytes and actual LEDs; only then promote a capture-supported mapping to transmitter-verified control.

This section authorizes no automatic drive or probe changes: it records the requested construction proposal. Component values are starting points for bench validation, not a completed replacement-board electrical specification.

## Bit map

“Measured” means a controlled display comparison supports the association, not a complete protocol specification. Physical 0 = Y and 1 = N is supported for the steady zone comparisons; zone 6 has only been isolated as F versus N.

| Byte/bit | Serial bit (1–24) | Wire mask | Normalized status mask | Association and evidence limit |
|---|---:|---|---|---|
| B1 b7..b1 | 1–7 | `FE` | — | Seven-bit key command after inversion and right shift; keys 1–3 measured |
| B1 b0 | 8 | `01` | — | Ignored by source; actual hardware meaning unknown |
| B2 b7 | 9 | `80` | `8000` | Source `beep1`; clears with B3 `80` in beep-associated captures; exact sound function unverified |
| B2 b6 | 10 | `40` | `4000` | Source S2; user has only reported S2 N in labelled comparisons, wire bit 1; no independent Y/F test |
| B2 b5 | 11 | `20` | `2000` | Strong MAINS flash association: sole varying bit when MAINS is the only reported F; source `m` |
| B2 b4 | 12 | `10` | `1000` | Startup/MAINS-related candidate: 1 in early stable startup, 0 later; startup is confounded |
| B2 b3 | 13 | `08` | `0800` | Extra change with zone 1 Y→N, then restored in the initial test; reproduced in the disarmed zone-1 EOL test and clears when EOL is moved to zone 2; meaning unresolved |
| B2 b2 | 14 | `04` | `0400` | Unknown; normally physical 1 in labelled stable captures |
| B2 b1 | 15 | `02` | `0200` | Measured zone 8: Y=0, N=1 |
| B2 b0 | 16 | `01` | `0100` | Measured zone 7: Y=0, N=1; conflicts with source name `beep2` |
| B3 b7 | 17 | `80` | `0080` | Source `beep3`; clears with B2 `80` around beep events; exact selector unverified |
| B3 b6 | 18 | `40` | `0040` | S1-associated: N=1, Y=0, F varies. ARMED co-varies with S1 in all controlled comparisons; no separate ARMED mapping |
| B3 b5 | 19 | `20` | `0020` | Measured zone 6 F/N: F varies, N=1; steady Y not tested |
| B3 b4 | 20 | `10` | `0010` | Measured zone 5: Y=0, N=1 |
| B3 b3 | 21 | `08` | `0008` | Measured zone 4: Y=0, N=1 |
| B3 b2 | 22 | `04` | `0004` | Measured zone 3: Y=0, N=1; F varies at this bit, isolated after disarming from the short alarm |
| B3 b1 | 23 | `02` | `0002` | Measured zone 2: Y=0, N=1 |
| B3 b0 | 24 | `01` | `0001` | Measured zone 1: Y=0, N=1; accompanied by unexplained B2 `08` in the isolated test |

## Initial controlled indicator changes

Baseline: **MAINS F, ARMED F, S1 F, S2 N, zones 1–5 Y, 6 F, 7–8 N**. B1 remains `FF`. Baseline pattern set is `FF {C7,E7} {80,E0}`: all four combinations occur. Braces in this table mean the Cartesian product, not a literal packet.

The XOR column compares corresponding phases against this baseline, **not against the immediately preceding row**. Zone 2's restoration before the zone-3 test and zone 5's restoration before the zone-7 test were inferred from bytes, not separately reported.

| Capture | Change from baseline | Wire frames | Phase-matched XOR B1 B2 B3 | Complete frames |
|---|---|---|---|---:|
| [01](captures/keypad/2026-09-13-indicators-01.json) | Baseline | `FF {C7,E7} {80,E0}` | `00 00 00` | 39 |
| [02](captures/keypad/2026-09-13-indicators-02.json) | Zone 1 N | `FF {CF,EF} {81,E1}` | `00 08 01` | 39 |
| [03](captures/keypad/2026-09-13-indicators-03.json) | Zone 1 restored Y | Baseline | `00 00 00` | 39 |
| [04](captures/keypad/2026-09-13-indicators-04.json) | Zone 2 N | `FF {C7,E7} {82,E2}` | `00 00 02` | 40 |
| [05 repeat](captures/keypad/2026-09-13-indicators-05-repeat.json) | Zone 3 N; zone 2 Y inferred | `FF {C7,E7} {84,E4}` | `00 00 04` | 39 |
| [06](captures/keypad/2026-09-13-indicators-06.json) | Zone 3 Y, zone 4 N | `FF {C7,E7} {88,E8}` | `00 00 08` | 39 |
| [07](captures/keypad/2026-09-13-indicators-07.json) | Zone 4 Y, zone 5 N | `FF {C7,E7} {90,F0}` | `00 00 10` | 39 |
| [08](captures/keypad/2026-09-13-indicators-08.json) | Zone 7 Y; zone 5 Y inferred | `FF {C6,E6} {80,E0}` | `00 01 00` | 39 |
| [09](captures/keypad/2026-09-13-indicators-09.json) | Zone 7 N, zone 8 Y | `FF {C5,E5} {80,E0}` | `00 02 00` | 40 |
| [10](captures/keypad/2026-09-13-indicators-10.json) | Zone 7 Y, zone 8 N | Same as 08 | `00 01 00` | 40 |
| [11](captures/keypad/2026-09-13-indicators-11.json) | Zones 7–8 N; baseline restored | Baseline | `00 00 00` | 40 |

The [first zone-3 capture](captures/keypad/2026-09-13-indicators-05.json) also has one `FF C7 C4` frame among 39; the repeat has only the four expected patterns. Preserve this as a phase/outlier observation, not another zone mapping. Attempts with 0 Ω, 4.7 kΩ and 9.4 kΩ did not stop zone 6 flashing; there is no separately labelled capture for each resistor attempt.

## Arm, alarm, disarm and zone-6 clearing

These captures followed a user factory-reset attempt; successful factory reset was not independently verified. LED states below are user reports. Each capture has 39 complete frames. Counts are written as `frame × count`.

| Capture | MAINS / ARMED / S1 / S2 | Zones 1–5 / 6 / 7–8 | Exact histogram |
|---|---|---|---|
| [Disarmed baseline](captures/keypad/2026-09-14-disarmed-baseline-01.json) | F / N / N / N | Y / F / N | `FF C7 C0` ×10; `FF C7 E0` ×10; `FF E7 E0` ×10; `FF E7 C0` ×9 |
| [Armed baseline](captures/keypad/2026-09-14-armed-baseline-01.json) | F / Y / Y / N | N / N / N | `FF C7 BF` ×20; `FF E7 BF` ×19 |
| [Zone 6 alarm](captures/keypad/2026-09-14-zone6-alarm-01.json) | F / F / F / N | N / F / N | `FF E7 FF` ×10; `FF E7 9F` ×10; `FF C7 9F` ×10; `FF C7 FF` ×9 |
| [Disarmed after alarm](captures/keypad/2026-09-14-disarmed-after-zone6-alarm-01.json) | F / N / N / N | Y / F / N | `FF E7 C0` ×11; `FF C7 C0` ×10; `FF C7 E0` ×10; `FF E7 E0` ×8 |
| [Armed after EOL restored](captures/keypad/2026-09-14-armed-zone6-eol-restored-01.json) | F / Y / Y / N | N / N / N | `FF C7 BF` ×19; `FF E7 BF` ×20 |
| [Disarmed, zone 6 cleared — current baseline](captures/keypad/2026-09-14-disarmed-zone6-cleared-01.json) | F / N / N / N | Y / N / N | `FF C7 E0` ×20; `FF E7 E0` ×19 |

The controlled conclusions are:

1. **Zone 6 F→N:** compare the two disarmed states. B3 changes from `{C0,E0}` to fixed `E0`. Only B3 `20` loses its variation; S1 and ARMED remain N. This isolates zone 6 more strongly than the initial jointly flashing display.
2. **S1/ARMED:** disarmed S1 N has B3 `40` set; armed S1 Y has it clear; alarm S1 F has it varying. Since ARMED follows exactly the same reported states, this cannot identify an independent ARMED bit.
3. **Clean disarmed→armed:** matching B2 phases, `FF C7 E0` → `FF C7 BF` gives XOR `00 00 5F` (same for E7). The low five bits change for zones 1–5 and bit `40` changes for S1/ARMED. Bit `20` stays set, consistent with zone 6 N. Do not label the whole `5F` an arm command.
4. **Armed→alarm:** B3 `BF` → `{9F,FF}` changes zone-6 bit `20` and S1-associated bit `40` across phases. Other zones remain off.
5. **MAINS F:** B2 `{C7,E7}` persists even when every other LED is steady/off; XOR is `20`. This is the strongest current evidence for the MAINS flash association.

The user proposed that the earlier zone-6 flashing indicated tamper memory caused by adding/removing the EOL resistor. Restoring an EOL resistor, cycling arm/disarm, and finally observing disarmed zone 6 N supports a clearable indication. **It does not distinguish tamper memory from alarm memory, nor identify which action cleared it.** The restored resistor value was not specified. Arming also changes zone display behaviour, so “zone LED N” alone does not prove the loop is electrically normal.

## MAINS startup transition and excluded capture

The user corrected the DC-power observation to **MAINS starts Y, then becomes F after a few seconds**, at 18 V and then 19 V with the supply in CV. [Indicators 12](captures/keypad/2026-09-13-indicators-12.json) contains the original four baseline patterns; it is not a synchronized steady-Y reference.

The [controlled startup capture](captures/keypad/2026-09-13-startup-controlled-01.json) uses a Clock-high trigger, 12.5 kHz sampling (80 µs), and 10.48576 seconds of data. It contains 324 complete frames. After initial transients, B2 is `D7` from approximately 0.64 to 3.87176 s; the first `E7` is at 3.90376 s, followed by `{C7,E7}`. Times are relative to capture trigger, not a measured battery-connection instant. The user confirmed F after the capture.

| Phase | B2 | B2 masked with `30` | Interpretation |
|---|---|---|---|
| Early stable startup | `D7` | `10` | Candidate steady-MAINS/startup phase |
| Later | `C7` / `E7` | `00` / `20` | MAINS F-associated phase |

This implicates B2 `10` as well as `20`, but startup changes other panel states. There is no independently controlled, reliable steady-MAINS-Y mapping yet. A rare `FF E7 C0` also occurs later. The [earlier startup series](captures/keypad/startup-20260913-231735/README.md) preserves two startups, transients and gaps between buffers; those transients should not be treated as steady LED references.

[Indicators 13](captures/keypad/2026-09-13-indicators-13.json), taken when powered AC reportedly made MAINS Y, has **no complete 24-pulse frames**. It is excluded from byte mapping. The panel subsequently went dark despite a reported 16 VAC reading; a ground loop or board failure was suspected, not established. [Battery check](captures/keypad/2026-09-13-battery-check.json) subsequently restored clean baseline traffic.

## Key command references

Predictions come from the [pinned external implementation](https://github.com/muxa/esphome-micron-alarm/blob/d83a84e0819f472d2f1bed6c33d221a95613b7b7/components/micron/micron.cpp), not from newly transmitting commands. B2/B3 continue carrying changing status, so a key is compared by B1 rather than requiring a fixed 24-bit frame. Predicted B1 values below use physical bit 0 = 1; the decoder also accepts that bit cleared.

| Key | Normalized 7-bit command | Predicted wire B1 | Actual capture evidence |
|---|---|---|---|
| idle | `00` | `FF` | Repeatedly measured |
| 1 | `48` | `6F` | 10 matching frames; additional `67` ×1 and `27` ×3 |
| 2 | `28` | `AF` | 14 matching frames; additional `87` ×3 and `A7` ×1 |
| 3 | `18` | `CF` | 29 matching frames; no other non-FF B1 in that buffer |
| 4 | `44` | `77` | Prediction only |
| 5 | `24` | `B7` | Prediction only |
| 6 | `14` | `D7` | Prediction only |
| 7 | `42` | `7B` | Prediction only |
| 8 | `22` | `BB` | Prediction only |
| 9 | `12` | `DB` | Prediction only |
| * | `41` | `7D` | Prediction only |
| 0 | `21` | `BD` | Prediction only |
| # | `11` | `DD` | Prediction only |

- [Key 1](captures/keypad/2026-09-13-key-1-01.json): 408 frames, including `FF` ×394. Extra bytes decode as commands `4C` (`67`) and `6C` (`27`), not `48`. Activity appears near 9.8237 s and again near 12.7995 s. User reported an immediate beep, then a delayed long beep; no audio timestamps were recorded. [Follow-up](captures/keypad/2026-09-13-key-1-followup.json) has baseline traffic.
- [Key 2](captures/keypad/2026-09-13-key-2-01.json): 408 frames, including `FF` ×390. Extra bytes decode as `3C` (`87`) and `2C` (`A7`). Key activity spans roughly 11.4091–11.9531 s; too little capture time remains to characterize the delayed beep.
- [Key 3 session](captures/keypad/key-3-20260913-233236/README.md): three buffers, 326 frames each. In [buffer 00](captures/keypad/key-3-20260913-233236/capture-00.json), `CF` spans 5.89408–6.79008 s, with `FF` ×297. Later buffers have idle B1. The 29 command frames do not match the external writer's two-repeat policy.

Keys 1 and 2 used 10 kHz sampling, 13.1072 s per buffer; the implemented rounding produces a zero-sample post-edge offset at this rate. Key 3 used 12.5 kHz and an 80 µs offset. Extra key-1/2 bytes are unresolved, and should be rechecked at higher time resolution before assigning functions.

All generated output details, seven-bit sequences, virtual drive/release traces and the ignored-bit alternatives are in [keypad-outputs.json](reference-data/micron/keypad-outputs.json), with [CSV](reference-data/micron/keypad-outputs.csv) and [table](reference-data/micron/keypad-outputs.md). They hold status at normalized `381F` (wire `C7 E0`). Only 2 key-1, 4 key-2 and 8 key-3 measured frames match those entire fixed reference frames; differing status phases account for why full-frame matching is too restrictive. This does not resolve the extra command values above.

## Beep-related status changes

The source names status `8000`, `0100`, `0080` as beep fields 1, 2, 3. On this keypad, `0100` is independently associated with zone 7, so these names cannot be copied as established hardware meanings.

In the key-3 first buffer, one `CF 67 60` clears both B2 `80` and B3 `80` relative to `CF E7 E0` (XOR `00 80 80`). In [buffer 01](captures/keypad/key-3-20260913-233236/capture-01.json), 14 frames at approximately 3.01928–3.43528 s are `FF 47 60`, `FF 67 60`, `FF 67 00`, or `FF 47 00`. Relative to matching baseline phases, the same two high bits are cleared. Their duration including the final frame interval is approximately 0.448 s.

That later event begins about 8.58 s after the first `CF` using host-buffer timing plus sample offsets; gaps between buffers limit timing precision. The user reported beep, pause, long beep, but there is no synchronized audio measurement. Treat `00 80 80` as a **beep-associated candidate mask**, not a confirmed short/long-beep command or universal delay.

## External model limits

The Python model ports a five-zone Lynx source pinned to commit `d83a84e0819f472d2f1bed6c33d221a95613b7b7`. Bench zone-7/8 observations extend beyond that source's zone labels. Source meanings, deterministic Python initialization, and simulated GPIO behaviour must remain distinguishable from physical observations.

The source receives on a logical falling edge, rejects intervals below 100 µs, and resets framing on an integer-millisecond gap greater than 30 ms. Our physical-rising capture convention requires polarity/edge reconciliation. The measured inter-burst gap is about 20 ms: the literal source framing model does not continuously parse this bench stream; the helper's explicit 5 ms override does. The source writer queues two repeats and uses at least 240 ms dispatch spacing; measured keypad repetition differs. No active keypad emulation has validated those timings here. See [helper details](micron-reference.md) and [controlled sweep](reference-data/micron/sweep.json).

## Recording the next change

For each experiment, retain the raw `.bin` and capture `.json`, and add the following here or to the chronological log before promoting a mapping:

1. Full LED vector: MAINS, ARMED, S1, S2, zones 1–8, using F/Y/N; mark unknown/unreported values rather than silently carrying them forward.
2. Exact action and loop/resistor configuration, power arrangement, capture settings, and whether the state stayed stable throughout.
3. Before/after capture links, complete-frame counts, all distinct frames and frequencies, plus partial/outlier groups separately.
4. Changed byte and bit masks, with phase matching stated. Record normalized status alongside wire values when comparing source code.
5. What the experiment isolates, what remains confounded, and whether the mapping is measured, predicted, or only a hypothesis.

Most useful remaining distinctions: independent S1/ARMED behaviour; S2 Y/F; zone 6 steady Y; the extra B2 `08` in the zone-1 test; keys 4–9, 0, * and #; higher-resolution key-1/2 and synchronized beep observations; and a reliable steady-MAINS-Y comparison after the power/grounding setup is resolved. Probe changes require asking the user to connect them first.


## Startup repeat: 2026-09-14, controlled capture 02

[Capture JSON](captures/keypad/2026-09-14-startup-controlled-02.json) and [raw samples](captures/keypad/2026-09-14-startup-controlled-02.bin). The user prepared the powered-off panel, capture was armed waiting for Clock high, and the user was then instructed to power on without pressing buttons. The user replied **F** to confirm MAINS flashing. No synchronized LED timestamp or fresh full LED vector was obtained.

Settings: 12.5 kHz, 131072 samples, 10.48576 s; Data sampled 80 µs after Clock rising. The decoder retained 324 complete 24-pulse frames. It deliberately discards first/last edge groups, so the first row below is the first retained complete frame, not necessarily the first startup bus activity. Raw samples preserve the boundary activity.

Times are frame-start seconds relative to acquisition trigger, not host arm time or a measured power-connection instant. Consecutive identical frames are grouped; end times are the start of the last frame in each run.

| First frame (s) | Last frame (s) | Wire B1 B2 B3 | Frames |
|---:|---:|---|---:|
| 0.09648 | 0.09648 | `FF DF FF` | 1 |
| 0.12848 | 0.12848 | `FF DF 7F` | 1 |
| 0.16048 | 0.16048 | `FF 5F 7F` | 1 |
| 0.19248 | 0.19248 | `FF 5F 7E` | 1 |
| 0.22448 | 0.22448 | `FF 57 7E` | 1 |
| 0.25640 | 0.25640 | `FF 57 70` | 1 |
| 0.28840 | 0.35240 | `FF 57 60` | 3 |
| 0.38440 | 0.41640 | `FF D7 E0` | 2 |
| 0.44840 | 0.48040 | `FF 57 60` | 2 |
| 0.51240 | 0.54440 | `FF D7 E0` | 2 |
| 0.57640 | 0.60840 | `FF 57 60` | 2 |
| 0.64040 | 3.87216 | `FF D7 E0` | 102 |
| 3.90416 | 10.43160 | `FF E7 E0` / `FF C7 E0` | 205 |

Full histogram: `FF DF FF` ×1, `FF DF 7F` ×1, `FF 5F 7F` ×1, `FF 5F 7E` ×1, `FF 57 7E` ×1, `FF 57 70` ×1, `FF 57 60` ×7, `FF D7 E0` ×106, `FF E7 E0` ×103, `FF C7 E0` ×102.

The stable run from 0.64040 to 3.87216 s is `FF D7 E0`. At 3.90416 s it becomes `FF E7 E0`, then `FF C7 E0` at 3.93616 s, continuing those two patterns. B1 stays `FF` throughout all retained frames, and B3 stays `E0` after the early transients. The stable transition therefore isolates B2: `D7 XOR E7 = 30`, followed by `E7 XOR C7 = 20`. Normalized status changes from `281F` to `181F` / `381F`.

The previous controlled capture first reached E7 at 3.90376 s, versus 3.90416 s here (difference 0.00040 s in trigger-relative frame times). This reproduces the roughly 3.9-second startup transition; it is not a measurement of the exact visible LED transition. Early transient bytes differ from the earlier startup, so they must remain state-dependent observations rather than a universal fixed boot string. The early `57 60` versus `D7 E0` difference is `80 80` across B2/B3, matching the existing beep-associated candidate mask, but no beep timing was reported for this run.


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
