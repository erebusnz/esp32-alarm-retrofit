# ESP32 alarm retrofit for Micron Scorpion

This ESP32-based retrofit board is designed to replace the alarm PCB in a **Micron Scorpion Z8020C, Z4120C or Z6020C**. It lets you keep compatible wired sensors, the keypad and the enclosure while adding home automation through **ESPHome** and **Home Assistant**.

The goal is a **standalone alarm** you can arm and disarm from the keypad or Home Assistant. Home Assistant will also show individual zone activity and panel faults. Detection, entry and exit delays, and the siren will work locally even if Wi-Fi or Home Assistant goes down.

> [!IMPORTANT]
> **Prototype in development.** The KiCad schematics and PCB layout are available. The [panel firmware](firmware/README.md) is at the design stage. There is no firmware to flash yet, and the board has not been qualified for use as a security system.

![KiCad rendering of the retrofit board with eight zone inputs along the bottom, power and sounder terminals on the left, and keypad and reader terminals on the right](docs/images/scorpion-retrofit.png)

## How it works

The retrofit takes over the field wiring from the original controller. The design uses an ATtiny1606 to measure eight wired zones with end-of-line (EOL) resistors and an ESP32-WROOM-32D-N16 for alarm logic and ESPHome connectivity.

The [firmware plan](firmware/README.md) covers Home and Away modes, keypad feedback, alarm memory and [Home Assistant controls](firmware/README.md#home-assistant). For example, a door contact could turn on a light through Home Assistant while the alarm is disarmed and start the panel’s entry countdown when it’s armed.

The board includes a Micron keypad interface, separate siren and strobe outputs, and a charger and backup circuit for a 12 V sealed lead-acid battery. For the optional Wiegand reader on J10, see [k7612-esphome-connected](https://github.com/erebusnz/k7612-esphome-connected).

## Will it fit my panel?

The **Z8020C** is the reference panel. The **Z4120C** and **Z6020C** are also retrofit targets. Fit and electrical compatibility across models and revisions still need confirmation.

- Compare the [136 × 80 mm board and mounting holes](pcb/README.md#mechanical-fit) with your enclosure.
- Identify the [zone resistors](docs/zones.md), [keypad wiring](docs/keypad.md) and [sounder type](docs/hardware.md#siren-and-strobe). Terminal positions and functions can differ from the original PCB.
- Check the [power and battery requirements](docs/power.md). J9 accepts an isolated transformer secondary only. Never connect mains to the PCB.

## Project files

| Area | Where to start |
| --- | --- |
| PCB | [KiCad 10 project](pcb/alarm-retrofit.kicad_pro) and [schematic guide](pcb/README.md) |
| Hardware | [Field terminals, GPIOs and service headers](docs/hardware.md) |
| Firmware | [Standalone alarm design](firmware/README.md) and [controller protocol](docs/uart-protocol.md) |
| Micron keypad | [Wiring, frame timing, display commands and key codes](docs/keypad.md) |
| Development | [Contributing](CONTRIBUTING.md) and [circuit simulations](simulations/README.md) |

## Licences

The original hardware design is licensed under [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt) and the software under [MIT](LICENSES/MIT.txt). See [licensing and third-party material](LICENSE.md) for details.
