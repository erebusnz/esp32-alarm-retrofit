"""Build the SPICE input shared by the zone, surge and power simulations."""

from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = (HERE / "models/engineering.lib").read_text(encoding="utf-8-sig")


def deck(loop=2200, fault=None, vdd=3.3, off=False, n=1, corner=None, transient=None):
    c = corner or {}

    def r(name, value):
        return value * c.get(name, 1)

    model = MODELS.replace("Bv=5.6", f"Bv={c.get('vz', 5.6)}")
    # Vf sweep offset is in series with the physical diode, not a substitute for it.
    lines = [
        "Zone 1 revision B - EOL and sustained miswire",
        model,
        ".options reltol=1e-5 abstol=1p vntol=1u",
        f".temp {c.get('temp', 25)}",
        "Rbleed vdd 0 10k",
        f"Rbulk_esr vdd bulk {c.get('bulk_esr', 5.9)}",
        f"Cbulk bulk 0 {r('cb', 10e-6)}",
        f"Cbypass vdd 0 {r('cf', 100e-9)}",
    ]
    if transient == "power":
        lines += [
            "Vrail supply 0 PWL(0 0 5m 0 6m 3.3 20m 3.3 20.001m 0 30m 0 31m 3.3 45m 3.3)",
            "Rsupply supply vdd 1",
        ]
    elif not off:
        lines += [f"Vrail supply 0 {vdd}", "Rsupply supply vdd 1"]
    for i in range(n):
        s = str(i)
        A = "a" + s
        F = "field" + s
        X = "adc" + s
        P = "pull" + s
        G = "exc" + s
        lines += [
            f"Dblock{s} vdd {G} BAS116H_ENG",
            f"Vf{s} {G} {P} {c.get('vf_offset', 0)}",
            f"Rpull{s} {P} {A} {r('rp', 4700)}",
            f"Rfield{s} {F} {A} {r('rf', 1000)}",
            f"Dz{s} 0 {A} ZENER_ENG",
            f"Cfield{s} {A} 0 {r('cf', 100e-9)}",
            f"Rtop{s} {A} {X} {r('rt', 22000)}",
            f"Rbottom{s} {X} 0 {r('rb', 10000)}",
            f"Cadc{s} {X} 0 {r('ca', 1e-9)}",
            f"Dhi{s} {X} vdd SCHOTTKY_ENG",
            f"Dlo{s} 0 {X} SCHOTTKY_ENG",
            f"Dpadhi{s} {X} vdd PAD_ENG",
            f"Dpadlo{s} 0 {X} PAD_ENG",
            f"Iadc{s} {X} 0 {c.get('iadc', 0)}",
        ]
        if off:
            lines += [f"Iblock{s} {A} vdd 80n"]
        if transient == "fault" and i == 0:
            lines += [
                "Vfault fault 0 PWL(0 0 5m 0 5.001m 16 20m 16 20.001m 0 35m 0)",
                "Venable en 0 PWL(0 0 5m 0 5.001m 1 20m 1 20.001m 0 35m 0)",
                f"Sfault {F} fault en 0 FAULTSW",
                ".model FAULTSW SW(Ron=0.01 Roff=1e12 Vt=0.5 Vh=0)",
                f"Rloop{s} {F} 0 {loop}",
            ]
        elif fault is not None and (i == 0 or off or n == 8):
            lines += [f"Vfault{s} {F} 0 {fault}"]
        else:
            lines += [f"Rloop{s} {F} 0 {max(loop, 0.001)}"]
    lines += [".end"]
    return "\n".join(lines)
