"""Compare one policy against baselines across every month in the results file.

For each baseline, prints the per-month peak gain in drivers fully served and plots
the gain vs. grid capacity, one line per month plus the mean.

Usage (from the project root):
    python -m scripts.summarize_monthly
    python -m scripts.summarize_monthly --policy LLF-Feasible --baselines LLF EDF
    python -m scripts.summarize_monthly --months 2018-09 2018-12 2019-03
    python -m scripts.summarize_monthly --split 2018-11 --before-label "Free" --after-label "Paid"
    python -m scripts.summarize_monthly --targets 80 90 --reference Proportional

Reads the CSV produced by scripts.run_experiment
(columns: month, capacity_kw, policy, energy_delivered_pct, drivers_satisfied_pct).
"""
import argparse
import csv
import os
import statistics
from collections import defaultdict

import matplotlib.pyplot as plt

DEFAULT_RESULTS = "results/acn_caltech_monthly.csv"


def load(path):
    """Return {(month, capacity): {policy: (energy_pct, drivers_pct)}}."""
    table = defaultdict(dict)
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            table[(r["month"], float(r["capacity_kw"]))][r["policy"]] = (
                float(r["energy_delivered_pct"]), float(r["drivers_satisfied_pct"]))
    return table


def gap(table, month, capacity, a, b, metric):
    """metric 0 = energy delivered, 1 = drivers fully served; returns a minus b in pp."""
    return table[(month, capacity)][a][metric] - table[(month, capacity)][b][metric]


def summarize(table, months, capacities, policy, baseline):
    print(f"\n{policy} vs {baseline} (drivers fully served)")
    print(f"{'month':8} {'peak gain':>10} {'at kW':>6} {'energy change':>14} {'worst gap':>10}")
    peaks = []
    for m in months:
        gains = {c: gap(table, m, c, policy, baseline, 1) for c in capacities}
        best = max(gains, key=gains.get)
        peaks.append(gains[best])
        print(f"{m:8} {gains[best]:9.1f}pp {best:6.0f} "
              f"{gap(table, m, best, policy, baseline, 0):13.1f}pp {min(gains.values()):9.1f}pp")
    never_worse = sum(1 for m in months if min(gap(table, m, c, policy, baseline, 1) for c in capacities) >= 0)
    spread = f", sd {statistics.stdev(peaks):.1f} pp" if len(peaks) > 1 else ""
    print(f"Never worse than {baseline}: {never_worse}/{len(months)} months. "
          f"Peak gain: mean {statistics.mean(peaks):.1f} pp{spread}, "
          f"range {min(peaks):.1f} to {max(peaks):.1f} pp")


def capacity_needed(table, month, capacities, policy, target):
    """Smallest swept capacity at which `policy` fully serves at least `target`% of drivers, else None."""
    for c in capacities:
        if table[(month, c)][policy][1] >= target:
            return c
    return None


def capacity_table(table, months, capacities, policies, target, reference):
    """Print and return the capacity each policy needs to fully serve `target`% of drivers, per month."""
    step = min(b - a for a, b in zip(capacities, capacities[1:])) if len(capacities) > 1 else 0
    print(f"\nGrid capacity (kW) needed to fully serve >= {target:g}% of drivers "
          f"(swept in {step:g} kW steps; '-' = not reached by {capacities[-1]:g} kW)")
    print(f"{'month':8} " + " ".join(f"{p:>13}" for p in policies))
    rows = []
    for m in months:
        needed = {p: capacity_needed(table, m, capacities, p, target) for p in policies}
        rows.append((m, needed))
        print(f"{m:8} " + " ".join(f"{('-' if needed[p] is None else f'{needed[p]:g}'):>13}" for p in policies))

    if reference in policies:
        print(f"Capacity saved vs {reference} (months where both reach the target):")
        for p in policies:
            if p == reference:
                continue
            savings = [(n[reference] - n[p]) / n[reference] * 100
                       for _, n in rows if n[reference] is not None and n[p] is not None]
            if savings:
                print(f"  {p:13} mean {statistics.mean(savings):5.1f}%  "
                      f"range {min(savings):5.1f}% to {max(savings):5.1f}%  ({len(savings)} months)")
    return rows


def write_capacity_csv(path, all_rows, policies):
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["target_pct", "month", *policies])
        for target, rows in all_rows:
            for month, needed in rows:
                writer.writerow([target, month, *("" if needed[p] is None else needed[p] for p in policies)])
    print(f"\nSaved {path}")


def plot(table, months, capacities, policy, baselines, args):
    fig, axes = plt.subplots(1, len(baselines), figsize=(5.5 * len(baselines), 4.2), squeeze=False)
    for ax, baseline in zip(axes[0], baselines):
        for m in months:
            if args.split:
                color = "tab:red" if m < args.split else "tab:blue"
            else:
                color = "tab:blue"
            ax.plot(capacities, [gap(table, m, c, policy, baseline, 1) for c in capacities],
                    color=color, alpha=0.45, linewidth=1)
        mean = [statistics.mean(gap(table, m, c, policy, baseline, 1) for m in months) for c in capacities]
        ax.plot(capacities, mean, color="black", linewidth=2.5, label=f"Mean of {len(months)} months")
        if args.split:
            ax.plot([], [], color="tab:red", label=f"{args.before_label} (before {args.split})")
            ax.plot([], [], color="tab:blue", label=f"{args.after_label} (from {args.split})")
        else:
            ax.plot([], [], color="tab:blue", label="Individual months")
        ax.axhline(0, color="gray", linewidth=0.8)
        ax.set_title(f"{policy} minus {baseline}")
        ax.set_xlabel("Grid capacity (kW)")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    axes[0][0].set_ylabel("Drivers fully served (pp)")

    period = months[0] if len(months) == 1 else f"{months[0]} to {months[-1]}"
    fig.suptitle(f"{args.site}, {period}: gain in drivers fully served, one line per month")
    fig.tight_layout()
    if os.path.dirname(args.out):
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
    fig.savefig(args.out, dpi=150)
    plt.close(fig)
    print(f"\nSaved {args.out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", default=DEFAULT_RESULTS, help="results CSV")
    parser.add_argument("--policy", default="LLF-Feasible", help="policy to evaluate")
    parser.add_argument("--baselines", nargs="+", default=["LLF", "EDF"], help="policies to compare against")
    parser.add_argument("--months", nargs="+", help="months to include (default: all in the file)")
    parser.add_argument("--split", help="optional month that starts a second regime, e.g. 2018-11")
    parser.add_argument("--before-label", default="Before", help="legend label for months before --split")
    parser.add_argument("--after-label", default="After", help="legend label for months from --split")
    parser.add_argument("--site", default="Caltech ACN", help="label used in the title")
    parser.add_argument("--out", default="figures/monthly_gain.png", help="output image path")
    parser.add_argument("--targets", nargs="+", type=float, default=[90],
                        help="driver-served targets (%%) for the capacity-needed table")
    parser.add_argument("--reference", default="Proportional",
                        help="policy used as the baseline for capacity savings")
    parser.add_argument("--capacity-out", default="results/capacity_needed.csv",
                        help="CSV for the capacity-needed table")
    args = parser.parse_args()

    table = load(args.results)
    available = sorted({m for m, _ in table})
    months = sorted(args.months) if args.months else available
    missing = [m for m in months if m not in available]
    if missing:
        raise SystemExit(f"Months not in {args.results}: {', '.join(missing)}. Available: {', '.join(available)}")

    capacities = sorted({c for m, c in table if m in months})
    policies = {p for (m, _), row in table.items() if m in months for p in row}
    for name in [args.policy, *args.baselines]:
        if name not in policies:
            raise SystemExit(f"Policy {name!r} not in results. Available: {', '.join(sorted(policies))}")

    for baseline in args.baselines:
        summarize(table, months, capacities, args.policy, baseline)

    # policies in a stable order: file order is lost in the dict, so sort with the reference first
    ordered = sorted(policies, key=lambda p: (p != args.reference, p))
    capacity_rows = [(t, capacity_table(table, months, capacities, ordered, t, args.reference))
                     for t in args.targets]
    write_capacity_csv(args.capacity_out, capacity_rows, ordered)

    plot(table, months, capacities, args.policy, args.baselines, args)


if __name__ == "__main__":
    main()
