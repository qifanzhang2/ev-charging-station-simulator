"""Plot energy delivered and drivers fully served vs. grid capacity for one month.
 
Usage (from the project root):
    python -m scripts.plot_results                      # first month in the results file
    python -m scripts.plot_results --month 2019-03
    python -m scripts.plot_results --month 2019-03 --out figures/march.png
 
Reads the CSV produced by scripts.run_experiment
(columns: month, capacity_kw, policy, energy_delivered_pct, drivers_satisfied_pct).
"""
import argparse
import csv
import os
from collections import defaultdict
from itertools import cycle
 
import matplotlib.pyplot as plt
 
DEFAULT_RESULTS = "results/acn_caltech_monthly.csv"
MARKERS = ["o", "s", "D", "^", "v", "P", "X", "*"]
 
 
def read_rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))
 
 
def load_month(rows, month):
    """Return {policy: {"capacity", "energy", "drivers"}} for one month, policies in file order."""
    series = {}
    for row in sorted((r for r in rows if r["month"] == month), key=lambda r: float(r["capacity_kw"])):
        s = series.setdefault(row["policy"], {"capacity": [], "energy": [], "drivers": []})
        s["capacity"].append(float(row["capacity_kw"]))
        s["energy"].append(float(row["energy_delivered_pct"]))
        s["drivers"].append(float(row["drivers_satisfied_pct"]))
    return series
 
 
def plot(series, out_path, title):
    fig, (ax_energy, ax_drivers) = plt.subplots(1, 2, figsize=(11, 4.2), sharex=True)
    for (name, s), marker in zip(series.items(), cycle(MARKERS)):
        style = dict(marker=marker, markersize=4, linewidth=1.8, label=name)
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
 
    fig.suptitle(title)
    fig.tight_layout()
    if os.path.dirname(out_path):
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved {out_path}")
 
 
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", default=DEFAULT_RESULTS, help="results CSV")
    parser.add_argument("--month", help="month to plot, e.g. 2018-09 (default: first month in the file)")
    parser.add_argument("--out", default="figures/capacity_sweep.png", help="output image path")
    parser.add_argument("--site", default="Caltech ACN", help="label used in the title")
    args = parser.parse_args()
 
    rows = read_rows(args.results)
    months = sorted({r["month"] for r in rows})
    if not months:
        raise SystemExit(f"No results in {args.results}")
    month = args.month or months[0]
    if month not in months:
        raise SystemExit(f"Month {month} not in {args.results}. Available: {', '.join(months)}")
 
    plot(load_month(rows, month), args.out, title=f"{args.site}, {month}")
 
 
if __name__ == "__main__":
    main()