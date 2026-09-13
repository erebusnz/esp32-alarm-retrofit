# ESP32 firmware design

Status: proposed ESPHome integration; no component or deployable YAML is implemented. Target ESP32-WROOM-32U, with UART TX GPIO17, RX GPIO16 and active-low zone IRQ GPIO27. The ESP32 owns local alarm policy and output control; the ATtiny continuously measures zones. See [hardware overview](hardware-design.md), [ATtiny firmware](firmware-attiny.md) and the normative [UART protocol](uart-protocol.md).

## ESPHome component

Create an external component `alarm_retrofit`, pinned to a reviewed repository revision together with a tested ESPHome release. Use a Python `CONFIG_SCHEMA` and `to_code` layer and C++ `Component`/`uart::UARTDevice` runtime. Configuration validates exactly eight zone definitions, threshold windows, debounce, hysteresis, configuration revision, UART settings, and IRQ GPIO. Initialization, bounded nonblocking `loop()` work and periodic callbacks handle transport; avoid lengthy work in GPIO callbacks. These follow ESPHome's current component model. [External components](https://esphome.io/components/external_components/), [developer architecture](https://developers.esphome.io/architecture/components/), [UART bus](https://esphome.io/components/uart/)

Expose per zone: alarm/violated binary sensor for policy, trouble binary sensor, electrical-state text sensor, and diagnostic ADC count sensor. Also expose controller online, acquisition healthy, configuration matched, restart cause, uptime, frame error count and last valid snapshot age. Limit ADC publications to approximately 1 Hz; publish stable transitions promptly. Fault/UNKNOWN/stale data must set explicit trouble and inhibit arming; never turn unavailable input into a normal binary value. Preserve last readings only as explicitly stale diagnostics. The protocol's seen-state bits must feed the local policy before ACK so a restored short alarm is still handled.

Use the existing ESPHome template alarm control panel for standard arm/disarm, home/away, entry/exit delay and trigger timing where its behavior matches the selected installation policy. Add explicit local interlocks for configuration health, stale zones and fault handling; do not assume the base template implements those. No Home Assistant automation is required for zone-to-alarm-to-siren behavior. [Template alarm control panel](https://esphome.io/components/alarm_control_panel/template/)

## Proposed local policy

| Condition | Revision A proposal |
|---|---|
| Valid zone violation while armed | Immediate or entry-delayed trigger, assigned per zone |
| Home mode | Bypass explicitly designated interior zones |
| SHORT, OPEN or UNKNOWN | Map according to EOL topology; unexpected bands cause trouble; selected tamper zones may trigger 24-hour alarm |
| Invalid configuration or stale acquisition | Inhibit new arming and latch trouble; when armed, proposed local alarm response after 3-second stale timeout |
| Wi-Fi/Home Assistant outage | Continue local alarm operation; report outage when communication returns |
| ESP32 reboot/power recovery | Outputs initialize inactive; restore deliberately persisted armed mode only after fresh validated acquisition; retain trouble for reboot/gap |
| Maintenance/OTA | Require local disarmed maintenance state; display monitoring gap; preserve a deliberate recovery policy |

These policies require user confirmation before implementation, especially armed communication failure, tamper behavior, siren duration and armed-state restoration. Persist only deliberate arm/disarm changes using a bounded, wear-aware mechanism; never flash-write every zone sample. Restoring armed mode across an outage still leaves an unmonitored interval while ESP32 boots. If independent alarm continuity during ESP32 failure is required, add a separately designed supervisor/output fallback; the current tiny role does not supply it.

## Link lifecycle

At startup, mark zones unavailable, hold alarm outputs in their hardware-defined inactive state, create a session, HELLO, compare protocol, send the complete zone configuration, and request snapshots. Enable arming only after configured revision matches and every enabled zone has a fresh classified state. Handle startup events explicitly before acknowledging. Poll at 1 Hz even if IRQ is quiet; on low IRQ request promptly. Require a coherent valid snapshot before updating entities; consume pending historical bits before ACK. Follow recovery, CRC, frame bounds and ACK race rules in the protocol.

Disable the Wi-Fi and native API automatic connection-loss reboot timers (`reboot_timeout: 0s`) so loss of the network alone does not repeatedly interrupt the panel. Keep watchdog recovery for actual firmware hangs. Use native API encryption and authenticated OTA, and protect provisioning credentials in ESPHome secrets. [Wi-Fi configuration](https://esphome.io/components/wifi/), [native API configuration](https://esphome.io/components/api/)

## Outputs and tests

Implement bounded local siren timing, explicit restore modes and boot-safe GPIO setup matching the output hardware document. The proposed board reserves GPIO25 for siren, GPIO26 for strobe, GPIO33 for enclosure tamper, ADC1 GPIO34 for rectified transformer VRAW and GPIO35 for the confirmed 12 V, 6.5 Ah SLA battery voltage; verify against the final schematic. Infer transformer-supply loss from VRAW with calibrated thresholds, hysteresis and an explicit reservoir-decay delay, not from the battery-backed system rail. Hardware owns battery charging and low-voltage disconnect; ESPHome reports their status and warnings. Keep external notification delivery separate from the immediate local alarm response. Expose enclosure tamper and power/battery trouble once their hardware interfaces are assigned.

Acceptance tests cover offline arm/trigger/disarm, network/API reconnect, power loss and armed-mode recovery, reset during entry delay/alarm, stale or malformed UART, tiny reset, alarm/restore before host read, incomplete configuration, held IRQ, siren maximum runtime, maintenance/OTA recovery, and threshold calibration across all zones. Compile a representative YAML on the pinned ESPHome release and exercise physical hardware before declaring compatibility. These tests have not yet been performed.
