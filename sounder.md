# Sounder research and interface design

Status: manufacturer-document research, 2026-09-13. The installed sounder is not yet identified. Examples establish interface requirements, not compatibility with the existing device.

## Verified examples

| Device | Supply | Current information | Interface |
|---|---|---|---|
| Texecom Odyssey X wired family | 12–16 V DC, 13.7 V nominal | At 13.7 V: sounder 285–445 mA in SAB depending on model; add standby and 100 mA strobe current | Permanent positive/negative supply; separate negative-applied bell/strobe triggers; tamper return |
| Pyronix Deltabell X | 9–16 V | 90 mA quiescent, 300 mA maximum per manual | Permanent supply, negative-applied bell/strobe triggers, tamper/fault connections; internal battery |

Sources: [Texecom installation manual, sections 1.16 and 3.1](https://texecom-live.s3.eu-west-2.amazonaws.com/wp-content/uploads/2022/02/30152212/Odyssey-X-Wired-Wireless-and-Deterrent-sounder-INS627-8.pdf), [Pyronix Deltabell X installation guide](https://www.pyronix.com/wp-content/uploads/sites/2/2017/10/downloads/23.pdf).

Pyronix defines SAB as drawing alarm power from the panel and SCB as drawing it from its internal battery. Its guide states that loss of remote power can activate the sounder. Trigger monitoring may also need model-specific resistor networks; do not treat the trigger as an arbitrary digital input. [Pyronix monitoring addendum](https://www.pyronix.com/wp-content/uploads/sites/2/2018/11/RINS1683-2-Deltabell-Invincibell-Addendum-140716.pdf)

## Proposed board interface

Keep the provisional 13.8 V AC-derived rail. It fits both documented voltage ranges and provides cable-drop allowance above a 12 V minimum. Account for regulator tolerance, ripple, output protection loss and cable drop at maximum current. This does not establish universal sounder compatibility.

For an external bell box, propose terminals BELL+, COM, BELL_TRIG_N, STROBE_TRIG_N and a conditioned tamper return. Supply BELL+ continuously from a separately protected SYS_12V branch. Use protected open-drain transistor outputs for the triggers; never connect these field signals directly to ESP32 GPIO. Trigger sink current and external pull-up voltage must be checked separately from the sounder's power current.

Allocate GPIO25/26 to bell/strobe trigger drivers for this variant. Hardware pull-downs on their transistor gates keep the triggers released at reset. Permanent bell power must not depend on firmware enabling a GPIO. A released trigger does not guarantee silence if the sounder detects lost power or tamper.

Reserve conditioned tamper/fault input circuitry, but leave GPIO assignment explicit and unresolved: GPIO33 is already enclosure tamper. A common tamper chain is possible only with a deliberately chosen compatible interface and loses individual identification. No raw 12 V tamper return may reach a 3.3 V input.

For a simple DC electronic siren, use a separately specified switched-power output instead. A passive speaker requires a waveform/power amplifier; a DC switch alone is not its driver. These are alternative hardware interfaces, not software-selectable modes of an unspecified terminal.

## Supply and backup consequences

Use a provisional 1 A external-bell branch allocation for early budgeting, subject to installed-device verification and the transformer budget. This is a design allowance, not a released output rating or a universal sounder limit. Include strobe, standby, internal battery charging and any second sounder in the final load calculation.

The Texecom example's 12 V minimum makes direct panel-battery operation below 12 V outside its stated supply range. Do not assume its internal battery guarantees all functions under those conditions. Select a device with a suitable lower input limit, add regulated backup power, or establish a documented manufacturer-supported operating arrangement. A buck alone cannot sustain 13.8 V from a discharging 12 V battery.

## Identification and validation

Obtain the existing sounder's make/model, terminal labels, internal battery details and selected operating mode before freezing the driver schematic. Check permanent supply current separately from trigger current, simultaneous sound/strobe demand, cable voltage at the sounder, tamper behavior, missing supply, reset and backup operation. Use the manufacturer's service/hold-off procedure when replacing the old panel: loss of its supply may activate a self-powered bell.

See [power.md](power.md) and [outputs-and-connectors.md](outputs-and-connectors.md) for the surrounding design.
