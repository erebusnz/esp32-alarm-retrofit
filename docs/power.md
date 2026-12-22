# Power and battery backup

The prototype is designed around an **isolated 16.5 V AC, 16 VA secondary** at J9 and a **12 V sealed lead-acid (SLA) battery** at J12. These are design inputs for the replacement PCB. Check the equipment in the enclosure independently of the original panel's model number.

> [!WARNING]
> Never connect mains to J9. Both AC and battery power must be isolated before work on the board. The reservoir capacitor can retain charge after disconnection. Battery charging, fuse coordination, transfer under load and thermal limits still require qualification.

## Supply paths

```mermaid
flowchart LR
  AC["J9 · isolated AC"] --> RECT["F1, BR1 and C22"]
  RECT -->|VRAW| BUCK["U3 · 13.8 V"]
  BUCK --> BR2 --> SYS["SYS_12V"]
  RECT -->|VRAW| CHG["U6 · SLA charger"]
  CHG --> BAT["BAT_BUS"]
  BAT <--> PACK["J12 · fused 12 V SLA"]
  BAT --> BACK["U9 · backup and cutoff"]
  BACK --> SYS
  SYS --> FIELD["J11 · auxiliary / J13 · keypad / J14 · sounder"]
  SYS --> LOGIC["U4 and U5 · 3.3 V logic"]
```

The [AC supply](../pcb/power-ac.kicad_sch) rectifies the transformer output and charges C22 (4,700 µF, 35 V). U3 feeds the field supply through BR2. The terminals marked +12V carry roughly 13 V on AC and follow the battery minus path losses on backup. Check the full voltage range of every peripheral, including during transfer.

The [logic supply](../pcb/power-logic.kicad_sch) uses U4 to step the field supply down to 3.3 V. U5 provides current limiting and reverse-current blocking. Both processors and the zone excitation network use this rail.

## Load budget

All loads share the transformer. The 16 VA design input corresponds to about 0.97 A RMS at 16.5 V AC. The bridge draws current in pulses, so this figure cannot be used as a DC output rating. Include charging, cable losses and accessory startup currents in the load budget.

| Branch | Design constraint |
| --- | --- |
| J11 auxiliary | Both pairs share F2, a 200 mA hold resettable fuse |
| J13 keypad | The keypad and both bus pull-ups share F3, a separate 200 mA hold fuse |
| [J14 sounder](hardware.md#siren-and-strobe) | The permanent feed and both switched outputs share U10, set to about 1 A |
| 3.3 V rail | 1 A design allocation, with U5 set to limit near 1.34 A |
| Battery path | U9 limits the whole panel to about 2.05 A on backup |

The [TPS25947](https://www.ti.com/lit/ds/symlink/tps25947.pdf) limits are nominal protection thresholds. Allow for tolerances and temperature derating. No continuous combined load rating has been established.

## Charging and backup

J12 pin 1 is BAT+ and pin 2 is BAT−. The design calls for an external DC-rated fuse at the positive battery terminal. Verify polarity, charging limits and protection before attaching a battery.

The [charger](../pcb/sla-charger.kicad_sch) targets a [12 V, 6.5 Ah SLA](https://www.jaycar.com.au/12v-6-5ah-sla-battery/p/SB2485). R60 sets a nominal charge current of 255 mA. The [CN3767](https://www.consonance-elec.com/en/static/upload/file/20231218/1702883275188325.pdf#page=4) regulates boost and float voltage.

| Mode | Target battery range | Charger nominal | Charger tolerance range |
| --- | --- | ---: | --- |
| Boost | 14.4–15.0 V | 14.8 V | 14.58–15.02 V |
| Float | 13.5–13.8 V | 13.55 V | 13.35–13.75 V |

**The charger tolerance extends outside the target battery ranges.** Battery compatibility and temperature protection remain unresolved. D31 and D32 indicate charge and float modes. Neither confirms battery presence or health.

The [backup circuit](../pcb/power-backup.kicad_sch) selects the supply in hardware. U9 monitors the rectified input and D39 senses loss of the 13.8 V converter output. The design targets a battery cutoff near 11.73 V and restart near 12.91 V at BAT_BUS. A discharged battery may require AC charging before backup can engage again. Sensing circuits continue to draw current after cutoff.

## Monitoring and verification

| ESP32 input | Measurement | Nominal conversion |
| --- | --- | --- |
| GPIO34 | VRAW at the reservoir, before battery transfer | ADC voltage × 21.47 |
| GPIO35 | J12 terminal voltage | ADC voltage × 10.05 |

Calibrate both channels. VRAW decays after AC loss, while the backed-up rail can stay live. The charger can raise J12 voltage even when the battery is absent. TP20 exposes the field rail directly.

Verify high-line and no-load input voltage against the [24 V stand-off of D25](https://assets.nexperia.com/documents/data-sheet/PTVS24VZ1UPA.pdf) and the charger's 30 V operating limit. The suppressor cannot regulate sustained overvoltage. Check transformer RMS current, capacitor ripple, fuse inrush, battery transfer and rail stability with the intended loads. The [simulations](../simulations/README.md) model only part of this behaviour.
