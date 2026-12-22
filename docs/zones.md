# Zone inputs

Each zone measures a passive loop between a zone terminal and COM. The detector's end-of-line (EOL) resistors determine which electrical states the controller can distinguish. A powered detector needs its own supply in addition to its dry contacts. See the [field terminals](hardware.md#field-terminals).

## Identify the loop

The [Z6020C/Z8020C installer manual](https://www.radionetportal.com/assets/downloads/panel_manuals/micron/Scorpion_Z6020C_Z8020C.pdf#page=21) specifies 4.7 kΩ EOL resistors. Check the actual contacts, resistors and cable resistance for each loop. The panel model alone cannot establish the installed wiring.

| Typical normally closed loop | Distinguishable states |
| --- | --- |
| Contact only | Closed or open. A cable cut looks like an open contact. |
| One resistor in series | Short, expected resistance or open. The open contact and cable cut still look alike. |
| Series resistor plus a second resistor across the contact | Short, normal, alarm or open, if both resistors are at the detector and the resistance bands are distinct. |

For example, two 2.2 kΩ resistors in the last arrangement give 2.2 kΩ with the contact closed and 4.4 kΩ with it open. These are example values. Each [zone profile](../firmware/README.md#zone-settings) needs its own thresholds and alarm policy.

## Input map

Pins 1 and 3 of each four-way block are COM. The [first four zones](../pcb/zones-1-4.kicad_sch) and [last four zones](../pcb/zones-5-8.kicad_sch) use the same circuit.

| Zone | Terminal | ATtiny1606 port | ADC channel | U1 pin | Filtered node |
| ---: | --- | --- | --- | ---: | --- |
| 1 | J1.2 | PA4 | AIN4 | 2 | TP4 |
| 2 | J1.4 | PA5 | AIN5 | 3 | TP5 |
| 3 | J5.2 | PA6 | AIN6 | 4 | TP6 |
| 4 | J5.4 | PA7 | AIN7 | 5 | TP7 |
| 5 | J6.2 | PB5 | AIN8 | 6 | TP8 |
| 6 | J6.4 | PB4 | AIN9 | 7 | TP9 |
| 7 | J7.2 | PB1 | AIN10 | 10 | TP10 |
| 8 | J7.4 | PB0 | AIN11 | 11 | TP11 |

## Measurement circuit

Zone 1 illustrates the repeated circuit. The [ATtiny1606](https://www.microchip.com/en-us/product/ATtiny1606) samples the eight filtered voltages sequentially with its 10-bit ADC.

```text
+3V3 ── D2 ── R1 4.7k ── SENSE ── R2 1k ── ZONE1 ── loop ── COM
                           │
                        R3 22k
                           │
                       ZONE1_ADC ── PA4
                           │
                        R5 10k
                           │
                          GND
```

C1 (100 nF) filters SENSE and C4 (1 nF) filters the ADC node. D1 is a 5.6 V field clamp. D2 blocks reverse current in the excitation path and D3 clamps the ADC node to the rails. The diagram omits the filters and clamps.

With D1 and D3 inactive, the divider itself loads the loop. A first approximation is

```text
Rload  = (R2 + Rloop) in parallel with (R3 + R5)
Vsense = (VDD − Vf(D2)) × Rload / (R1 + Rload)
Vadc   = Vsense × R5 / (R3 + R5)
```

The forward drop of D2 varies with temperature and current. Even with VDD as the reference, an open loop reads below full scale. Qualify count windows across cable, component and temperature variations. Leave gaps for unexpected readings.

## Fault limits

An external voltage on a zone can lift the 3.3 V rail through the clamps when the board is unpowered. U5 blocks reverse current into the logic converter and R6 bleeds the rail. These measures still require validation with both controllers attached. A sustained +16 V wiring fault is a design target, with no established surge or ESD rating.

The [circuit simulations](../simulations/README.md) cover loop resistance, ADC settling and fault cases. The inputs share ground and provide no galvanic isolation.
