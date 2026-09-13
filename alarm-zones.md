# Alarm zone inputs

Status: overall design proposal. The board replaces the original panel and owns the zone wiring. Component examples below are calculation starting points, not a released or protection-qualified schematic.

## Scope and interface

Eight independent resistance-measuring inputs connect to the ATtiny1606, powered at 3.3 V. Each accepts a passive contact/EOL loop between `Zn` and a zone common terminal. Powered PIRs receive their supply from the separate auxiliary power output; their dry alarm contacts connect to the zone circuit. These inputs do not accept powered zone outputs, addressable devices, or two-wire powered detectors without a separate interface.

Provide clearly marked zone/common terminal pairs or conveniently grouped commons. Commons share board ground, but their return routing must avoid siren and auxiliary load currents. This is not a galvanically isolated input design.

| Zone | ATtiny signal | ADC channel |
| --- | --- | --- |
| 1 | PA4 | AIN4 |
| 2 | PA5 | AIN5 |
| 3 | PA6 | AIN6 |
| 4 | PA7 | AIN7 |
| 5 | PB5 | AIN8 |
| 6 | PB4 | AIN9 |
| 7 | PB1 | AIN10 |
| 8 | PB0 | AIN11 |

PB2/PB3 remain USART TX/RX, PC0 supplies the active-low latched change indication, and PA0 remains UPDI. Resolve physical pad numbers against the selected package before schematic capture. The device has a multiplexed 10-bit ADC: channels are scanned sequentially, not sampled simultaneously. See the [Microchip ATtiny806/1606 datasheet, pin multiplexing and ADC sections](https://ww1.microchip.com/downloads/en/DeviceDoc/ATtiny806_1606_Data_Sheet_40002029A.pdf); use the latest device documentation and errata from the [product page](https://www.microchip.com/en-us/product/ATtiny1606) for release review.

## Resistance sensing topology

Use a precision pull-up to the ATtiny's 3.3 V rail and measure against VDD as ADC reference. This makes the nominal measurement ratiometric. Do not use the MCU's internal pull-ups as measuring resistors.

```text
3V3_A ---- Rpull ---- SENSE ---- Rfield ---- Zn terminal
                      |                       |
                    Radc                primary protection
                      |                       |
                    ADCn                    COMMON
                      |
                     Cfilter
                      |
                    COMMON

Zn ---- field cable ---- EOL/contact network ---- COMMON
```

Secondary external clamps act at the ADC node, after `Radc`; their implementation must handle both polarities and avoid injecting fault current into a supply that cannot sink it. The diagram shows functional blocks rather than a complete protection circuit. Primary protection at the connector limits larger transients; series components limit residual and sustained fault current. A connector TVS alone does not make a 3.3 V ADC safe against accidental auxiliary-supply connection.

For initial bench evaluation, use `Rpull = 4.7 kΩ, 1%`, `Rfield = 1 kΩ, 1%`, `Radc = 10 kΩ`, and `Cfilter = 10 nF`. Protection leakage, clamp arrangement, pulse ratings, and fault dissipation remain to be designed before these values become a BOM. Select `Rpull` after surveying installed EOL values. Large EOL resistances approach the open-circuit rail and reduce separation; smaller values increase loop current and the importance of contact/cable resistance.

Ignoring leakage and ADC loading:

`ADC ≈ 1023 × (Rfield + Rloop) / (Rpull + Rfield + Rloop)`

`Rloop ≈ Rpull × ADC / (1023 − ADC) − Rfield`

Do not evaluate the inverse near full scale; report open/saturated instead. A terminal short has nonzero ADC voltage because `Rfield` is included in the divider. With the example values:

| Loop resistance | Nominal ADC count | Nominal sense voltage at 3.3 V |
| --- | ---: | ---: |
| 0 Ω, terminal short | 179 | 0.579 V |
| 2.2 kΩ | 414 | 1.337 V |
| 4.4 kΩ | 547 | 1.764 V |
| Open | 1023 | 3.300 V |

These are ideal centers, not acceptance thresholds. In the normal divider, the filter time constant is approximately `(Radc + (Rpull || (Rfield + Rloop))) × Cfilter`, at most about 147 µs for these values. ADC acquisition requirements and multiplexer settling still need verification; this RC estimate does not establish sampling accuracy.

## EOL profiles and state meaning

Store a separate profile per zone, with ordered ADC bands, hysteresis, debounce time, and explicit meaning for each band. Preserve electrical state separately from alarm policy. Unconfigured, invalid-band, or stale data must never silently mean normal.

| Wiring arrangement | States that can be distinguished |
| --- | --- |
| No EOL, normally closed contact | Closed and open only; a cable cut is indistinguishable from an open contact |
| Single EOL in series with normally closed contact | Near-short, expected resistance, and open; contact opening and cable cut remain indistinguishable |
| Double EOL: series resistor plus resistor across normally closed contact | Near-short, normal resistance, alarm resistance, and open, provided the resistor network remains at the detector |

For the double-EOL example, 2.2 kΩ series and 2.2 kΩ across the contact produce nominal 2.2 kΩ normal and 4.4 kΩ alarm. An opened series tamper contact can produce open. Other existing panels use different networks and polarity; do not infer a wiring scheme from resistor value alone. Termination resistors belong at the far end, not inside the replacement panel.

Select normal/alarm bands from worst-case resistor tolerance, cable/contact resistance, ADC error, leakage, temperature, and noise. Leave invalid gaps where possible. Characterize actual installed loops before enabling a profile. Do not automatically learn a normal value at every boot: a fault could be learned as normal.

## Protection and PCB requirements

- Define and test the sustained fault envelope, including zone-to-auxiliary positive, reversed voltage, and unpowered board with powered field wiring. Set its voltage from the maximum auxiliary rail, including charging conditions.
- Calculate resistor dissipation and maximum ADC/clamp voltage during each fault. Protection must not back-power the ATtiny or lift its 3.3 V rail. If passive clamps cannot meet these requirements, add a protected buffer or dedicated input protection stage.
- Choose low-leakage protection and include maximum hot leakage in threshold error calculations. Reserve footprints for tuning without assuming all footprints should be populated.
- Place connector protection at the entry point with short return paths. Keep filtered ADC nodes short and away from switching nodes, ESP32 RF, and high-current outputs.
- Disable digital input buffers and internal pull-ups on ADC pins. Decouple the ATtiny locally; use the same rail for excitation and reference. Avoid an independently filtered excitation rail whose transients would break the ratiometric assumption.
- Expose test points for each filtered input, 3.3 V, and ground. Mark zone ordering consistently across terminals, PCB silkscreen, firmware, and ESPHome.

## Acquisition and verification

Target a complete eight-zone scan every 10 ms as a starting requirement. Allow configurable software qualification, initially around 50 ms for ordinary contacts; validate against the shortest event each detector must report. Do not promise this timing for specialist pulse/shock detectors without testing. UART activity must not block scanning.

Choose ADC clock and extended acquisition time using the device ADC electrical characteristics and measured source impedance. Compare readings after alternating a shorted and open channel; extend acquisition or discard the first conversion after switching if needed. Report raw/filtered ADC and interpreted state for commissioning. IRQ remains asserted until the host acknowledges the relevant snapshot; it is a notification, not an alarm output.

Before release:

1. Sweep resistance on every channel, including all band boundaries and hysteresis directions; verify the equation against measured protection leakage and resistor tolerances.
2. Exercise simultaneous changes, short pulses, bounce, long cables, and adjacent short/open channels; measure worst-case detection latency.
3. Repeat with Wi-Fi transmitting, siren/auxiliary load steps, low battery, startup, and reset. Invalid startup measurements must not appear as normal.
4. Test shorts, opens, common-wire faults, and the defined powered/unpowered electrical fault envelope. Record temperatures and rail injection.
5. Establish applicable ESD/transient test levels for the intended installation and validate the finished PCB. No compliance claim follows from this proposal.

## Decisions still required

Installed EOL values and topology; detector types and minimum pulse width; maximum cable length/resistance; permissible sustained fault voltage; temperature/transient requirements; and whether unused zones require explicit termination or firmware disabling. See [overall hardware design](hardware-design.md), [power design](power.md), and [ATtiny firmware](firmware-attiny.md) for the surrounding interfaces.
