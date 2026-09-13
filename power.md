# Power subsystem

Status: architecture revised for the confirmed **16.5 VAC transformer secondary**. The replacement board contains the rectifier, reservoir capacitors, regulators, protection and supply monitoring. No circuitry from the old panel's DC power supply is required. See [hardware-design.md](hardware-design.md).

## Input and power architecture

Connect the existing isolated transformer secondary to AC1/AC2. These terminals have no DC polarity; neither is board ground. The transformer and its primary-side installation remain outside the replacement PCB's electrical scope. Confirm the transformer's VA rating, frequency, isolation, unloaded voltage and loaded regulation before choosing component ratings. Nominal 16.5 VAC is an RMS specification, not the voltage seen by the regulators.

```mermaid
flowchart LR
  T[Existing 16.5 VAC secondary] --> F[Secondary fuse and surge protection]
  F --> B[Full-wave bridge]
  B --> C[Reservoir: VRAW]
  C --> R[High-input-voltage buck: 13.8 V provisional]
  R --> P[Reverse-blocking source path]
  P --> S[SYS_12V]
  S --> A[Protected detector AUX]
  S --> O[Protected siren / strobe branch]
  S --> L[3.3 V buck, 1 A target]
  L --> M[ESP32 + ATtiny + zone excitation]
  C --> CH[Onboard SLA charger]
  CH --> BAT[12 V 6.5 Ah SLA]
  BAT --> BP[Battery fuse, reverse protection and hardware low-voltage disconnect]
  BP --> S
```

The confirmed backup battery is a Powertech SB2485, 12 V, 6.5 Ah SLA (20-hour rating). Onboard charging, automatic switchover and battery protection are part of the base design. The board must also operate from AC with the battery disconnected for service and report battery trouble where detection permits. Battery condition and required runtime remain unknown. Target 13.65 V standby float at the battery terminals and 0.5 A charge limiting; see battery.md for the label limits and outstanding temperature specifications. The battery paths describe functions, not a completed charger schematic.

Use a provisional 13.8 V AC-derived supply for nominal 12 V alarm peripherals. Verify every retained detector and sounder accepts this voltage. SYS_12V is the source-selected rail: on battery it follows battery voltage minus path losses, so it is not a constant 12.0 V rail. If any load requires regulated 12.0 V throughout discharge, provide a buck-boost stage for that load. Never expose VRAW directly on AUX or sounder power terminals.

The [sounder research](sounder.md) supports 13.8 V for the documented bell-box examples, but one specifies a 12 V minimum. Direct battery operation must therefore be checked against the selected sounder's minimum voltage; it is not automatically compatible throughout discharge. External bell boxes need permanent protected power plus separate triggers, rather than switching their supply to sound the alarm.

## Rectification and voltage envelope

For a capacitor-input bridge:

`VRAW_peak ≈ VAC_rms × sqrt(2) − 2 × Vf`

At nominal 16.5 VAC, the ideal peak is **23.33 V**. Assuming 0.7–1.0 V per conducting diode gives approximately **21.3–21.9 V** at the reservoir crest under that simplified model. Diode drop varies with current and temperature; the reservoir voltage also has ripple and transformer sag.

Size for high-line and unloaded transformer voltage, not this nominal result. As an illustrative envelope only, +10% source voltage and +20% transformer no-load rise give `16.5 × 1.10 × 1.20 × sqrt(2) = 30.8 V` before diode drops. Actual limits must come from the transformer specification and measurements; those percentages are not verified properties of this transformer.

Start the design with **50 V reservoir capacitors**, a **100 V or higher bridge voltage rating**, and a **60 V-class primary buck**. These are provisional selection classes, not proof of surge survival. Coordinate clamp voltage, actual fault current and all downstream absolute maximum ratings; even a 60 V regulator does not protect a 50 V capacitor automatically. A 25 V electrolytic has insufficient margin for the proposed envelope.

A candidate primary converter family is TI LM76002/LM76003 (60 V input, respectively 2.5 A/3.5 A output). Selection still depends on total load, minimum ripple-trough voltage, thermal layout and protection. [TI LM76003 product data](https://www.ti.com/product/LM76003)

## Reservoir, bridge and transformer loading

For first-pass full-wave ripple sizing:

`ΔV ≈ I_RAW / (2 × f_line × C)`

At 50 Hz, 1 A average reservoir load and 4700 µF, the idealized ripple is about **2.13 V peak-to-peak**; 6800 µF gives about **1.47 V**. These are examples, not selected capacitance. Use the current drawn from VRAW by the converters and charger, not the 13.8 V output current. Include capacitor tolerance, ESR, aging, ripple-current rating, temperature and transformer/bridge losses. At 60 Hz the recharge frequency is 120 Hz; design for the lowest specified line frequency.

Check `VRAW_trough` at low line and maximum simultaneous load against the primary buck's required input headroom and UVLO. Increasing capacitance reduces ripple but increases turn-on surge and charging-current peaks. Choose the bridge repetitive current, surge rating and cooling from the pulsed charging waveform. Estimate bridge dissipation from the two conducting diodes, then verify measured temperature in the enclosure.

Transformer secondary RMS current is higher than average DC reservoir current because the capacitor recharges in pulses. Do not equate transformer VA with usable DC watts or assume its nameplate current is the available DC load current. Determine usable power from the transformer data and a waveform/thermal test or validated simulation. Coordinate secondary fuse characteristics with normal inrush and sustained overload; retain appropriate transformer primary protection.

Provide discharge resistance across the reservoir, sized for an explicit discharge-time target and continuous dissipation. Keep the bridge-to-capacitor charging loop short and away from zone returns. Add converter input ceramics close to switching devices; the bulk electrolytic alone is not adequate high-frequency decoupling.

## Rail budget and regulation

| Rail | Proposed allocation | Sizing dependency |
|---|---|---|
| VRAW | Roughly 22 V crest at nominal input; unregulated | Transformer, bridge, ripple, line and load |
| AC-derived supply | 13.8 V provisional | AUX + sounder + logic input demand; battery charging added separately at its source |
| SYS_12V | Source-selected AC-derived or battery rail | SLA discharge range and path losses |
| 3V3 | 1 A output target | Reserve 500 mA capability for ESP32, 100 mA for other logic/zone circuitry, plus margin |
| AUX and sounder | Currents TBD | Detector inventory, sounder startup and steady loads |
| Battery charger | 0.5 A provisional charge limit | Confirm battery limits and spare transformer capacity |

Use a switching regulator from SYS_12V to 3.3 V. Both MCUs and zone excitation share this rail. Keep it within the ESP32 module's 3.0–3.6 V operating range through radio bursts and source transfer. [Espressif module datasheet](https://documentation.espressif.com/esp32-wroom-32d_esp32-wroom-32u_datasheet_en.html)

For illustration, 13.8 V at 1 A plus 3.3 V at 0.6 A requires approximately `13.8 + (3.3 × 0.6 / 0.85) = 16.13 W` from the primary buck output, treating the 1 A as field loads only. At 90% primary-buck efficiency that is about 17.92 W from VRAW, or about 0.90 A at 20 V average VRAW, before any charger. Efficiencies and loads are provisional. This is not a transformer VA rating; rectifier loss and pulsed winding current still need accounting.

A linear main regulator would waste about 8 W when reducing 22 V to 13.8 V at 1 A, making a buck appropriate. No 5 V rail is required unless a confirmed accessory needs it.

## Onboard 12 V, 6.5 Ah SLA subsystem

Retain support for the confirmed 12 V, 6.5 Ah sealed lead-acid battery. Select a charger implementing current limiting, float-voltage regulation and temperature compensation for the exact model. A generic 13.8 V buck connected directly to the battery is not a complete charger. See [battery.md](battery.md) for charge targets, protection and runtime assumptions.

The charger may take VRAW directly only if its operating range and transient protection cover the complete input envelope. Otherwise provide a suitable preregulator. A dedicated switching charger is preferable at material charge currents; a linear charger from approximately 22 V to approximately 14 V dissipates about 4 W at 0.5 A. TI's BQ24450 is an example of lead-acid charge control, not a selected part or a switching converter. [TI BQ24450 datasheet](https://www.ti.com/lit/ds/symlink/bq24450.pdf)

Use controlled reverse-blocking source paths so the battery cannot feed the AC-derived buck, reservoir or charger input. Hardware low-voltage disconnect, reconnect hysteresis and battery reverse-polarity protection must work without ESP32 firmware. Place a fuse near battery positive. Charging must remain possible after discharge cutoff; do not disconnect the charger unintentionally with the load path. Prevent cutoff/reconnect oscillation from battery voltage rebound.

Prioritize system loads over charging through a defined charger current budget or hardware load management. Verify operation with no battery, a depleted battery, battery disconnection, AC restoration and a simultaneous alarm load. Charger status alone does not establish battery capacity; any battery test feature needs a separate design. Finalize standby/alarm runtime from measured battery-side demand and aging/temperature margins.

## Protection and supervision

- Fit secondary-side input protection and coordinate the bridge, reservoir inrush, fuse and surge clamp. Do not connect either AC terminal to DC COM or use a DC polarity label on the AC connector.
- Independently protect AUX and sounder branches with current limiting/fusing selected to preserve logic operation under a field short. Verify against the primary converter's overload behavior; a fuse alone may not trip fast enough.
- Monitor VRAW before source selection using a protected divider into ESP32 ADC1 GPIO34. This distinguishes loss of transformer-derived DC from a battery maintaining SYS_12V. It reports reservoir decay, not an instantaneous mains waveform; set an explicit detection delay and hysteresis.
- Reserve GPIO35 for battery voltage. Measuring both separately requires another assigned input or an analog multiplexer. Protect sense inputs during MCU power-off; high-value dividers alone are not a complete injection-current analysis.
- Any separate charger fault/AC pulse inputs need explicitly assigned GPIOs and level conditioning. Do not consume the eight ATtiny zone channels. A pulse detector across the secondary, if later needed, must account for its floating AC terminals.
- Software battery warnings supplement the hardware cutoff. Supply and battery diagnostics are unavailable when their sensing hardware is absent, never implicitly healthy.
- Hardware output bias holds siren/strobe commands inactive during reset. Configure MCU brownout behavior and ESP32 EN timing for reliable startup.
- Programming headers sense target voltage by default. Prevent programmer/USB and UART/UPDI paths from back-powering unpowered rails.

Provide test points AC1/AC2, VRAW, AC-derived regulated output, SYS_12V, 3V3 GND and battery terminals. Keep high-current rectifier and output loops out of the analog return region while preserving a continuous signal ground reference.

## Verification and unresolved ratings

Before schematic freeze, obtain transformer VA/current rating, frequency, loaded and unloaded secondary voltages; detector/sounder current and voltage limits; SB2485 temperature/discharge specifications, condition and runtime requirement; enclosure thermal limits; and the required surge/fault envelope.

Verify rectifier crest/trough voltage at line/load extremes, capacitor ripple current and inrush, bridge and regulator temperatures, converter dropout, short-circuit selectivity, 3.3 V radio transients, ADC noise and reservoir discharge. Scope backup transfer in both directions, low-battery cutoff/reconnect and charger behavior. Confirm AC-loss and battery telemetry against measurements. These calculations define an architecture and initial component classes; no circuit has been built or electrically validated yet.
