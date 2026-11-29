"""Plot energy delivered and drivers fully served vs. grid capacity, one line per policy.
 
Usage (from the project root):
    python -m scripts.plot_results
Reads  results/acn_caltech_201809.csv
Writes figures/capacity_sweep.png
"""
import csv
import os
from collections import defaultdict
 
import matplotlib.pyplot as plt
 
RESULTS_PATH = "results/acn_caltech_201809.csv"
FIGURE_PATH = "figures/capacity_sweep.png"
POLICY_ORDER = ["EDF", "LLF", "Proportional","LLF-Feasible"]
 
 
def load_results(path):
    """Return {policy: {"capacity": [...], "energy": [...], "drivers": [...]}} sorted by capacity."""
    series = defaultdict(lambda: {"capacity": [], "energy": [], "drivers": []})
    with open(path, newline="") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: float(r["capacity_kw"]))
    for row in rows:
        s = series[row["policy"]]
        s["capacity"].append(float(row["capacity_kw"]))
        s["energy"].append(float(row["energy_delivered_pct"]))
        s["drivers"].append(float(row["drivers_satisfied_pct"]))
    return series
 
 
def plot(series, out_path):
    fig, (ax_energy, ax_drivers) = plt.subplots(1, 2, figsize=(11, 4.2), sharex=True)
    markers = {"EDF": "o", "LLF": "s", "Proportional": "^","LLF-Feasible":"D"}
    for name in POLICY_ORDER:
        if name not in series:
            continue
        s = series[name]
        style = dict(marker=markers.get(name, "o"), markersize=4, linewidth=1.8, label=name)
        ax_energy.plot(s["capacity"], s["energy"], **style)
        ax_drivers.plot(s["capacity"], s["drivers"], **style)
 
    ax_energy.set_title("Energy demand met")
    ax_energy.set_ylabel("Energy delivered (%)")
    ax_drivers.set_title("Drivers fully served")
    ax_drivers.set_ylabel("Drivers fully served (%)")
    for ax in (ax_energy, ax_drivers):
        ax.set_xlabel("Grid capacity (kW)")
        ax.set_ylim(0, 102)
        ax.grid(alpha=0.3)
        ax.legend()
 
    fig.suptitle("Caltech ACN, Sept 2018 (2,315 sessions, 54 EVSEs)")
    fig.tight_layout()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=150)
    print(f"Saved {out_path}")
 
 
if __name__ == "__main__":
    plot(load_results(RESULTS_PATH), FIGURE_PATH)