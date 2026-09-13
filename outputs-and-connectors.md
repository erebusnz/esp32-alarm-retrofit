# Outputs, field connectors and expansion

Status: proposed options, not confirmed load requirements. Parent: [hardware-design.md](hardware-design.md).

## Required zone terminals

Provide eight clearly labelled Z1–Z8 inputs with adjacent COM returns, ideally eight two-position terminal groups. These accept passive contact/EOL loops after the old panel is removed. Power for PIRs and other powered detectors uses separate protected AUX+/COM terminals; the zone input is not a detector supply.

COM is the board's field return, not protective earth. Terminal ratings, wire gauge and pitch depend on the enclosure and field current. Mark polarity and function on the PCB silkscreen where visible with wires installed.

## Proposed alarm outputs

Reserve two ESP32 commands: GPIO25 SIREN_EN and GPIO26 STROBE_EN. For an external bell box, the proposed interface is permanent protected power plus two protected open-drain trigger drivers; see [sounder research](sounder.md). For simple DC siren/strobe loads, a protected low-side MOSFET power output per load is an alternative. Both need gate series resistance, hardware gate pull-downs and appropriate transient protection. Select MOSFETs with specified performance at 3.3 V gate drive. These alternatives are not interchangeable without checking the sounder wiring. Driver voltage/current/thermal ratings remain open until loads are known.

This arrangement is only suitable for loads intended for switched negative drive. Self-powered external sounders, supervised bell loops and trigger-only inputs may require different interfaces. Determine whether each legacy device expects switched power, a low-current trigger, or a maintained hold-off signal before selecting the output topology.

Provide a flyback path for inductive loads with placement and energy ratings appropriate to the load; do not assume a generic diode handles every electronic sounder or long cable transient. High-current returns route to distribution without passing through the analog zone return region. Output short protection must preserve the logic supply when practical.

The initial architecture does not include output supervision or a hardware alarm latch. If alarm operation must continue through an ESP32 crash, add an independent controller/watchdog/latching design and define its reset and silence semantics before layout.

## Local inputs and controls

Reserve GPIO33 for a dedicated enclosure tamper contact with external bias, filtering and connector protection. A local short contact can be digitally sensed; a remote supervised tamper loop needs its own analog front end or consumes one of the eight zones. Eight detector zones plus a supervised tamper circuit is a scope extension.

Local arm/disarm controls remain open. Provide no undocumented legacy keypad bus connection. Reusing a keypad requires its voltage levels, pinout, protocol and power demand to be identified. Optional I²C expansion may use GPIO21/22 with a defined connector and pull-ups; do not assume it is suitable for long external cabling.

## Proposed connector schedule

| Connector | Contents | Status |
|---|---|---|
| Transformer AC input | AC1, AC2; neither is COM | Required; nominal 16.5 VAC, rectified onboard |
| Zone groups 1–8 | Zx, COM | Required |
| Detector auxiliary | Protected AUX+, COM | Proposed; current to be confirmed |
| Siren / strobe | Protected supply and switched return or selected interface | Proposed |
| Enclosure tamper | TAMPER, COM | Proposed |
| ESP programming | GND, target voltage reference, TX0, RX0, EN, GPIO0 | Required service access |
| ATtiny programming | GND, target voltage reference, UPDI | Required service access |
| Battery | Polarized BAT+/BAT− for 12 V, 6.5 Ah SLA; fuse near battery positive | Required |

## Acceptance checks

Confirm connector accessibility and labels in the enclosure. Test output inactivity during power-up, reset, flashing and brownout. Test selected loads at minimum/maximum supply, steady state and startup; inspect driver temperature and zone noise. Verify branch fault recovery and logic operation during output shorts using the protection limits established in the schematic design.
