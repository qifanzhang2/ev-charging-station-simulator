# Details

Methodology and design notes for the [EV Charging Station Simulator](../README.md).

## Design

```
ev_sim/
├── models.py       Port, Vehicle
├── billing.py      Time-of-use rates, fast-charge premium, VIP discount, idle fees
├── policies.py     Allocation strategies (Strategy + Template Method)
├── manager.py      ChargingStationManager: events, time advance, power allocation
├── simulator.py    ChargingSession, Simulator: event queue and main loop
├── results.py      SessionResult: per-session outcome
└── data_loader.py  ACN-Data records -> ChargingSession, with validation
scripts/
├── download_acn.py       Downloads one JSON file per month from the ACN-Data API
├── run_experiment.py     Every month x policy x capacity -> results/acn_caltech_monthly.csv
├── plot_results.py       Single-month policy comparison
└── summarize_monthly.py  Cross-month gains, capacity-needed table, monthly figure
tests/
Dockerfile                Python 3.11 image with dependencies; runs the tests by default
.github/workflows/tests.yml  CI: tests on Python 3.10-3.12, plus Docker build and tests
requirements.txt          Third-party dependencies (matplotlib, pytest, requests)
```

Every policy implements `allocate(requests, capacity_kw, now) -> {port_id: kW}`. A policy only computes; the manager applies the result.

| Policy | Rule |
|---|---|
| `ProportionalSharePolicy` | Split power in proportion to each car's maximum rate |
| `WeightedProportionalPolicy` | Same, weighted by user tier (for example VIP = 2) |
| `EDFPolicy` | Earliest departure first, each served at full rate until power runs out |
| `LLFPolicy` | Least laxity first; laxity = time until departure minus time needed at full rate |
| `FeasibleFirstLLFPolicy` | LLF, but cars that can still finish come before cars that cannot |

EDF and LLF share a `PriorityGreedyPolicy` base class that implements the greedy fill; subclasses only define `priority()`. The feasibility-first variant reuses LLF's laxity and overrides four lines.

## Key Design Decisions

**Completion is an internal event.** Arrivals and departures come from the data; the moment a car meets its demand is computed by the manager. The simulator advances to whichever comes first, so freed power is reallocated immediately. Without this, in a two-car test the second car would have received 50 kWh instead of the correct 90 kWh.

**Reproducible environment.** The Dockerfile copies `requirements.txt` and installs dependencies before copying the code, so a code-only change reuses the cached dependency layer and rebuilds in seconds. The token file and `data/` are excluded via `.dockerignore`; data and results are mounted at run time instead. CI builds the image on every push, so the environment others use is always one that has passed the tests.

**Settle before changing state.** Every event validates its inputs, advances time using the old allocation, changes state, then reallocates. Otherwise a new arrival would retroactively apply new, lower power to earlier charging.

**Validate at the boundary.** The data loader skips and counts records with missing departure times, non-positive energy, or departures not after arrivals. The core model raises on invalid input, so bugs surface immediately instead of being silently absorbed.

**Time zones.** ACN-Data stores times in GMT. The downloader computes each month's boundaries from local midnight in Los Angeles, so daylight-saving changes are handled; the loader converts timestamps to seconds since that local midnight.

**No hard-coded months or policies in analysis.** Months, policies, baselines, targets, and output paths are command-line options, and invalid choices fail with a list of the available values.

## Modeling Assumptions

- **Demand.** Most sessions lack driver-entered requests, so each session's real `kWhDelivered` is used as its demand.
- **Charger limit.** All chargers are modeled at 32 A x 208 V ≈ 6.656 kW, matching the garage's Level-2 EVSEs.
- **Single-phase.** Grid capacity is one aggregate kW limit, so results are compared with the paper's single-phase model.
- **Ideal batteries and chargers.** Cars accept full power until done, and rates are continuous. ACN-Sim's Fig. 6 experiment makes the same assumptions.
- **Exact event timing** instead of the paper's 5-minute time steps, which accounts for small numeric differences.
- With unlimited capacity, about 98.5% of drivers are fully served rather than 100%. The remaining sessions likely charged above 6.656 kW in reality or stayed too briefly to finish at that rate.
- Time-of-use pricing maps seconds to clock hours with a fixed 24-hour day, so in the two months containing a daylight-saving change, prices after the change are offset by an hour. This affects billing only, not the results above.

## Tests

```bash
pytest
```

The suite covers billing (rate boundaries at 06:00 and 22:00, idle fees, VIP and fast-charge pricing), event ordering (settling before plug-ins and grid changes, no double billing), each allocation policy in isolation, simulator behavior (power released on completion, unplug before plug-in on the same port), and the data loader (GMT-to-local conversion and skipping invalid records, using small temporary files instead of the real dataset). GitHub Actions runs the suite on Python 3.10, 3.11, and 3.12, and again inside the Docker image, on every push.

## Limitations and Next Steps

- One site; the JPL site in ACN-Data would test generality.
- No three-phase network model, so the paper's three-phase results are not reproduced.
- Demand approximated by delivered energy may understate demand for sessions cut short by departure.
- Capacity-needed estimates use a 5 kW grid; a finer sweep near each target would sharpen them.
- Only two high-demand months, and the switch to paid charging changed both demand and the user mix, so the EDF-versus-LLF-Feasible comparison cannot fully separate the two.
- Possible extensions: an offline-optimal upper bound via linear programming, and a feasibility-first variant of EDF.

## References

- Z. J. Lee, T. Li, S. H. Low. ACN-Data: Analysis and Applications of an Open EV Charging Dataset. e-Energy 2019. [ev.caltech.edu/dataset](https://ev.caltech.edu/dataset)
- ACN-Sim: An Open-Source Simulator for Data-Driven Electric Vehicle Charging Research. [arXiv:2012.02809](https://arxiv.org/abs/2012.02809)
- Adaptive Charging Networks: A Framework for Smart Electric Vehicle Charging. [arXiv:2012.02636](https://arxiv.org/abs/2012.02636)
