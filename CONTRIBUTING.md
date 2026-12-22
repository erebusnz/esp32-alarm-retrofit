# Contributing

## Panel compatibility

Reports from other Scorpion revisions are especially useful. Include the model and PCB revision, mounting dimensions, keypad type and relevant terminal markings. State which parts you could confirm and which remain uncertain.

Keep alarm codes, tag IDs, account details, network settings and raw recordings private. Check photos for identifying details before sharing.

## Firmware

Start with the [standalone alarm design](firmware/README.md). When proposing a feature, explain how someone would use it from the keypad and Home Assistant, including what happens when the network is unavailable.

## Hardware

Open the [KiCad project](pcb/README.md) with its local libraries. Keep the schematic, layout and [connector map](docs/hardware.md) in sync. Include the source and redistribution terms for any new third-party parts. Leave generated fabrication files and simulation results out of commits.

The [circuit simulations](simulations/README.md) cover the zone inputs and power supply.

## Pull requests

Describe the problem, your change and how you checked it. Mention any remaining compatibility limits and distinguish simulated behaviour from physical validation. See the [project licences](LICENSE.md) for the terms covering hardware and software.
