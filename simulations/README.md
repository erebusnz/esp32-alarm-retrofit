# Circuit simulations

These ngspice models explore the [zone inputs](../docs/zones.md) and [power supply](../docs/power.md). Run the commands from the repository root.

## Run the models

Install the [ngspice shared library](https://ngspice.sourceforge.io/shared.html) and the Python dependencies in an active virtual environment. On Windows the scripts look for KiCad 10's bundled DLL. Elsewhere they use the system library search path. Set `NGSPICE_DLL` to the full library path to override detection.

```sh
python -m pip install -r simulations/requirements.txt
python simulations/zone-input/run.py
python simulations/power-input/run.py
python simulations/zone-input/surge.py
```

Each command runs independently and writes generated files under its own `results/` directory. Use normal Python execution so the assertions remain enabled.

| Model | What it explores | Important assumptions |
| --- | --- | --- |
| [Zone inputs](zone-input/run.py) | EOL resistance, ADC settling, supply changes and simultaneous wiring faults | [Approximate diode and MCU clamp models](zone-input/models/engineering.lib), component tolerances and representative cable resistance |
| [Power input](power-input/run.py) | Rectifier ripple, inrush and voltage sensing | 50 Hz source with 0.7 Ω resistance, generic bridge, 40 mΩ reservoir ESR and a constant-current load |
| [Zone surge](zone-input/surge.py) | Pulse stress on the field resistor and clamps | Compares open gaps with an assumed 400 V firing threshold and ideal chassis return |

The models use explicit component values from the design. When changing the circuit, update the [shared zone model](zone-input/zone_model.py) or the power model as well as the schematic. The models cannot establish surge survival, thermal limits, transformer capacity, battery safety or approved alarm operation.
