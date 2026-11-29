# EV Charging Station Simulator

An event-driven simulator for EV charging stations with limited grid capacity. It replays real charging sessions from Caltech's public [ACN-Data](https://ev.caltech.edu/dataset) and compares how different power-allocation strategies serve drivers.

Using it, I reproduced the single-phase benchmark from Caltech's [ACN-Sim paper](https://arxiv.org/abs/2012.02809) within about one percentage point, then showed that the paper's energy-based metric hides a large difference between two scheduling algorithms, traced the cause, and fixed it.

![Capacity sweep](figures/capacity_sweep.png)

## Key Results

Setup: 2,315 real sessions from the Caltech ACN garage, September 2018, 54 Level-2 chargers. Grid capacity was swept from 10 to 100 kW in 5 kW steps for each policy. One full month replays in about 0.25 s.

**1. Reproduction of ACN-Sim (left plot).** Energy delivered vs. grid capacity matches the paper's single-phase results: EDF and LLF nearly coincide and beat proportional sharing by up to about 6 percentage points around 45 to 50 kW.

| Capacity | EDF / LLF (this simulator) | EDF / LLF (paper, read from figure) | Proportional (this simulator) | Round Robin (paper, read from figure) |
|---|---|---|---|---|
| 20 kW | 59.1 / 59.4 % | ~59 % | 55.0 % | ~55 % |
| 40 kW | 89.9 / 90.3 % | ~90 % | 84.8 % | ~85 % |
| 60 kW | 99.7 / 100.0 % | ~100 % | 96.8 % | ~96 % |

Paper values were read by eye from Fig. 6 (left) and are approximate.

**2. The energy metric hides a large gap between EDF and LLF (right plot).** EDF and LLF deliver almost the same total energy, but they serve very different numbers of drivers in full:

| Capacity | EDF | LLF | LLF-Feasible | Proportional |
|---|---|---|---|---|
| 20 kW | 45.7 % | 29.7 % | **51.5 %** | 29.2 % |
| 30 kW | 65.0 % | 45.7 % | **66.2 %** | 44.2 % |
| 40 kW | 81.0 % | 64.4 % | **82.3 %** | 62.0 % |

*Percentage of drivers who received their full energy demand before leaving.*

**3. Cause and fix.** Least-laxity-first serves the most urgent vehicle first, including vehicles that can no longer finish even at full power (negative laxity). Under scarce power, this spreads energy across many vehicles that end up just short. A feasibility-first variant, which serves vehicles that can still finish before those that cannot, raises the share of fully served drivers by about 20 percentage points at 20 to 40 kW and slightly outperforms EDF, at a cost of roughly 1 to 2.5 percentage points of total energy delivered.

## Design

```
ev_sim/
├── models.py       Port, Vehicle
├── billing.py      Billing_Engine: time-of-use rates, fast-charge premium, VIP discount, idle fees
├── policies.py     Allocation strategies (Strategy + Template Method patterns)
├── manager.py      ChargingStationManager: events, time advance, power allocation
├── simulator.py    ChargingSession, Simulator: event queue and main loop
├── results.py      SessionResult: per-session outcome
└── data_loader.py  Converts ACN-Data records into ChargingSession objects
scripts/
├── download_acn.py    Downloads sessions from the ACN-Data API
├── run_experiment.py  Capacity sweep for every policy, writes results/*.csv
└── plot_results.py    Plots results to figures/
tests/
```

**Allocation policies** share one interface, `allocate(requests, capacity_kw, now) -> {port_id: kW}`. A policy only computes; the manager applies the result to ports.

| Policy | Rule |
|---|---|
| `ProportionalSharePolicy` | Split power in proportion to each vehicle's maximum rate |
| `WeightedProportionalPolicy` | Same, with weights per user tier (for example VIP = 2) |
| `EDFPolicy` | Earliest departure first, each served at full rate until power runs out |
| `LLFPolicy` | Least laxity first; laxity = time until departure minus time needed at full rate |
| `FeasibleFirstLLFPolicy` | LLF, but vehicles that can still finish are served before those that cannot |

EDF and LLF share a `PriorityGreedyPolicy` base class that implements the greedy fill; subclasses only define `priority()`. The feasibility-first variant overrides four lines of LLF.

## Key Design Decisions

**Completion is an internal event.** Plug-ins and departures come from the data, but the moment a vehicle meets its demand is computed by the manager. The simulator advances to whichever comes first, so freed power is reallocated immediately. Without this, power from finished vehicles would sit idle until the next arrival or departure. In a two-car test, that bug would have delivered 50 kWh instead of the correct 90 kWh.

**Settle before changing state.** Every event follows the same order: validate inputs, advance time with the old power allocation, change state, then reallocate. Otherwise a new arrival would retroactively apply the new, lower power to earlier charging.

**Weighted allocation instead of strict priority.** An early version served VIPs first and gave regular users only the leftovers, which starved them under heavy VIP demand. Weighted proportional sharing avoids that, and strict priority remains available as a limiting case.

**Validate at the boundary.** The data loader skips and counts records with missing departure times, non-positive energy, or departures not after arrivals. The core model raises on invalid input instead of guessing. Clean data never reaches the manager's error paths, and bugs surface immediately.

**Time handling.** ACN-Data stores times in GMT. The loader converts them to seconds since local midnight in Los Angeles, so time-of-use pricing lines up with real clock hours.

## Modeling Assumptions

- **Demand.** Most sessions lack driver-entered requests, so each session's real `kWhDelivered` is used as its demand.
- **Charger limit.** All 54 chargers are modeled at 32 A × 208 V ≈ 6.656 kW, matching the Caltech garage's Level-2 EVSEs.
- **Single-phase.** Grid capacity is a single aggregate kW limit, so results are compared with the paper's single-phase model.
- **Ideal batteries and chargers.** Vehicles accept full power until done, and charging rates are continuous rather than discrete pilot levels. ACN-Sim's Fig. 6 experiment makes the same assumptions.
- **Event-driven timing.** The paper uses 5-minute time steps; this simulator computes exact completion times, which accounts for small numeric differences.

With unlimited capacity, 99.96 % of energy is delivered but only about 97.3 % of drivers are marked fully served: some sessions fall short by a tiny amount, likely because real chargers delivered slightly above 6.656 kW.

## Reproducing the Results

```bash
pip install pytest matplotlib requests
```

1. Register at [ev.caltech.edu](https://ev.caltech.edu/register) for an ACN-Data API token. Put it in a local file that is listed in `.gitignore`, as described in `scripts/download_acn.py`. Never commit the token.
2. Download September 2018 Caltech sessions to `data/` (about 2,300 sessions, 93 API pages):
   ```bash
   python -m scripts.download_acn
   ```
3. Run the capacity sweep (about 20 seconds) and plot:
   ```bash
   python -m scripts.run_experiment
   python -m scripts.plot_results
   ```

Results are written to `results/acn_caltech_201809.csv` and the figure to `figures/capacity_sweep.png`. Run commands from the project root with `python -m` so that the `ev_sim` package is importable.

## Tests

```bash
pytest
```

The 67 tests cover charging and billing (rate boundaries at 06:00 and 22:00, idle fees, VIP and fast-charge pricing), event ordering (settling before plug-ins and grid changes, no double billing), each allocation policy in isolation, simulator behavior (power released on completion, unplug before plug-in on the same port), and the data loader (GMT-to-local conversion and skipping invalid records, using small temporary files instead of the real dataset).

## Limitations and Next Steps

- No three-phase network model, so the paper's three-phase results are not reproduced.
- One site and one month of data.
- Demand is approximated by delivered energy, which may understate demand for sessions interrupted by departure.
- Possible extensions: an offline-optimal upper bound via linear programming, the effect of inaccurate driver-reported departure times, and minimum charging rates with redistribution.

## References

- ACN-Data: Analysis and Applications of an Open EV Charging Dataset. [ev.caltech.edu/dataset](https://ev.caltech.edu/dataset)
- ACN-Sim: An Open-Source Simulator for Data-Driven Electric Vehicle Charging Research. [arXiv:2012.02809](https://arxiv.org/abs/2012.02809)
