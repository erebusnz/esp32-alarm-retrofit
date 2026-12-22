# Standalone alarm firmware

The retrofit is intended to work as a **standalone alarm**. The keypad, zone monitoring, entry and exit delays, siren and strobe must work without Wi-Fi or Home Assistant. Home Assistant adds live monitoring and the ability to arm and disarm the same panel.

**Development status.** This is the proposed first version of the panel firmware. Neither controller has a flashable release yet. Keypad shortcuts, timing values and recovery policies are still open for review.

## Using the alarm

The ESP32 maintains a single alarm state. Both the keypad and Home Assistant request changes and display the state confirmed by the panel. The same rules govern who can arm or disarm from either interface. Readiness checks apply only to arming, so a failed sensor cannot prevent an authorised disarm.

| Action | Proposed behaviour |
| --- | --- |
| **Arm Away** | Protect all enabled intrusion zones after the exit delay. Allow movement along the configured exit route during the countdown. |
| **Arm Home** | Protect the perimeter while allowing movement in the designated interior zones. Continue to monitor the wiring and report activity on those zones. |
| **Disarm** | Accept an authorised disarm during exit, while armed, during entry or after a trigger. Cancel the countdown and turn off the siren and strobe. Retain the cause of the last alarm for review. |

An arming attempt checks the zones required by the selected mode. If a protected door is open, the keypad identifies the zone and Home Assistant reports its name. The panel stays disarmed. If a door is left open at the end of the exit delay, the panel cancels arming and signals the fault on both interfaces.

### Example entry sequence

Suppose the front door is an entry zone, the hall motion detector is on the route to the keypad and a window is an instant zone.

1. Opening the front door while armed starts the entry countdown. The keypad beeps and Home Assistant shows **Pending**.
2. Movement in the hall during that countdown leaves the original deadline in place. Movement there first, with no entry countdown, triggers an immediate alarm in Away mode.
3. An authorised disarm from the keypad or Home Assistant stops the countdown. Opening the window during the countdown or letting the timer expire triggers the alarm.
4. The panel records the first zone that caused the alarm and any further violations. The siren has a local maximum run time. Reaching that limit silences the siren without disarming the panel or erasing alarm memory.

## Zone settings

Configure up to eight named [wired zones](../docs/zones.md). Mark unused inputs disabled. Give each enabled zone an electrical profile, an alarm role and a Home/Away assignment.

| Role | Purpose |
| --- | --- |
| Entry/exit | A door on the normal arrival and departure route |
| Follower | A sensor between that door and the keypad, subject to the active entry or exit delay |
| Instant | A contact or detector that triggers immediately when protected |
| Tamper | A dedicated contact monitored even while disarmed, with a separately configured response |

The electrical profile maps ADC readings to normal, alarm, short and open bands. A reading outside the configured bands is unknown. With a single EOL resistor, opening a contact and cutting a cable may produce the same reading. The profile must reflect what the circuit can actually distinguish.

A wiring fault, invalid configuration or stale reading blocks new arming. An excluded interior zone in Home mode still reports faults. While disarmed, ordinary zone activity is available for home automation without sounding the alarm.

## Local controls

The [Micron keypad](../docs/keypad.md) is the primary interface. It needs a way to select Home or Away, submit or clear a PIN, cancel arming and review the last alarm. A held key should count as one press. Incomplete input should time out without changing the alarm state.

A proposed display mapping uses the numbered lamps for active zones and flashes the relevant lamp for an arming refusal or alarm memory. S1 and S2 distinguish Away and Home. The keypad lights ARMED when either is active. MAINS follows the transformer supply. Distinct beep patterns indicate key acceptance, a rejected request and entry or exit countdowns.

Store authorisations locally so a network outage cannot prevent disarming. The optional [K7612 reader](https://github.com/erebusnz/k7612-esphome-connected) sends credentials over [J10](../docs/hardware.md#k7612-reader). The panel decides which actions each credential permits. PINs, raw tag IDs and key sequences stay out of logs and Home Assistant events.

## Home Assistant

Expose one [ESPHome alarm control panel](https://esphome.io/components/alarm_control_panel/) over the [encrypted native API](https://esphome.io/components/api/). Home Assistant can request **Arm Home**, **Arm Away** and **Disarm**. The ESP32 checks each request and publishes the resulting state. Keep siren and strobe GPIOs internal to the alarm.

| What appears in Home Assistant | What it tells you |
| --- | --- |
| Alarm panel | Disarmed, arming, armed home, armed away, pending or triggered |
| Ready for Home / Away | Whether each mode can arm, with the reason for a refusal |
| Each named zone | Contact or motion activity, wiring trouble and electrical state |
| Alarm memory | Which zone triggered the alarm and which others were disturbed |
| Power | AC present, battery terminal voltage and low-voltage warning |
| Panel diagnostics | Zone controller online, scan freshness, configuration status and reset cause |

Home Assistant can use these states for notifications, lighting or other automations. It can be offline for an entire arm, trigger and disarm cycle. On reconnection the panel publishes its current state and retained alarm memory. Commands issued while disconnected must not run later.

For standalone operation the panel configuration should set `reboot_timeout: 0s` on both [Wi-Fi](https://esphome.io/components/wifi/) and the [native API](https://esphome.io/components/api/). Loss of connectivity alone must never restart a running alarm.

## Controller responsibilities

The **ATtiny1606** scans the eight inputs, filters the readings and classifies them using the configured profiles. Initial targets are a complete scan every 10 ms, a three-sample median and 50 ms debounce. Separate entry and exit thresholds for each band reduce chatter. On startup each input remains unknown until a stable reading is available.

The **ESP32** owns the alarm state, credentials, timers, outputs and ESPHome entities. It receives [UART snapshots](../docs/uart-protocol.md) when the ATtiny reports a change and checks the link every second. Retained state bits let it see a brief alarm even if the contact has already closed.

## Faults and recovery

| Condition | Proposed response |
| --- | --- |
| Wi-Fi or Home Assistant unavailable | Continue all local functions without rebooting for loss of connectivity |
| AC lost | Report AC loss and continue on [battery backup](../docs/power.md#charging-and-backup) while sufficient power remains |
| ATtiny reset or no valid snapshot for three seconds | Mark data stale, raise trouble and block new arming. Preserve any existing armed state and continue to accept an authorised local disarm. |
| ESP32 restart | Start the outputs inactive, report the monitoring gap and obtain a fresh scan before restoring a saved armed mode |
| Firmware update | Require a disarmed maintenance state and make the monitoring interruption visible |

The ATtiny cannot sound the siren independently during an ESP32 failure. The response to lost zone data while armed, recovery after a reset during an alarm, tamper signalling and the maximum siren and strobe durations need decisions before the panel can be used in service.
