# ATtiny1606 firmware design

Status: proposed design; no firmware is implemented. The ATtiny owns deterministic zone acquisition, electrical-state classification, and event retention. ESP32 owns arming, entry/exit delays, siren policy, and network integration. This division keeps zone scanning independent of Wi-Fi activity but does not make the tiny a backup alarm controller.

## Hardware contract

Run at 3.3 V; CPU clock 10 MHz (do not exceed the device limit at 3.3 V); verify oscillator tolerance and USART baud error across supply and temperature. The device provides a 10-bit ADC, 16 KB flash and 1 KB SRAM. Reserve PA0 for UPDI. Zone order is PA4/AIN4, PA5/AIN5, PA6/AIN6, PA7/AIN7, PB5/AIN8, PB4/AIN9, PB1/AIN10, PB0/AIN11. Default USART pins PB2 TX and PB3 RX; PC0 released/high or driven low for IRQ. Configure analog inputs without pull-ups and disable their digital input buffers. Confirm package pin numbers and default peripheral routing against the datasheet before PCB release. [Microchip ATtiny1606 product and datasheet](https://www.microchip.com/en-us/product/attiny1606)

Use VDD as the ADC reference where the zone pull-up is derived from the same 3.3 V rail; this makes the measurement ratiometric. Thresholds are ADC counts established from the final protection/filter network and resistor tolerances, not guessed nominal voltages. See [zone hardware](alarm-zones.md).

## Acquisition

Target one complete eight-channel sweep every 10 ms. At each channel change allow the acquisition time required by source impedance and the RC filter; reserve a discarded first conversion if bench tests show multiplexer memory effects. ADC clock and sample duration must be calculated from the final analog circuit. This timing is a design target, not a measured specification.

Keep a three-sample median per zone. Classify the filtered value using the commissioned per-zone windows from [UART protocol](uart-protocol.md). On an existing valid band, retain it while the value remains inside that band's bounds expanded by hysteresis, clamped to 0–1023. Otherwise find the matching base window or UNKNOWN. Change the stable state only after the candidate persists for debounce_ms (proposed default 50 ms). Initialize to UNKNOWN and require the same debounce for the first valid result. DISABLED is an explicit configured state, never a synonym for normal. Budget the analog filter, 10 ms sampling, median and debounce together; bench acceptance target is under 100 ms at default settings for a settled input step.

Do not infer a physical distinction the resistor network cannot measure. SHORT/OPEN describe electrical bands; whether an open loop means alarm or wiring trouble depends on the selected EOL scheme. ESP32 maps these states to installation policy.

## Scheduling, startup and faults

Use timer-driven sampling with short interrupts and a cooperative main loop. UART ISR only moves bytes; parse packets, filter readings and transmit outside interrupts. No heap allocation, floating-point conversion, printf logging, or blocking serial waits. Protect shared snapshot/event data with short atomic sections. Apply a complete configuration only at a sweep boundary.

At boot capture reset cause, initialize UART, assert startup IRQ, invalidate readings, and start the watchdog. Heartbeat begins with unconfigured status and session zero. Accept configuration from ESP32 into RAM; do not store each state or scan in EEPROM. Until a complete configured scan and debounce finish, zones remain UNKNOWN. Brownout detection and watchdog settings are hardware-review items; feed the watchdog only when both acquisition and main-loop progress are confirmed. Watchdog target 1 second, subject to supported hardware period. On a missed acquisition deadline, latch acquisition fault and invalidate states; do not continue presenting old counts as healthy measurements.

IRQ represents pending changes, not processor health. Follow the generation-matched ACK rules exactly; keep seen-state bitsets so alarm/restore bursts are retained. A reset loses history and creates restart trouble. Updates use the UPDI header; UART bootloading is outside revision A scope. Record compiler, device pack, fuses, image checksum and protocol version for each firmware release.

## Memory budget and verification

Initial SRAM budget: active plus staged profiles about 352 bytes; three ADC samples and filter/candidate state about 128 bytes; frame buffers about 146 bytes; event/session/counter state about 80 bytes; remaining roughly 318 bytes for stack and compiler overhead. These are estimates requiring a linker-map check and stack-watermark measurement; reduce buffers or profile storage if the margin is insufficient. Flash target under 12 KB, leaving room within 16 KB.

Acceptance tests: all window boundaries and gaps, tolerance extremes, slowly moving/noisy signals, simultaneous eight-zone changes, ADC channel crosstalk, minimum detectable pulses, scan deadlines under serial saturation, interrupted configuration, watchdog/brownout restart, and all transport fault cases in the protocol. Test EOL networks at the terminals through the complete protection circuit. No hardware or firmware tests have been run yet.
