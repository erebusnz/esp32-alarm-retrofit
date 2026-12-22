"""Exploratory positive surge stress; never a component-survival solver.

Run: python simulations/zone-input/surge.py
Uses the existing nominal deck and real ngspice. No schematic edits.
"""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from ngspice_shared import Spice
from zone_model import deck as zone_deck

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "surge"
OUT.mkdir(parents=True, exist_ok=True)
BASE = zone_deck(fault=16)
SP = Spice()
(OUT / "engine.txt").write_text(SP.version)
INTEGRATE = np.trapezoid


def simulate(peak, width, resistance, floating=False, step_scale=1, capture=False, gap=False):
    start, edge = 20e-6, 0.1e-6
    end = start + 2 * edge + width + 300e-6
    # Zero source baseline represents a shorted zone before/after the pulse.
    stimulus = (
        f"Vsurge generator 0 PWL(0 0 {start} 0 "
        f"{start + edge} {peak} {start + edge + width} {peak} "
        f"{start + 2 * edge + width} 0 {end} 0)\n"
        f"Rsource generator field0 {resistance}"
    )
    deck = BASE.replace("Vfault0 field0 0 16", stimulus)
    if floating:
        deck = deck.replace("Vrail supply 0 3.3\nRsupply supply vdd 1", "Iblock0 a0 vdd 80n")
    step = min(width / 40, 1e-6) * step_scale
    if gap:
        # Locate 400 V at the terminal in the open-gap trajectory, then
        # prescribe a 1 ns ignition; release as the falling source reaches
        # the assumed 20 V arc voltage (zero arc holding-current limit).
        # This avoids an algebraic ideal-switch chatter loop. No reignition
        # or physical holding-current model is claimed.
        SP.load(deck)
        SP.command(f"tran {step} {end} 0 {step}")
        pre_t, pre_f = SP.vector("time"), SP.vector("field0")
        crossing = np.flatnonzero(pre_f >= 400)
        if len(crossing):
            k = crossing[0]
            firing = float(np.interp(400, pre_f[k - 1 : k + 1], pre_t[k - 1 : k + 1]))
            release = start + 2 * edge + width - edge * 20 / peak
            deck = deck.replace(
                ".end",
                f"Vignite ignition 0 PWL(0 0 {firing} 0 {firing + 1e-9} 1 "
                f"{release - 1e-10} 1 {release} 0)\n"
                "Sgap field0 arc ignition 0 GAP\nVarc arc 0 20\n"
                ".model GAP SW(Ron=1 Roff=1e12 Vt=0.5 Vh=0.1)\n.end",
            )
    SP.load(deck)
    SP.command("save all @dz0[id] @dhi0[id] @dpadhi0[id]")
    SP.command(f"tran {step} {end} 0 {step}")
    t, f, a, adc, rail = [SP.vector(x) for x in ("time", "field0", "a0", "adc0", "vdd")]
    assert t[-1] >= end * 0.999, SP.log[-10:]
    assert all(np.isfinite(v).all() for v in (t, f, a, adc, rail))
    ir = (f - a) / 1000
    pr = ir**2 * 1000
    pz = np.maximum(-SP.vector("@dz0[id]") * a, 0)
    row = dict(
        source_peak_V=peak,
        plateau_us=width * 1e6,
        source_ohm=resistance,
        gap="400V_ideal_return" if gap else "open",
        supply="floating" if floating else "powered",
        terminal_peak_V=float(f.max()),
        sense_peak_V=float(a.max()),
        adc_peak_V=float(adc.max()),
        rail_peak_V=float(rail.max()),
        adc_above_rail_V=float((adc - rail).max()),
        resistor_peak_V=float(np.abs(f - a).max()),
        resistor_peak_A=float(np.abs(ir).max()),
        resistor_peak_W=float(pr.max()),
        resistor_energy_mJ=float(INTEGRATE(pr, t) * 1e3),
        zener_peak_W=float(pz.max()),
        zener_energy_mJ=float(INTEGRATE(pz, t) * 1e3),
        clamp_peak_mA=float(SP.vector("@dhi0[id]").max() * 1e3),
        pad_peak_uA=float(SP.vector("@dpadhi0[id]").max() * 1e6),
    )
    if capture:
        suffix = "_gap400" if gap else "_gap_open"
        (OUT / ("example_1000V_50us_2ohm" + suffix + ".cir")).write_text(
            deck.replace(".end", f".tran {step} {end}\n.end")
        )
        np.savetxt(
            OUT / ("example_waveform" + suffix + ".csv"),
            np.column_stack((t, f, a, adc, rail, pr, pz)),
            delimiter=",",
            header="time_s,terminal_V,sense_V,adc_V,rail_V,resistor_W,zener_W",
            comments="",
        )
        fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
        axes[0].plot(t * 1e6, f, label="Zone terminal")
        axes[1].plot(t * 1e6, a, label="Sense")
        axes[1].plot(t * 1e6, adc, label="ADC")
        axes[1].plot(t * 1e6, rail, label="Supply")
        axes[2].plot(t * 1e6, pr, label="1 kohm resistor")
        axes[2].plot(t * 1e6, pz, label="Zener")
        for ax in axes:
            ax.grid(alpha=0.25)
            ax.legend()
        axes[0].set_ylabel("V")
        axes[1].set_ylabel("V")
        axes[2].set_ylabel("W")
        axes[2].set_xlabel("Time (us)")
        fig.suptitle(
            "1000 V / 50 us / 2 ohm: intact-component extrapolation\n"
            + row["gap"]
            + "; no thermal failure model"
        )
        fig.tight_layout()
        fig.savefig(OUT / ("waveform" + suffix + ".png"), dpi=150)
        plt.close(fig)
    return row


rows = []
for floating in (False, True):
    for resistance in (2, 42, 1000):
        for width in (1e-6, 50e-6, 1e-3):
            for peak in sorted(set(range(0, 1001, 25)) | {16}):
                for gap in (False, True):
                    rows.append(simulate(peak, width, resistance, floating, gap=gap))
            print(
                f"Completed floating={floating}, Rsource={resistance}, width={width:g}", flush=True
            )
with (OUT / "sweep.csv").open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
example = simulate(1000, 50e-6, 2, capture=True)
gap_example = simulate(1000, 50e-6, 2, capture=True, gap=True)
fine = simulate(1000, 50e-6, 2, step_scale=0.5)
gap_fine = simulate(1000, 50e-6, 2, step_scale=0.5, gap=True)
errors = {
    k: abs(example[k] - fine[k]) / max(abs(fine[k]), 1e-9)
    for k in ("sense_peak_V", "adc_peak_V", "resistor_energy_mJ", "zener_energy_mJ")
}
assert max(errors.values()) < 0.01, errors
gap_errors = {k: abs(gap_example[k] - gap_fine[k]) / max(abs(gap_fine[k]), 1e-9) for k in errors}
assert max(gap_errors.values()) < 0.01, gap_errors
fig, axes = plt.subplots(2, 2, figsize=(11, 8))
for width in (1, 50, 1000):
    selection = [
        r
        for r in rows
        if r["gap"] == "open"
        and r["supply"] == "powered"
        and r["source_ohm"] == 2
        and abs(r["plateau_us"] - width) < 1e-6
    ]
    for ax, key, label in zip(
        axes.flat,
        ("sense_peak_V", "adc_above_rail_V", "resistor_energy_mJ", "zener_energy_mJ"),
        (
            "Peak sense (V)",
            "Peak ADC above supply (V)",
            "Resistor energy (mJ)",
            "Zener energy (mJ)",
        ),
    ):
        ax.plot(
            [r["source_peak_V"] for r in selection],
            [r[key] for r in selection],
            label=f"{width:g} us",
        )
        ax.set(xlabel="Source pulse amplitude (V)", ylabel=label)
        ax.grid(alpha=0.25)
        ax.legend()
axes[0, 1].axhline(0.3, color="red", linestyle=":", label="0.3 V design check")
axes[0, 1].legend()
fig.suptitle(
    "Zone surge sweep: powered, 2 ohm source, gaps open\nEngineering extrapolation, NOT a survival envelope"
)
fig.tight_layout()
fig.savefig(OUT / "sweep.png", dpi=150)
plt.close(fig)
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
for gap in ("open", "400V_ideal_return"):
    selected = [
        r
        for r in rows
        if r["gap"] == gap
        and r["supply"] == "powered"
        and r["source_ohm"] == 2
        and abs(r["plateau_us"] - 50) < 1e-6
    ]
    for ax, key, label in zip(
        axes, ("sense_peak_V", "resistor_energy_mJ"), ("Peak sense (V)", "Resistor energy (mJ)")
    ):
        ax.plot([r["source_peak_V"] for r in selected], [r[key] for r in selected], label=gap)
        ax.set(xlabel="Source amplitude (V)", ylabel=label)
        ax.grid(alpha=0.25)
        ax.legend()
fig.suptitle(
    "400 V firing assumption: 50 us pulse, 2 ohm source\n20 V + 1 ohm arc; ideal chassis return; no failure model"
)
fig.tight_layout()
fig.savefig(OUT / "gap_comparison.png", dpi=150)
plt.close(fig)
summary = dict(
    cases=len(rows),
    example=example,
    gap_example=gap_example,
    timestep_relative_errors=errors,
    gap_timestep_relative_errors=gap_errors,
    selected_50us_2ohm=[
        r
        for r in rows
        if r["supply"] == "powered"
        and r["source_ohm"] == 2
        and abs(r["plateau_us"] - 50) < 1e-6
        and r["source_peak_V"] in (0, 16, 100, 250, 500, 1000)
    ],
)
(OUT / "summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
