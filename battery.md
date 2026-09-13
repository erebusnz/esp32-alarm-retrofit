# SLA battery and backup design

Confirmed: the existing panel has a **12 V DC, 6.5 Ah sealed lead-acid battery**. The replacement board must provide charging, automatic backup transfer, battery protection and monitoring. The supplied label identifies a **Powertech SB2485**, rated **6.5 Ah at the 20-hour rate**. Its age and present usable capacity remain unknown. Parent: [power.md](power.md).

## Charge design basis

Use a current-limited standby float charger. The user-supplied Powertech SB2485 label gives:

| Parameter | Label value |
|---|---|
| Nominal voltage / capacity | 12 V, 6.5 Ah / 20HR |
| Standby charge voltage | 13.5–13.8 V |
| Cycle charge voltage | 14.4–15.0 V |
| Initial charge current | Less than 1.95 A |

Use **13.65 V nominal float at the battery terminals** as the design target, with total regulation and sensing error kept within the stated standby range at the applicable reference temperature. Retain **0.5 A** as a provisional charge-current limit (about 0.077 C), comfortably below the label's initial-current limit; transformer capacity still needs verification. The label does not state the reference temperature, compensation coefficient, discharge cutoff or full operating-temperature limits. Obtain model-specific documentation before releasing compensation settings or the charger circuit.

Standby float operation is the baseline. The cycle range is not a voltage to apply continuously in standby, and no cyclic/boost stage is currently specified. Do not route an elevated charge voltage directly to peripherals.

Source: user-supplied image `codex-clipboard-ad732142-1bb2-449e-8117-a7c32e1e7f3f.png`, showing the Powertech SB2485 label. These values are transcribed from that image; they are not taken from a substitute battery model.

The charger's setpoint is independent of the provisional 13.8 V peripheral supply. Feed it from the rectified reservoir using an appropriately rated charger or preregulator, as described in the power design. Do not assume a 13.8 V rail has sufficient headroom to deliver the desired battery voltage through a charger and blocking device. Do not add an elevated cyclic/boost stage without the battery specification and deliberate load isolation/power-path analysis.

Budget approximately 7 W at the battery for 0.5 A charging near 14 V, plus converter losses, in addition to the system load. Reduce charging demand when necessary to keep the transformer and rectifier within their ratings. The old LM317 and large heatsink do not establish the transformer's available VA or charging current.

## Backup and protection

Use hardware-controlled reverse-blocking paths for the AC-derived source and battery. Prevent either path from unintentionally charging/back-feeding the other. Supply transfer must maintain the 3.3 V rail without processor resets. Battery charge control, reverse-polarity protection and low-voltage load disconnect operate independently of ESP32 firmware.

Fit a fuse near the battery positive terminal, with rating and interruption capacity selected for wiring, load surge and prospective short-circuit current. Sense battery voltage on the battery side of the load disconnect through a protected divider to ESP32 GPIO35. Keep charging possible after load cutoff. Define reconnect hysteresis and delay to prevent oscillation when battery voltage rebounds; validate behavior with and without AC.

Select the low-battery warning and cutoff from the actual battery's discharge curves, expected current and downstream minimum voltages. No fixed cutoff is released yet. A sounder requiring at least 12 V may need a regulated backup branch even though the battery still has usable capacity below that voltage; see [sounder.md](sounder.md).

Use a temperature measurement representative of the battery, away from converter heat, for charger compensation. Provide mounting and ventilation consistent with the battery manufacturer's instructions. Battery-present detection needs deliberate circuitry or a controlled test: voltage measured on a charger-fed terminal alone cannot prove that a battery is attached or healthy.

## Capacity and recovery estimates

The 20-hour capacity rating corresponds to a nominal test current of `6.5 Ah / 20 h = 0.325 A`; its cutoff and temperature are not stated on the supplied label. Nominal stored energy is `12 V × 6.5 Ah ≈ 78 Wh`. This is a label-based estimate, not guaranteed usable energy. A first-pass runtime is `6.5 Ah / measured battery-side current`; for example 0.5 A gives 13 hours ideally. Real runtime depends on capacity rating conditions, aging, temperature, discharge rate, cutoff, cable losses and alarm operation. Measure the assembled system and use the exact battery's discharge data before making a runtime claim.

At a constant 0.5 A, replacing 6.5 Ah would take 13 hours ideally. Actual recharge takes longer because of charging losses and the taper near float, and may be extended further by system-priority current limiting. This does not imply the battery should be fully discharged during ordinary testing.

## Required validation

Confirm the model-specific temperature and discharge specifications, battery age/condition, connector size and required standby/alarm durations. Test current limiting, float accuracy over temperature, missing/reversed battery, AC loss/restoration, transfer under sounder load, low-voltage cutoff and recovery, and absence of reverse current into the primary supply. Verify runtime and recovery using controlled load tests. The battery circuit is not yet implemented or tested.
