# Micron keypad interface

Hardware and protocol reference for connecting an eight-zone Micron alarm keypad to a replacement controller. The interface provides key input, eight zone indicators, S1/S2 and ARMED indicators, a MAINS indicator, and an audible beeper.

This document describes the eight-zone keypad used by this project. Its exact model number is unknown; other Micron keypads may use different status assignments.

## Electrical interface

| Terminal | Function |
|---|---|
| +12V | Nominal keypad DC supply |
| 0V | Common supply and signal return |
| Clock | Controller-generated clock |
| Data | Shared key-response and display-status line |

Terminal names do not specify connector order. Supply tolerance and current consumption are not specified here.

Clock and Data use approximately **0–14 V bus levels** and idle high. They require level conversion before connecting to a 3.3 V microcontroller. The controller uses an open-collector output on each line and separate inputs to sense the bus voltage.

### Output and input circuits

Use an NPN transistor to pull each bus line low. A pull-up to the keypad supply returns the line high when the transistor is off. A base-to-emitter resistor holds the transistor off while the MCU output is high impedance.

| MCU drive | Transistor | Bus state |
|---|---|---|
| Low | Off | Released; pulled high |
| High | On | Pulled low |
| High impedance | Off through base-to-emitter resistor | Released |

**The transistor drive is inverted relative to the wire level.** Sending a wire-level 1 means releasing the line, not driving the transistor base high.

The following component values are starting points for the interface design, not guaranteed electrical limits:

| Component | Value per signal | Connection |
|---|---|---|
| Sink transistor | 2N3904 | Collector to bus, emitter to 0V |
| Base resistor | 1 kΩ | MCU output to transistor base |
| Base-to-emitter resistor | 47 kΩ | Base to 0V |
| Bus pull-up | 4.7 kΩ | Bus to keypad DC supply; account for existing pull-ups |
| Sense divider, upper | 39 kΩ | Bus to MCU sense input |
| Sense divider, lower | 10 kΩ | MCU sense input to 0V |

The divider ratio is `10 / 49`: a 14 V bus level produces approximately 2.86 V at the sense input. Pull-up resistance, divider loading and cable capacitance affect the actual high level and rise time. Component selection must account for the MCU input thresholds, supply range, cable load and unpowered-input limits.

Keypad 0V, MCU ground and transistor emitters share a reference. This circuit provides no galvanic isolation. Field wiring also requires suitable transient protection and power conditioning.

This is a **replacement-controller interface**: disconnect the original panel's Clock and Data drivers. Sharing the bus with another active controller is outside the scope of this design.

### Example ESP32 pin assignment

| Function | GPIO |
|---|---|
| Clock transistor drive | 25 |
| Data transistor drive | 26 |
| Clock divider input | 32 |
| Data divider input | 33 |

Keep both output transistors off during startup, reset and shutdown. Sense the bus through the dividers independently of the output state, particularly while receiving key responses.

## Protocol

### Representation and frame layout

A frame contains **24 bits**, grouped as **B1 B2 B3**, with each byte transferred **most significant bit first**. All hexadecimal values in this document represent physical wire levels: **high = 1, low = 0**.

| Field | Slots | Data ownership | Contents |
|---|---|---|---|
| B1 | 1–8 | Keypad | Key response; normally `FF` when idle |
| B2 | 9–16 | Controller | Display and beeper status, upper byte |
| B3 | 17–24 | Controller | Display and beeper status, lower byte |

The controller generates all 24 clocks. It releases Data throughout B1 and samples the keypad response, then drives B2/B3 while continuing to sample the wire. The `FF` prefix in display examples means **release the first eight slots**; the received byte can differ when a key is pressed.

An active-high, normalized representation can be derived from the wire bytes:

```text
command           = (B1 XOR 0xFF) >> 1
normalized_status = ((B2 XOR 0xFF) << 8) | (B3 XOR 0xFF)
```

The example firmware stores display status in physical-wire polarity. Electrical inversion belongs in the output driver.

### Timing

The example controller uses these timing parameters:

| Parameter | Value |
|---|---|
| Frame period, start to start | 32 ms |
| Bit period | 500 µs, equivalent to 2 kHz |
| Clock low duration | 250 µs |
| Clock high duration within a bit | 250 µs |
| Receive sample | 150 µs after Clock release |
| Active burst | 12 ms |
| Inter-burst idle | Approximately 20 ms |

For each bit:

1. Pull Clock low and set Data for the slot. Keep Data released throughout B1.
2. Release Clock after 250 µs.
3. Sample Data and Clock at 400 µs from the bit start.
4. Begin the next bit at 500 µs, without pauses at byte boundaries.

Relative to frame start, release Clock for the final bit at **11.75 ms**, take the final sample at **11.90 ms**, and release Data at **11.95 ms**. Leave both lines released until the next frame starts at **32 ms**. Do not add a clock pulse to release Data.

Keypad-driven Data can change approximately 40–60 µs after Clock rises. Sampling at 150 µs after controller Clock release allows settling time; sampling at 50 µs can produce incorrect key codes. These timings define the implementation, not the keypad's complete timing tolerances.

**Refresh continuously, including when the display is unchanged.** Interrupted refresh can cause flickering or clearing. Use a local timer-driven engine, apply status changes at frame boundaries, and keep serial communication and blocking application work outside the timing path.

## Display and beeper status

Start with **`FF C7 FF`**: zone indicators, S1/S2 and ARMED off; MAINS on; beeper inactive. Preserve unspecified bits when modifying the status.

The defined output bits are **active low**: clear a bit to activate the output and set it to deactivate it.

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

ARMED accompanies S1 or S2 activation. No independent ARMED control is defined, and the complete relationship between simultaneous S1/S2 states and ARMED is unspecified.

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

The meanings of B2 `04`, `08`, `10` and `80` remain unspecified. Retain their baseline values rather than deriving functions from other Micron models. Indicator state describes a display request; the application decides how zone faults, alarm memory, arming and power status map to that display.

## Key input

Extract the seven-bit command from the received first byte:

```text
command = (B1 XOR 0xFF) >> 1
```

B1 bit 0 is ignored; either value maps to the same command. Its protocol role is unspecified. An idle byte of `FF` produces command `00`.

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

### Press events and repeat suppression

The example firmware converts repeated responses into press events using this application policy:

- Accept a recognized key immediately when no key is held.
- Suppress further reports of the same key, updating its last-seen time.
- Accept a different recognized key immediately.
- Clear the held state after **192 ms without a recognized key**.
- Ignore unknown commands; do not treat them as immediate release events.

The timeout is a firmware choice, not an explicit release message from the keypad. Rapid-repeat behavior depends on this policy. Simultaneous-key encoding is unspecified.

## Example firmware

The [example firmware](firmware/keypad_bench/keypad_bench.ino) for a classic ESP32 with Arduino-ESP32 3.x separates the driver into three components:

| Component | Responsibility |
|---|---|
| Frame engine | Frame sequencing, 50 µs timing steps, Data ownership and frame-boundary status updates |
| Key reader | Command decoding and repeated-key filtering |
| Application | GPIO, hardware timer, display requests and serial control |

The example boots with the bus released. Its serial commands provide `start` to enable refresh, `stop` to release both lines, and `keys` to enable button feedback. These commands are application features, not part of the wire protocol.

When integrating the driver:

- Keep frame generation independent of application scheduling and publish complete status words atomically.
- Release Data after every frame, including frames whose last status bit is zero.
- Compare received B2/B3 against the requested status. Decode B1 separately so key responses are not counted as transmit errors.
- Track status mismatches, unknown key commands and Clock-low-at-sample events as diagnostics.
- Keep alarm decisions separate from display, sound and key-event handling.

Multi-keypad addressing, bus arbitration and a checksum are not defined by this reference. Hardware voltage/current limits and protocol timing tolerances remain unspecified.

## Related documentation

- [Hardware design](hardware-design.md)
