# Micron keypad interface

Hardware and protocol reference for connecting an eight-zone Micron alarm keypad to a replacement controller. The interface provides key input, eight zone indicators, S1/S2 and ARMED indicators, a MAINS indicator, and an audible beeper.

This document describes the eight-zone keypad used by this project. Its exact model is unknown. Check other keypad variants independently. The ESPHome driver is still planned.

## Electrical interface

Open the [KiCad project](../pcb/alarm-retrofit.kicad_pro) and select [Keypad](../pcb/keypad.kicad_sch), sheet 9. With the components facing you and the zone terminals at the bottom, **J13 KEYPAD** is on the right edge above J10 K7612. Its terminals read from top to bottom as follows.

| J13 pin | Silkscreen | Keypad terminal | Function |
|---|---|---|---|
| 4 | DATA | Data | Shared key-response and display-status line |
| 3 | CLK | Clock | Controller-generated clock |
| 2 | GND | 0V | Common supply and signal return |
| 1 | +12V | +12V | About 13 V on AC and battery voltage minus path losses on backup |

Disconnect the original panel and match wires by function at the keypad. Verify the keypad's supply tolerance and current draw before use. The keypad and both bus pull-ups share [F3](power.md), a resettable fuse with a 200 mA hold rating.

Clock and Data use approximately **0–14 V bus levels** and idle high. They require level conversion before connecting to a 3.3 V microcontroller. The controller uses an open-collector output on each line and separate inputs to sense the bus voltage.

### Output and input circuits

Use an NPN transistor to pull each bus line low. A pull-up to the keypad supply returns the line high when the transistor is off. A base-to-emitter resistor holds the transistor off while the MCU output is high impedance.

| MCU drive | Transistor | Bus state |
|---|---|---|
| Low | Off | Released by the driver, pulled high |
| High | On | Pulled low |
| High impedance | Off through base-to-emitter resistor | Released |

**The transistor drive is inverted relative to the wire level.** Release the line to send a wire-level 1.

The interface is designed for an **11–14 V keypad rail** and a **3.3 V ESP32 rail**.

| Component | Clock | Data | Connection |
|---|---|---|---|
| [MMBT3904](https://www.onsemi.com/download/data-sheet/pdf/mmbt3904lt1-d.pdf) sink, SOT-23 | Q5 | Q6 | Base pin 1, emitter pin 2 to 0V, collector pin 3 to bus |
| 1 kΩ base resistor | R66 | R72 | MCU output to transistor base |
| 47 kΩ base pull-down | R67 | R73 | Base to 0V |
| Bus pull-up, 1%, 0.5 W | R68, 1 kΩ | R74, 2.2 kΩ | Bus to fused keypad supply |
| [2N7002K](https://www.vishay.com/docs/71333/2n7002k.pdf) receiver | Q7 | Q8 | Gate pin 1, source pin 2 to 0V, drain pin 3 to MCU sense |
| Two 33 kΩ, 1% resistors | R69/R70 | R75/R76 | Wire to gate, then gate to 0V |
| 10 kΩ, 1% sense pull-up | R71 | R77 | Drain to ESP32 3.3 V |

Both sense inputs are **inverted**. A released wire turns on its MOSFET and reads LOW. Pulling the wire low turns the MOSFET off, so the 10 kΩ pull-up takes the sense input HIGH. Connect the ESP32 to the drains only. The gates see approximately half the wire voltage.

At 11 V with only the board pull-ups and 66 kΩ dividers, nominal released levels are **10.84 V Clock** and **10.65 V Data**. Verify both sense signals with the installed cable. At 14 V the board Data pull-up alone can supply up to **6.43 mA** into a grounded wire. Check that the keypad pulls Data to **1.0 V or less at the controller** during a reply and that `KP_DATA_SENSE_N` goes HIGH.

Keypad 0V, MCU ground, NPN emitters and MOSFET sources share a reference. This circuit provides no galvanic isolation. Field wiring also requires suitable transient protection and power conditioning.

### ESP32 pin assignment

| Function | Net | U2 pad | ESP32 GPIO |
|---|---|---|---|
| Clock drive | `KP_CLOCK_DRIVE` | 16 | 13 |
| Data drive | `KP_DATA_DRIVE` | 26 | 4 |
| Clock sense | `KP_CLOCK_SENSE_N` | 37 | 23 |
| Data sense | `KP_DATA_SENSE_N` | 8 | 32 |

Keep both output transistors off during startup, reset and shutdown. Read both sense inputs independently of the output state, particularly while receiving key responses.

## Protocol

### Representation and frame layout

A frame contains **24 bits**, grouped as **B1 B2 B3**, with each byte transferred **most significant bit first**. Frame examples use physical wire levels, with **high = 1 and low = 0**. Command values use the decoded seven-bit representation.

| Field | Slots | Data ownership | Contents |
|---|---|---|---|
| B1 | 1–8 | Keypad | Key response, normally `FF` when idle |
| B2 | 9–16 | Controller | Display and beeper status, upper byte |
| B3 | 17–24 | Controller | Display and beeper status, lower byte |

The controller generates all 24 clocks. It releases Data throughout B1 and samples the keypad response, then drives B2/B3 while continuing to sample the wire. The `FF` prefix in display examples means **release the first eight slots**. The received byte can differ when a key is pressed.

Use the following conversion for the active-high command and status.

```text
command           = (B1 XOR 0xFF) >> 1
normalized_status = ((B2 XOR 0xFF) << 8) | (B3 XOR 0xFF)
```

Invert the GPIO drive and sense values when converting between ESP32 logic and physical wire levels.

### Timing

| Parameter | Value |
|---|---|
| Frame period, start to start | 32 ms |
| Bit period | 500 µs, equivalent to 2 kHz |
| Clock low duration | 250 µs |
| Clock high duration within a bit | 250 µs |
| Receive sample | 150 µs after Clock release |
| Active burst | 12 ms |
| Inter-burst idle | Approximately 20 ms |

Repeat this sequence for each bit.

1. Pull Clock low and set Data for the slot. Keep Data released throughout B1.
2. Release Clock after 250 µs.
3. Sample Data and Clock at 400 µs from the bit start.
4. Begin the next bit at 500 µs, without pauses at byte boundaries.

Relative to frame start, release Clock for the final bit at **11.75 ms**, take the final sample at **11.90 ms**, and release Data at **11.95 ms**. Leave both lines released until the next frame starts at **32 ms**. Do not add a clock pulse to release Data.

Keypad-driven Data can change approximately 40–60 µs after Clock rises. Sample 150 µs after Clock release to allow settling time. Sampling at 50 µs can produce incorrect key codes. The full timing tolerances are unknown.

**Keep refreshing even when the display is unchanged.** An output can remain latched when the clock stops. Send an explicit clear frame before stopping, especially for the beeper. Use a local timer-driven engine, apply status changes at frame boundaries, and keep serial communication and blocking application work outside the timing path.

## Display and beeper status

The baseline **`FF C7 FF`** lights MAINS only and silences the beeper. Preserve unspecified bits when modifying the status.

The defined output bits are **active low**. Clear a bit to activate the output and set it to deactivate it.

| Output | Byte | Mask | Effect when cleared |
|---|---|---|---|
| Zone 1 | B3 | `01` | Zone 1 on |
| Zone 2 | B3 | `02` | Zone 2 on |
| Zone 3 | B3 | `04` | Zone 3 on |
| Zone 4 | B3 | `08` | Zone 4 on |
| Zone 5 | B3 | `10` | Zone 5 on |
| Zone 6 | B3 | `20` | Zone 6 on |
| Zone 7 | B2 | `01` | Zone 7 on |
| Zone 8 | B2 | `02` | Zone 8 on |
| S1 | B3 | `40` | S1 and ARMED on |
| S2 | B2 | `40` | S2 and ARMED on |
| MAINS | B2 | `20` | MAINS on |
| Beeper | B3 | `80` | Beep request |

ARMED lights when S1 or S2 is active. Turn both off to extinguish ARMED. These bits control indicators only. They cannot arm the panel.

For a short key-feedback beep, clear B3 `80` for approximately **100 ms**, then restore it. Other sound modes are unspecified.

### Frame examples

| Display request | Frame |
|---|---|
| Baseline, MAINS on | `FF C7 FF` |
| Zone 1 only, MAINS on | `FF C7 FE` |
| Zone 7 only, MAINS on | `FF C6 FF` |
| S1 + ARMED, MAINS on | `FF C7 BF` |
| S2 + ARMED, MAINS on | `FF 87 FF` |
| All LEDs off | `FF E7 FF` |
| All LEDs on | `FF 84 80` |

Implement flashing by alternating display states while maintaining the 32 ms refresh period. For example, alternate the all-on and all-off frames every **500 ms** for a one-second flash cycle. No native flash-mode command is defined.

The meanings of B2 `04`, `08`, `10` and `80` remain unspecified. Retain their baseline values. The application decides how zone faults, alarm memory, arming and power status map to that display.

## Key input

The seven-bit key commands below use the [Micron key definitions from muxa/esphome-micron-alarm](https://github.com/muxa/esphome-micron-alarm/blob/d83a84e0819f472d2f1bed6c33d221a95613b7b7/components/micron/micron.h). Decode the first wire byte with this expression.

```text
command = (B1 XOR 0xFF) >> 1
```

B1 bit 0 is ignored. Either value maps to the same command. Its protocol role is unspecified. An idle byte of `FF` produces command `00`.

| Key | Command | Wire B1 with bit 0 set |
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
| 0 | `21` | `BD` |
| * | `41` | `7D` |
| # | `11` | `DD` |

A held key can appear in multiple frames. The application must decide when to report a new press. The protocol has no known explicit release message. Simultaneous-key encoding is unspecified.

## Driver integration

- Keep frame generation independent of application scheduling and publish complete status words atomically.
- Release Data after every frame, including frames whose last status bit is zero.
- Compare received B2/B3 against the requested status. Decode B1 separately so key responses are not counted as transmit errors.
- Track status mismatches, unknown key commands and Clock-low-at-sample events as diagnostics.
- Keep alarm decisions separate from display, sound and key-event handling.

Multi-keypad addressing, bus arbitration and a checksum are not defined by this reference. Hardware voltage/current limits and protocol timing tolerances remain unspecified.

See the [connector map](hardware.md#field-terminals) for J13 and the other field terminals.
