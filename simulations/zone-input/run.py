import csv
import itertools
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from ngspice_shared import Spice
from zone_model import deck

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
sp = Spice()
(OUT / "engine.txt").write_text(sp.version)


def op(**kwargs):
    d = deck(**kwargs)
    sp.load(d)
    sp.command("op")

    def val(x):
        return float(sp.vector(x)[-1])

    v = val("vdd")
    a = val("a0")
    adc = val("adc0")
    f = val("field0")
    result = {
        "vdd": v,
        "sense": a,
        "adc": adc,
        "count": adc / v * 1023 if v > 3 else None,
        "rfield_mW": (f - a) ** 2 / (1000 * (kwargs.get("corner") or {}).get("rf", 1)) * 1000,
        "zener_mW": a * max(0, -val("@dz0[id]")) * 1000,
        "pad_A": max(abs(val("@dpadhi0[id]")), abs(val("@dpadlo0[id]"))),
        "supply_mA": -val("i(vrail)") * 1000 if not kwargs.get("off") else None,
    }
    return result


nominal = []
for name, kw in [
    ("short", {"loop": 0}),
    ("eol_2k2", {}),
    ("eol_4k7", {"loop": 4700}),
    ("open", {"loop": 1e12}),
    ("fault12", {"fault": 12}),
    ("fault16", {"fault": 16}),
    ("fault_minus16", {"fault": -16}),
    ("on_16V_8zones", {"fault": 16, "n": 8}),
    ("off_16V_8zones", {"fault": 16, "off": True, "n": 8}),
]:
    row = {"case": name, **op(**kw)}
    nominal.append(row)
    (OUT / (name + ".cir")).write_text(deck(**kw) + "\n")
    print(row)
(OUT / "nominal.json").write_text(json.dumps(nominal, indent=2))
# Tolerance envelope: independent resistor ratios, supply, diode Vf uncertainty,
# temperature, ADC leakage, EOL tolerance and 100 ohm cable.
rows = []
for temp, vdd, vf, ratio, rp, rf, iadc in itertools.product(
    [-20, 25, 85], [3.135, 3.465], [-0.12, 0.12], [-1, 1], [-1, 1], [-1, 1], [-1e-6, 1e-6]
):
    c = dict(
        temp=temp,
        vf_offset=vf,
        rt=1 + 0.01 * ratio,
        rb=1 - 0.01 * ratio,
        rp=1 + 0.01 * rp,
        rf=1 + 0.01 * rf,
        iadc=iadc,
    )
    for name, kw in [
        ("short", {"loop": 0}),
        ("2k2_min", {"loop": 2090}),
        ("2k2_max", {"loop": 2410}),
        ("4k7_min", {"loop": 4465}),
        ("4k7_max", {"loop": 5035}),
        ("open", {"loop": 1e12}),
        ("fault12", {"fault": 12}),
        ("fault16", {"fault": 16}),
    ]:
        if name.startswith("fault"):
            c["vz"] = 5.20 if ratio < 0 else 6.00
        else:
            c["vz"] = 5.6
        res = op(vdd=vdd, corner=c, **kw)
        assert -0.3 <= res["adc"] <= res["vdd"] + 0.3, (name, c, res)
        assert res["supply_mA"] >= 0, (name, c, res)
        assert res["rfield_mW"] < 250, (name, c, res)
        assert res["zener_mW"] < 150, (name, c, res)
        rows.append({"case": name, **c, **res})
with (OUT / "corners.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
summary = {
    name: {
        key: [
            min(r[key] for r in rows if r["case"] == name),
            max(r[key] for r in rows if r["case"] == name),
        ]
        for key in ["count", "adc", "rfield_mW", "zener_mW"]
    }
    for name in sorted(set(r["case"] for r in rows))
}
print("Corner ranges:", json.dumps(summary, indent=2))
(OUT / "corners_summary.json").write_text(json.dumps(summary, indent=2))
# Off-state reverse leakage of the blocking diode is injected for eight channels.
offrows = []
for temp, vz in itertools.product([-20, 25, 85], [5.20, 6.00]):
    res = op(fault=16, off=True, n=8, corner=dict(temp=temp, vz=vz, iadc=-1e-6))
    assert res["vdd"] < 2.2 and res["adc"] < 2.2 and res["adc"] - res["vdd"] < 0.3, res
    offrows.append({"temp": temp, "vz": vz, **res})
(OUT / "off_corners.json").write_text(json.dumps(offrows, indent=2))
# Fault application/removal and extremely fast forced power loss/restart.

trans = []
for test in ["fault", "power"]:
    d = deck(transient=test, n=2, fault=16 if test == "power" else None)
    (OUT / (test + "_transient.cir")).write_text(d + "\n")
    sp.load(d)
    sp.command("save all @dpadhi0[id] @dpadlo0[id]")
    sp.command("tran 1u " + ("35m" if test == "fault" else "45m"))
    t = sp.vector("time")
    rail = sp.vector("vdd")
    adc = sp.vector("adc0")
    healthy = sp.vector("adc1")
    field = sp.vector("field0")
    sense = sp.vector("a0")
    assert np.max(adc - rail) < 0.3, (test, "ADC above VDD", np.max(adc - rail))
    assert np.min(adc) > -0.3
    # Settled healthy zone remains within its normal 2.2k window while fault active.
    mask = (t > 0.010) & (t < 0.019)
    counts = healthy[mask] / rail[mask] * 1023
    assert np.min(counts) > 70 and np.max(counts) < 130
    record = {
        "test": test,
        "peak_pad_current_A": float(
            max(abs(sp.vector("@dpadhi0[id]")).max(), abs(sp.vector("@dpadlo0[id]")).max())
        ),
        "max_adc": float(adc.max()),
        "max_adc_minus_vdd": float((adc - rail).max()),
        "min_adc": float(adc.min()),
        "healthy_count_during_fault": [float(counts.min()), float(counts.max())],
    }
    trans.append(record)
    np.savetxt(
        OUT / (test + "_transient.csv.gz"),
        np.column_stack([t, field, sense, rail, adc, healthy]),
        delimiter=",",
        header="time,field,sense,vdd,adc_fault_zone,adc_healthy_zone",
        comments="",
    )
    fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    ax[0].plot(t * 1000, field, label="Zone terminal")
    ax[0].plot(t * 1000, sense, label="Clamped sense")
    ax[0].plot(t * 1000, rail, label="3.3 V rail")
    ax[1].plot(t * 1000, adc, label="ADC zone 1")
    ax[1].plot(t * 1000, healthy, label="ADC healthy zone 2")
    ax[1].plot(t * 1000, rail + 0.3, ":", label="VDD + 0.3 V (design check)")
    for a in ax:
        a.set_ylabel("Voltage (V)")
        a.grid(alpha=0.2)
        a.legend(loc="upper right")
    ax[1].set_xlabel("Time (ms)")
    fig.suptitle("Zone input: " + test + " / ngspice engineering-model simulation")
    fig.tight_layout()
    fig.savefig(OUT / (test + "_transient.png"), dpi=160)
    plt.close(fig)
(OUT / "transients.json").write_text(json.dumps(trans, indent=2))
# Continuous resistance curve for commissioning and profile choice.
sweep = []
for r in np.geomspace(1, 100000, 100):
    sweep.append((float(r), op(loop=float(r))["count"]))
np.savetxt(
    OUT / "resistance_sweep.csv", sweep, delimiter=",", header="loop_ohm,ADC_count", comments=""
)
fig, ax = plt.subplots(figsize=(9, 4))
ax.semilogx(*zip(*sweep))
ax.set(
    xlabel="Loop resistance (ohm)",
    ylabel="ADC count / 1023",
    title="EOL response — nominal engineering models",
)
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(OUT / "resistance_sweep.png", dpi=160)
plt.close(fig)
print(
    f"PASS: {len(rows)} powered corner cases, {len(offrows)} eight-zone off cases, two transient scenarios."
)

# Conservative S/H stress surrogate, not a device-specific ADC macromodel:
# 100 pF previously charged to 3.3 V, reset for 100 us, then connected for 200 us.
# This deliberately exceeds a small MCU ADC's typical sampling capacitance.
d = deck().replace(
    ".end",
    """Vtrack track 0 PULSE(0 1 100u 1n 1n 200u 1m)
Vreset reset 0 PULSE(1 0 100u 1n 1n 200u 1m)
Vprevious previous 0 3.3
Ssample adc0 hold track 0 SAMPLE
Sreset previous hold reset 0 SAMPLE
.model SAMPLE SW(Ron=100 Roff=1e12 Vt=0.5 Vh=0)
Chold hold 0 100p
.end""",
)
(OUT / "acquisition.cir").write_text(d)
sp.load(d)
sp.command("tran 0.1u 300u")
t = sp.vector("time")
h = sp.vector("hold")
nominal_adc = nominal[1]["adc"]
error_counts = abs(float(np.interp(150e-6, t, h)) - nominal_adc) / 3.3 * 1023
assert error_counts < 0.5, error_counts
(OUT / "acquisition.json").write_text(
    json.dumps(
        {"assumed_sample_capacitance_pF": 100, "acquisition_us": 50, "error_counts": error_counts},
        indent=2,
    )
)
# Explicit classification checks with an additional +/-5-count ADC error budget.
for name in ["2k2_min", "2k2_max"]:
    lo, hi = summary[name]["count"]
    assert lo - 5 > 75 and hi + 5 < 130
for name in ["4k7_min", "4k7_max"]:
    lo, hi = summary[name]["count"]
    assert lo - 5 > 105 and hi + 5 < 165
for name in ["short", "open", "fault12", "fault16"]:
    lo, hi = summary[name]["count"]
    assert hi + 5 < 75 or lo - 5 > 165
# Disconnected regulator: eight simultaneous faults charge an initially dead rail.
d = deck(off=True, n=8, fault=16)
for i in range(8):
    d = d.replace(
        f"Vfault{i} field{i} 0 16", f"Vfault{i} field{i} 0 PWL(0 0 5m 0 5.001m 16 50m 16)"
    )
(OUT / "floating_rail_transient.cir").write_text(d)
sp.load(d)
sp.command("tran 1u 50m")
t = sp.vector("time")
a = sp.vector("adc0")
v = sp.vector("vdd")
assert a.max() < 2.2 and v.max() < 2.2 and (a - v).max() < 0.3
(OUT / "floating_rail.json").write_text(
    json.dumps(
        {
            "max_rail_V": float(v.max()),
            "max_adc_V": float(a.max()),
            "max_adc_minus_rail_V": float((a - v).max()),
        },
        indent=2,
    )
)
fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(t * 1e3, v, label="Floating shared rail")
ax.plot(t * 1e3, a, label="Zone ADC")
ax.set(
    xlabel="Time (ms)",
    ylabel="Voltage (V)",
    title="Eight +16 V faults, supply disconnected — partial back-power permitted",
)
ax.legend()
ax.grid(alpha=0.2)
fig.tight_layout()
fig.savefig(OUT / "floating_rail.png", dpi=160)
plt.close(fig)
print("PASS: classification margins, acquisition surrogate, and eight-zone floating-rail startup.")

# Selected 0805 capacitor sensitivity, not a vendor macromodel or a guaranteed
# all-frequency ESR envelope. C3 max ESR is specified at 100 kHz / 25 C.
# Bulk 6.4..14.4 uF combines +/-20% initial tolerance and +/-20% temperature.
# Field/bypass 50..130 nF is an explicit DC-bias/aging/temperature stress range.
caprows = []
for cb, esr, scale in itertools.product([0.64, 1.44], [0.05, 5.9], [-1, 1]):
    corner = dict(
        cb=cb, bulk_esr=esr, cf=0.5 if scale < 0 else 1.3, ca=0.947 if scale < 0 else 1.053
    )
    d = deck(transient="power", n=8, fault=16, corner=corner)
    sp.load(d)
    sp.command("tran 1u 45m")
    rail = sp.vector("vdd")
    adc = sp.vector("adc0")
    bulk = sp.vector("bulk")
    assert np.max(adc - rail) < 0.3 and np.min(adc) > -0.3
    assert np.min(bulk) > -1e-6 and np.max(bulk) < 5.0
    caprows.append(
        {
            **corner,
            "max_adc_minus_vdd_V": float((adc - rail).max()),
            "min_bulk_V": float(bulk.min()),
            "max_bulk_V": float(bulk.max()),
        }
    )
(OUT / "capacitor_corners.json").write_text(json.dumps(caprows, indent=2))
print(
    f"PASS: {len(caprows)} selected-capacitor power-cycle sensitivity cases, including C3 polarity."
)
