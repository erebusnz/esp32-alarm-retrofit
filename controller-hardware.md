# Controller hardware

Status: proposed architecture. Parent: [hardware-design.md](hardware-design.md).

## ESP32-WROOM-32U

Use the specified module, including its external antenna connector. Fit an appropriate 2.4 GHz antenna and plan a mechanically supported cable route out of a metal alarm enclosure. Follow the exact module land pattern and antenna integration requirements; this is a module design, so do not duplicate the bare ESP32 crystal/flash circuitry.

Power the module from regulated 3.3 V with local ceramic decoupling and bulk capacitance. Size the supply for radio transients as well as average load; see [power.md](power.md). Implement EN pull-up and reset delay following Espressif guidance, with a reset button. Keep boot strapping pins clear of field circuitry.

Reserve GPIO1/TX0 and GPIO3/RX0 for programming/logging. Provide a labelled 3.3 V UART header with GND, TX0, RX0, EN and GPIO0, plus a boot button pulling GPIO0 low. The header's 3.3 V pin is a voltage reference by default; a programmer must not back-power the supply. USB programming can be added later with a deliberate power-path arrangement.

Use GPIO17 TX and GPIO16 RX for the ATtiny link, GPIO27 for IRQ. GPIO25/26 are proposed output commands; avoid assigning flash-connected GPIO6–11. GPIO34/35 are input-only: reserve GPIO34 for protected VRAW sensing after the 16.5 VAC bridge and reservoir, and GPIO35 for the confirmed 12 V SLA battery voltage. They need external protected dividers; measuring all three rails requires another input or multiplexer.

## ATtiny1606

Prefer the 20-pin SOIC for hand assembly and probing, subject to board space. Use a local 100 nF bypass capacitor at VCC/GND, with nearby bulk capacitance as needed. Keep PA0 as UPDI with accessible GND and target-voltage reference. Do not repurpose programming fuses to gain an extra zone input.

Run from the shared 3.3 V supply with a clock frequency verified against the datasheet's voltage/speed limits. A provisional 10 MHz clock gives acquisition and UART headroom; baud error must be checked over operating temperature and voltage. Enable brownout detection and watchdog recovery with explicit reset-cause reporting.

Use PA4–PA7, PB5, PB4, PB1 and PB0 for the eight ADC channels. UART is PB2 TX/PB3 RX. Configure the USART route explicitly and verify it against the final device definition. PC0 is IRQ_N.

## Interprocessor electrical interface

Cross TX/RX and share ground. UART and IRQ remain internal PCB signals, not field terminals. Optional small series-resistor footprints permit edge damping and debug isolation; they do not replace a power-domain design.

Fit a provisional 10 kΩ IRQ_N pull-up to 3.3 V. The ATtiny emulates open-drain behavior by driving low or releasing its output to high impedance, never actively driving high. At reset it releases the line; the ESP32 must still request a startup snapshot. The interrupt handler schedules work rather than parsing UART inside the ISR.

Both MCUs share their supply, but programming and power-down can still create partial-power conditions. Programming fixtures must respect target power, and verification must check UART/IRQ injection with either processor held in reset or disconnected. If independent rail control is later added, add isolation suitable for unpowered inputs.

The exact packet and acknowledgement contract is in [uart-protocol.md](uart-protocol.md).

## Verification before layout release

- Cross-check symbol pin numbers against the selected SOIC and module footprints.
- Check boot strap levels with all fitted accessories connected.
- Verify EN timing, brownout recovery, and radio-induced supply dips.
- Program each MCU independently without sourcing power through signal pins.
- Verify UART baud margin and IRQ asserted/released levels across the intended supply range.

## Sources

- [ESP32-WROOM-32D / 32U datasheet](https://documentation.espressif.com/esp32-wroom-32d_esp32-wroom-32u_datasheet_en.html).
- [ESP32 hardware design guidelines](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html).
- [ATtiny806/1606 datasheet, pin multiplexing table](https://ww1.microchip.com/downloads/en/DeviceDoc/ATtiny806_1606_Data_Sheet_40002029A.pdf). Check the latest combined-family datasheet at schematic release.
