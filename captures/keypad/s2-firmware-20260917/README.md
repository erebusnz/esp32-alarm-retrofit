# S2 named-command firmware verification

2026-09-17: Arduino-ESP32 3.3.11, esp32:esp32:esp32. Built firmware uploaded
to COM10 with esptool 5.3.1; every programmed region passed hash verification.

| Command | Observed transmitted frames | Optical result |
|---|---|---|
| s1 N | FF C7 FF | ARMED off |
| s2 Y | FF 87 FF | ARMED on |
| s2 N | FF C7 FF | ARMED off |
| led S2 y | FF 87 FF | ARMED on |
| s2 F | FF 87 FF / FF C7 FF | ARMED uncertain/changing over 20 samples |
| s1 Y (S2 still flashing) | FF 87 BF / FF C7 BF | ARMED stays on |
| s2 N | FF C7 BF | Restored: MAINS/ARMED on, all zones off |

Each command has paired serial evidence and a separate
`xiao_observer.check_leds(panel="main_panel")` observation. S2 itself is not
tagged; its wire bit and ARMED contribution were checked. Flash timing was
confirmed by serial phase sampling, not inferred solely from an uncertain
camera classification. Zero status mismatches and low-clock samples since
reboot in all checks. Beeper remained off. No key decoding changes.
