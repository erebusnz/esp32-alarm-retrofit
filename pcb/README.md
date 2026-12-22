# Scorpion retrofit PCB

Open [alarm-retrofit.kicad_pro](alarm-retrofit.kicad_pro) in **KiCad 10** with the standard symbol and footprint libraries installed. Keep the project directory intact so KiCad can find the sheets, local libraries and [design rules](alarm-retrofit.kicad_dru).

The [four-layer layout](alarm-retrofit.kicad_pcb) is a prototype. See the [hardware reference](../docs/hardware.md) for the connector map and the [power design](../docs/power.md) for limits that still need qualification.

After editing the design, run the Electrical Rules Checker in the Schematic Editor and the Design Rules Checker in the PCB Editor. Enable schematic parity to catch differences between the schematic and layout.

## Schematic sheets

Open the [root schematic](alarm-retrofit.kicad_sch) to navigate the hierarchy.

| Sheet | Circuit |
| --- | --- |
| [Controller](alarm-retrofit.kicad_sch) | ATtiny1606, programming header, UART and zone notification line |
| [Zones 1–4](zones-1-4.kicad_sch) and [zones 5–8](zones-5-8.kicad_sch) | Protected loop inputs, ADC filters and chassis spark gaps |
| [ESP32](esp32-controller.kicad_sch) | ESP32-WROOM-32D-N16, reset and serial programming |
| [AC input](power-ac.kicad_sch) and [logic supply](power-logic.kicad_sch) | Rectifier, 13.8 V and 3.3 V converters, supply sensing |
| [SLA charger](sla-charger.kicad_sch) and [backup](power-backup.kicad_sch) | Charging, auxiliary power, battery transfer and cutoff |
| [Keypad](keypad.kicad_sch) | Micron Clock and Data drivers and receivers |
| [Wiegand](wiegand.kicad_sch) | K7612 data inputs and indicator control |
| [Sounder](sounder.kicad_sch) | Shared current protection and positive switching for the siren and strobe |

## Mechanical fit

The board is **136 × 80 mm**, with a nominal thickness of **1.6 mm**. Allow for the terminal blocks, cable bends, mounting hardware and ESP32 antenna clearance when comparing enclosures. The design assumes 30 mm of vertical clearance. C22 mounts horizontally.

Viewed from the component side with the zone terminals along the bottom, measure hole centres from the **bottom-left corner**. All dimensions are in millimetres.

| Hole | From left | From bottom | Diameter | Connection |
| --- | ---: | ---: | ---: | --- |
| H1 | 24.5 | 3.5 | 4 | Unplated |
| H2 | 75 | 69.5 | 4 | Unplated |
| H3 | 122.5 | 3.5 | 4 | Plated chassis contact |

The bottom 6.5 mm strip and a 6.5 mm square centred on H2 are reserved for clearance. H3 connects the exposed chassis contact to the zone spark gaps. Its net is `CHASSIS`, separate from circuit ground, despite the footprint's `_GND` suffix. The gap geometry carries no surge rating.

## Libraries

The [symbol table](sym-lib-table) and [footprint table](fp-lib-table) use project-relative paths.

- `AlarmRetrofit` contains project-specific symbols, footprints and mechanical models.
- `JLCImport` contains third-party parts imported with [JLCImport](https://github.com/jvanderberg/kicad_jlcimport). The project includes the referenced models. The plugin is unnecessary for opening the design.
- Standard KiCad footprints use the corresponding KiCad 3D libraries. A missing 3D model affects the preview.

Use the schematic's manufacturer and part-number fields for component identification. A footprint or 3D model can represent a compatible package from a different supplier. F1 requires both the cartridge and its holder.

The original design is [licensed under CERN-OHL-S-2.0](../LICENSE.md#hardware).
