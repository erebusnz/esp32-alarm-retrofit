# Hardware reference

The retrofit board takes over the alarm's field wiring when the original PCB is removed. The [KiCad project](../pcb/README.md) contains the schematic and layout. Use the connector numbers and functions below to compare a panel before planning a retrofit.

## Field terminals

View the component side with the zone terminals along the bottom. The table lists **pin numbers**, which run in opposite directions on the two side edges. Check the silkscreen before identifying a wire.

| Connector | Function | Pin 1 | Pin 2 | Pin 3 | Pin 4 |
| --- | --- | --- | --- | --- | --- |
| J1 | [Zones](zones.md) | COM | Zone 1 | COM | Zone 2 |
| J5 | Zones | COM | Zone 3 | COM | Zone 4 |
| J6 | Zones | COM | Zone 5 | COM | Zone 6 |
| J7 | Zones | COM | Zone 7 | COM | Zone 8 |
| J9 | [Transformer secondary](power.md) | AC1 | AC2 | — | — |
| J10 | [K7612 reader](#k7612-reader) | GND | OPEN | D0 | D1 |
| J11 | [Auxiliary supply](power.md) | +12V | GND | +12V | GND |
| J12 | [SLA battery](power.md#charging-and-backup) | BAT+ | BAT− | — | — |
| J13 | [Micron keypad](keypad.md) | +12V | GND | CLK | DATA |
| J14 | [Sounder](#siren-and-strobe) | +12V | COM | SIR+ | STR+ |

- **Bottom edge**, left to right, has J1, J5, J6 and J7. Pin 1 is on the left of each block.
- **Left edge**, top to bottom, has J9, J14, J11 and J12. Pin 1 is at the top.
- **Right edge**, top to bottom, has J13 and J10. Pin 1 is at the bottom.

COM and GND share the field return. The zone inputs accept passive contact loops. Powered detectors need a separate supply. The terminals marked +12V follow the [system supply](power.md) and can fall below 12 V on backup.

### K7612 reader

The [J10 receiver](../pcb/wiegand.kicad_sch) accepts active-low Wiegand D0 and D1 pulses with pull-ups to about 5 V. Q1 and Q2 invert the signals and present 3.3 V logic to the ESP32. Direct reader connections to the GPIOs would bypass this conversion.

J10 has no supply pin. The K7612 needs a protected 12 V DC supply and a common signal return. GPIO27 drives the optional OPEN indicator line through Q3. See [k7612-esphome-connected](https://github.com/erebusnz/k7612-esphome-connected) for the reader firmware and Wiegand settings.

Use the standard [ESPHome Wiegand component](https://esphome.io/components/wiegand/) with both inputs inverted. If logging is enabled, set the `wiegand` log level to `WARN` to keep credentials out of debug logs.

```yaml
wiegand:
  - id: k7612_reader
    d0: {number: GPIO33, inverted: true}
    d1: {number: GPIO19, inverted: true}
```

### Siren and strobe

The [J14 circuit](../pcb/sounder.kicad_sch) has a permanent positive feed on pin 1 and a shared return on pin 2. GPIO25 switches SIR+ and GPIO26 switches STR+. Both are active high and have hardware pull-downs for reset. The switched outputs are open when off. There is no line supervision.

Identify the load and trigger polarity before reusing a sounder. The [Scorpion Z6020C/Z8020C installer manual](https://www.radionetportal.com/assets/downloads/panel_manuals/micron/Scorpion_Z6020C_Z8020C.pdf#page=21) lists both DC sounders and passive horns. J14 supplies switched DC. Passive speakers and negative-trigger devices need a different driver.

Budget the permanent feed, siren and strobe together, including startup current. All three share U10. An overload can interrupt both switched outputs. See the [power limits](power.md#load-budget).

## Controller connections

The [ESP32 module](../pcb/esp32-controller.kicad_sch) has 16 MB flash and a PCB antenna. The ATtiny1606 shares the 3.3 V supply and scans the [eight analogue inputs](zones.md). The controllers exchange zone data over a dedicated [UART](uart-protocol.md). The ATtiny holds IRQ_N low until the ESP32 acknowledges pending changes.

With Wiegand enabled, reserve GPIO interrupts for D0 and D1. Each occupies a separate [ESP32 interrupt group](https://docs.espressif.com/projects/esp-chip-errata/en/latest/esp32/03-errata-description/esp32/gpio-edge-interrupts.html). Poll GPIO14 for IRQ_N. In an [ESPHome GPIO binary sensor](https://esphome.io/components/binary_sensor/gpio/), set `use_interrupt: false`.

| ESP32 GPIO | Net or function | Connection |
| --- | --- | --- |
| 1, 3 | TX0, RX0 | Programming and logs at J8 |
| 16, 17 | AVR_TX, AVR_RX | RX from ATtiny PB2, TX to PB3 |
| 14 | IRQ_N | ATtiny PC0, 10 kΩ pull-up to 3.3 V |
| 13, 4 | Clock and Data drive | J13, high pulls the wire low |
| 23, 32 | Clock and Data sense | J13, inverted |
| 33, 19 | D0 and D1 | J10, inverted |
| 27 | K7612_RED | J10 OPEN sink control |
| 25, 26 | SIREN_EN, STROBE_EN | J14 high-side drivers |
| 34, 35 | VRAW_ADC, BAT_ADC | Rectified supply and battery voltage |

## Service headers and test points

Use programming equipment compatible with a 3.3 V target. The voltage reference pins connect to the board's logic rail. Avoid powering the rail through the programmer.

| Header | Pin order starting at 1 |
| --- | --- |
| J2, service | +3V3, GND |
| J3, ATtiny UPDI | Target +3V3, UPDI (PA0), GND |
| J8, ESP32 UART | GND, target +3V3, ESP_TX0, ESP_RX0, EN, GPIO0 |

J8 exposes the ESP32's serial boot signals. The PCB has no USB-to-serial converter.

| Pads | Signals in numerical order |
| --- | --- |
| TP1–TP3 | AVR_RX, AVR_TX, IRQ_N |
| TP4–TP11 | Filtered ADC nodes for zones 1–8 |
| TP12–TP15 | AC1, AC2, VRAW, AC_13V8 |
| TP16–TP20 | BUCK_3V3, +3V3, GND, VRAW_ADC, SYS_12V |
