"""Exploratory ngspice checks, NOT vendor switching-regulator or surge models.

Transformer source resistance and load currents are assumed scenarios. These
results cannot qualify the unknown transformer, fuse or converter control loops.
"""

import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "zone-input"))
from ngspice_shared import Spice  # noqa: E402
from zone_model import deck as zone_deck  # noqa: E402

OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
sp = Spice()
(OUT / "engine.txt").write_text(sp.version)


def rectifier(vac, load, cap, phase=0):
    return f"""AC bridge and reservoir - assumed transformer resistance 0.7 ohm
.model BRIDGE_ENG D(Is=10n N=1.6 Rs=0.035 Cjo=50p Bv=1000)
Vsec winding ac2 SIN(0 {vac * math.sqrt(2)} 50 0 0 {phase})
Rwinding winding ac1 0.7
Rreference ac2 0 1G
D1 ac1 raw BRIDGE_ENG
D2 ac2 raw BRIDGE_ENG
D3 0 ac1 BRIDGE_ENG
D4 0 ac2 BRIDGE_ENG
Resr raw cap_sense 0.04
Vcap cap_sense bulk 0
Cbulk bulk 0 {cap} IC=0
Rbleed raw 0 20k
* Representative reservoir current; NOT a converter model.
Bload raw 0 I={load}*max(v(raw),0)/(max(v(raw),0)+0.01)
.save v(raw) v(bulk) i(vsec) i(vcap)
.options reltol=1e-5 abstol=1n
.end
"""


def rms(t, v):
    return float(np.sqrt(np.trapezoid(v * v, t) / (t[-1] - t[0])))


rows = []
for vac, load, cap in itertools.product(
    [14.85, 16.5, 21.78], [0.2, 0.8, 1.2, 1.6], [0.00376, 0.0047]
):
    sp.load(rectifier(vac, load, cap))
    sp.command("tran 10u 0.6 0 10u uic")
    t = sp.vector("time")
    v = sp.vector("raw")
    i = sp.vector("i(vsec)")
    ic = sp.vector("i(vcap)")
    mask = t > 0.5
    tt = t[mask]
    rows.append(
        {
            "vac_rms": vac,
            "raw_load_A": load,
            "cap_F": cap,
            "vraw_min_V": float(min(v[mask])),
            "vraw_max_V": float(max(v[mask])),
            "vraw_ripple_V": float(np.ptp(v[mask])),
            "secondary_rms_A": rms(tt, i[mask]),
            "cap_bank_rms_A": rms(tt, ic[mask]),
            "secondary_peak_A": float(max(abs(i[mask]))),
        }
    )
(OUT / "rectifier-example.cir").write_text(rectifier(16.5, 0.8, 0.0047))
(OUT / "rectifier.json").write_text(json.dumps(rows, indent=2))
startup = []
for vac in [14.85, 16.5, 21.78]:
    sp.load(rectifier(vac, 0.8, 0.0047, 90))
    sp.command("tran 2u 0.2 0 2u uic")
    t = sp.vector("time")
    i = sp.vector("i(vsec)")
    startup.append(
        {
            "vac_rms": vac,
            "initial_phase_deg": 90,
            "peak_A": float(max(abs(i))),
            "first_200ms_I2t_A2s": float(np.trapezoid(i * i, t)),
        }
    )
(OUT / "startup.json").write_text(json.dumps(startup, indent=2))

# GPIO34 clamp with the existing engineering diode model and R6's 10k bleed.
# Zero MCU load bounds rail rise; actual MCU partial-power behavior is not modeled.
model = (HERE.parent / "zone-input/models/engineering.lib").read_text(encoding="utf-8-sig")
sense = []
for temp, vraw, rail in itertools.product([-20, 25, 85], [0, 22, 30, 50], [0, 3.3]):
    deck = f"""VRAW sensing and permitted weak back-power
{model}
.temp {temp}
Vraw raw 0 {vraw}
R46 raw mid 100k
R47 mid upper 100k
R49 upper adc 4.7k
R48 adc 0 10k
Dhi adc vdd SCHOTTKY_ENG
Dlo 0 adc SCHOTTKY_ENG
Dpadhi adc vdd PAD_ENG
Dpadlo 0 adc PAD_ENG
R6 vdd 0 10k
{f"Vrail vdd 0 {rail}" if rail else "* Upstream regulator isolated; no ideal rail sink."}
.options reltol=1e-6 abstol=1p
.end
"""
    sp.load(deck)
    sp.command("op")

    def val(name):
        return float(sp.vector(name)[-1])

    adc = val("adc")
    vdd = val("vdd")
    assert -0.3 <= adc <= vdd + 0.3
    assert vdd <= 3.6
    sense.append(
        {
            "temperature_C": temp,
            "vraw_V": vraw,
            "powered": bool(rail),
            "adc_V": adc,
            "vdd_V": vdd,
            "modeled_pad_A": max(abs(val("@dpadhi[id]")), abs(val("@dpadlo[id]"))),
        }
    )
(OUT / "sense.json").write_text(json.dumps(sense, indent=2))

# Include VRAW sensing with simultaneous faults on all eight zones.
zone_template = zone_deck(fault=16, off=True, n=8)
combined = []
for temp, vraw, vz in itertools.product([-20, 25, 85], [0, 30, 50], [5.2, 6.0]):
    d = zone_template.replace(".temp 25", f".temp {temp}").replace("Bv=5.6", f"Bv={vz}")
    d = d.replace(
        ".end",
        f"""Vraw_supply raw_supply 0 {vraw}
Rraw_top raw_supply raw_adc 204.7k
Rraw_bottom raw_adc 0 10k
Draw_hi raw_adc vdd SCHOTTKY_ENG
Draw_lo 0 raw_adc SCHOTTKY_ENG
Dnew_padhi raw_adc vdd PAD_ENG
Dnew_padlo 0 raw_adc PAD_ENG
.end""",
    )
    sp.load(d)
    sp.command("op")

    def val(name):
        return float(sp.vector(name)[-1])

    vdd = val("vdd")
    adc = val("raw_adc")
    assert vdd < 3.6 and -0.3 <= adc <= vdd + 0.3
    for i in range(8):
        assert -0.3 <= val("adc" + str(i)) <= vdd + 0.3
    combined.append(
        {
            "temperature_C": temp,
            "vraw_V": vraw,
            "zener_model_BV": vz,
            "vdd_V": vdd,
            "raw_adc_V": adc,
        }
    )
(OUT / "sense_with_eight_zone_faults.json").write_text(json.dumps(combined, indent=2))

# Ordinary component tolerance calculations, independent of the netlist builder.
v13 = 0.8 * (1 + 100000 * (1 / 6190 + 1 / 1000000))
v33 = 0.6 * (1 + 100000 / 22100)
calcs = {
    "main_nominal_V": v13,
    "logic_before_blocker_nominal_V": v33,
    "logic_min_V_ref_1p5pct_res_1pct": 0.6 * 0.985 * (1 + 100000 * 0.99 / (22100 * 1.01)),
    "logic_max_V_ref_1p5pct_res_1pct": 0.6 * 1.015 * (1 + 100000 * 1.01 / (22100 * 0.99)),
    "efuse_nominal_limit_A": 3334 / 2490,
    "sense_scale": 1 + 204700 / 10000,
    "sense_RC_s": (1 / (1 / 204700 + 1 / 10000)) * 100e-9,
    "reservoir_nominal_F": 0.0047,
    "reservoir_minus20pct_F": 0.00376,
    "bleed_30V_to_5V_nominal_s": 20000 * 0.0047 * math.log(30 / 5),
    "bleed_35V_to_5V_maxC_maxR_s": 20000 * 1.01 * 0.0047 * 1.2 * math.log(35 / 5),
    "bleed_each_resistor_W_at_35V": (35 / 20000) ** 2 * 10000,
    "main_inductor_ripple_A_at_30V": v13 * (1 - v13 / 30) / (15e-6 * 500e3),
    "logic_inductor_ripple_A_at_15V": v33 * (1 - v33 / 15) / (3.3e-6 * 1.1e6),
}
(OUT / "calculations.json").write_text(json.dumps(calcs, indent=2))
print(
    "PASS: 24 exploratory bridge/reservoir cases, 3 crest-start cases, 24 GPIO34 clamp points, 18 combined eight-zone-fault points."
)
print(
    "These are assumed-source engineering models, not converter-loop, fuse, transformer or surge qualification."
)
print(json.dumps(calcs, indent=2))
