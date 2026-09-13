# Retrofit alarm board — hardware design

Status: architecture draft, 2026-09-13. This is a design basis for schematic work, not a released or electrically validated board.

## Scope and decisions

The board replaces the existing alarm panel and takes ownership of its zone wiring. It does not sense in parallel with the old panel. Required parts are an ESP32-WROOM-32U running ESPHome and an ATtiny1606 acquiring eight analog EOL alarm zones. The processors communicate over local 3.3 V UART with a separate active-low change interrupt.

The ATtiny owns measurement, filtering, and electrical state classification. The ESP32 owns local alarm policy, user controls, outputs, and Home Assistant integration. Network availability must not be required for local alarm operation. This split does not provide redundant alarm control: an ESP32 failure can stop alarm policy even while the ATtiny continues measuring.

The existing transformer supplies 16.5 VAC and the backup battery is a Powertech SB2485 12 V, 6.5 Ah SLA. The new board replaces the complete downstream power circuit with onboard rectification, filtering and regulation. EOL resistor values, detector wiring, transformer VA rating, battery condition/runtime, siren loads, enclosure dimensions, and keypad reuse remain unconfirmed. Proposed features below are distinguished from the required eight-zone architecture.

## Design documents

| Document | Responsibility |
|---|---|
| [alarm-zones.md](alarm-zones.md) | Eight zone front ends, EOL interpretation, protection and measurement |
| [power.md](power.md) | Supply, backup options, power distribution and monitoring |
| [battery.md](battery.md) | Confirmed 12 V, 6.5 Ah SLA charging, backup and protection |
| [controller-hardware.md](controller-hardware.md) | MCU connections, programming, reset and RF |
| [outputs-and-connectors.md](outputs-and-connectors.md) | Proposed field outputs, terminal groups and expansion |
| [sounder.md](sounder.md) | Manufacturer research, bell-box interfaces and backup voltage constraints |
| [uart-protocol.md](uart-protocol.md) | Shared communications contract and acknowledgement semantics |
| [firmware-attiny.md](firmware-attiny.md) | Deterministic acquisition and zone reporting |
| [firmware-esp32.md](firmware-esp32.md) | ESPHome integration and local alarm behavior |

## System arrangement

```mermaid
flowchart LR
  PSU[Existing 16.5 VAC transformer] --> RECT[Fuse, bridge and reservoir]
  RECT --> BUCK[High-voltage buck: 13.8 V provisional]
  BUCK --> P[Protected source selection and distribution]
  RECT --> CHG[Onboard SLA charger]
  CHG --> BAT[12 V 6.5 Ah SLA with protected backup path]
  BAT --> P
  P --> AUX[Detector auxiliary power]
  P --> REG[3.3 V regulator]
  REG --> AVR[ATtiny1606]
  REG --> ESP[ESP32-WROOM-32U]
  Z[8 passive EOL zone loops] --> A[Protection and analog filters]
  A --> AVR
  AVR <-->|UART| ESP
  AVR -->|IRQ_N| ESP
  ESP <-->|Wi-Fi| HA[Home Assistant]
  ESP --> D[Optional protected output drivers]
  P --> D
```

## Interface allocations

Port names are authoritative at this stage; package pad numbers must be checked against the selected footprint before schematic release.

| Signal | ATtiny1606 | ESP32 GPIO | Direction / notes |
|---|---|---|---|
| Z1–Z4 | PA4–PA7 / AIN4–AIN7 | — | Analog inputs |
| Z5 | PB5 / AIN8 | — | Analog input |
| Z6 | PB4 / AIN9 | — | Analog input |
| Z7 | PB1 / AIN10 | — | Analog input |
| Z8 | PB0 / AIN11 | — | Analog input |
| AVR_TX | PB2 / USART TX | 16 / RX | ATtiny → ESP32 |
| AVR_RX | PB3 / USART RX | 17 / TX | ESP32 → ATtiny |
| IRQ_N | PC0 | 27 | ATtiny pulls low; external 3.3 V pull-up |
| UPDI | PA0 | — | Dedicated ATtiny programming connection |

Reserve ESP32 GPIO25/26 for proposed siren/strobe commands, GPIO33 for enclosure tamper, and GPIO34/35 for proposed power measurements. These are allocations, not a commitment to fit every optional function. Leave PA1–PA3 and PC1–PC3 unassigned until monitoring requirements are settled.

Use one shared logic supply and ground. Zone returns and high-current output returns must have controlled routing so siren and radio current do not corrupt measurements. Connect field return currents near power distribution; keep the ADC reference/return region quiet over a continuous ground plane.

## Fault behavior

- Zone data starts unknown until valid acquisition and a complete configuration are available.
- Loss of UART or an ATtiny reset produces a visible trouble state, never an automatic all-zones-normal result.
- IRQ is a retained notification; UART snapshots and periodic health checks provide recovery from missed edges.
- Outputs default off during reset through hardware biasing. Reboot while armed and post-reset restoration policy must be specified and tested in firmware.
- Open and short loop states remain distinct measurements; their alarm meaning depends on the selected wiring scheme.
- No legacy keypad or bell terminal is assumed electrically compatible merely because it came from an alarm panel.

## PCB and bring-up

Prefer a four-layer PCB with a continuous ground plane, field terminals along an accessible edge, protection immediately behind terminals, analog circuitry away from the buck switch node and output drivers, and an accessible external antenna connection. Provide labelled programming and test points for both MCUs, each rail, IRQ, UART, and all eight filtered ADC nodes.

Bring up the protected supply first using a current-limited source, then MCU programming/reset, UART and IRQ, one zone across its full resistance range, all eight zones together, and finally optional loads. Verify resistor tolerance and cable effects, ADC settling after channel changes, radio/output switching noise, communication corruption, reset recovery, and SLA backup transfer. Fault-injection limits must be selected before protection components are finalized.

## Decisions needed before schematic freeze

1. Existing EOL resistor values, single/double-EOL topology, cable lengths and detector contacts.
2. Transformer VA rating and secondary voltage extremes; SB2485 temperature/discharge specifications, condition and required backup runtime.
3. Detector auxiliary current and siren/strobe types, current, polarity, and supervision requirements.
4. Local arm/disarm controls, keypad expectations, enclosure tamper and expansion needs.
5. Enclosure/terminal geometry, antenna mounting, and required environmental/transient tests.

The requested ESP32-WROOM-32U remains the selected module. Espressif currently marks it not recommended for new designs; confirm availability before the BOM is frozen. Any replacement requires an explicit design revision rather than silently changing the part.

## Sources

- [ESP32-WROOM-32D / 32U datasheet](https://documentation.espressif.com/esp32-wroom-32d_esp32-wroom-32u_datasheet_en.html): module interfaces and lifecycle status.
- [ESP32 hardware schematic checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html): power and reset design guidance.
- [ATtiny1606 product and datasheets](https://www.microchip.com/en-us/product/ATtiny1606): MCU pin multiplexing and electrical limits.
