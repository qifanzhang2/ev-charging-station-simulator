# EV Charging Station Simulator

[![tests](https://github.com/qifanzhang2/ev-charging-station-simulator/actions/workflows/tests.yml/badge.svg)](https://github.com/qifanzhang2/ev-charging-station-simulator/actions/workflows/tests.yml)

An event-driven simulator that replays real EV charging sessions from Caltech's [ACN-Data](https://ev.caltech.edu/dataset) to compare how charging stations should split limited grid power.

- **Reproduces** the single-phase benchmark from Caltech's [ACN-Sim paper](https://arxiv.org/abs/2012.02809) on 2,315 real sessions.
- **Saves capacity:** across 14 months, deadline-aware scheduling (EDF) needed **25.6% less grid capacity** on average than proportional sharing to fully serve 90% of drivers.
- **Finds and fixes a weakness in LLF:** it delivers as much energy as EDF but fully serves far fewer drivers, because it spends power on cars that can no longer finish. A feasibility-first fix adds **20.0 ± 1.7 pp** more fully served drivers at peak, in every month.
- **Fast:** a month of sessions replays in under 0.25 s.

![September 2018 capacity sweep](figures/capacity_sweep.png)

## Why it matters

Charging sites oversubscribe their grid connection because upgrading transformers is expensive; the Caltech garage feeds 54 chargers from a single 150 kVA transformer. When demand exceeds capacity, the site must decide which cars get power. This project asks which allocation strategy serves the most drivers, and how much grid capacity that saves.

## Results

Real sessions from September 2018 to October 2019. Grid capacity swept from 10 to 100 kW for every policy and month. A driver is "fully served" if they receive at least 99% of their requested energy.

| Policy | Grid capacity saved vs. proportional sharing (90% of drivers served) | Peak gain in drivers fully served vs. LLF |
|---|---|---|
| EDF | **25.6%** (range 16.7 to 37.5%) | — |
| LLF-Feasible | 22.0% (12.5 to 28.6%) | **+20.0 pp** (17.0 to 22.3 pp) |
| LLF | 11.8% (0 to 23.1%) | baseline |

- **Reproduction:** energy delivered vs. capacity matches the paper's Fig. 6 (left plot above); EDF and LLF nearly coincide and beat proportional sharing.
- **Hidden gap:** the paper's energy metric shows EDF and LLF as equal; counting fully served drivers reveals the gap (right plot above).
- **EDF is the safer default:** the LLF fix beats EDF only in the two high-demand months before the site started charging for electricity (by up to 5.8 pp); afterward EDF led by up to 8.2 pp at tight capacity. EDF also needs only departure times, not energy requests.
- **Robust:** relaxing "fully served" from 100% to 99% of requested energy leaves these results essentially unchanged.

![Monthly gain](figures/monthly_gain.png)

## How it works

Pluggable allocation policies (Strategy pattern) share one interface, `allocate(requests, capacity_kw, now)`. The simulator processes arrivals and departures from a priority queue and treats "a car meets its demand" as an internal event, so freed power is reallocated immediately. See [docs/DETAILS.md](docs/DETAILS.md) for the design, key decisions, modeling assumptions, and limitations.

## Run it

```bash
pip install -r requirements.txt
python -m scripts.download_acn       # needs an ACN-Data API token in scripts/secrets_local.py (gitignored)
python -m scripts.run_experiment     # 14 months x 4 policies x 19 capacities, about 2 minutes
python -m scripts.plot_results --month 2018-09
python -m scripts.summarize_monthly --split 2018-11 --before-label "Free charging" --after-label "Paid charging"
pytest
```

Register for a token at [ev.caltech.edu](https://ev.caltech.edu/dataset). Run commands from the project root.

### With Docker

The image pins Python 3.11 and the dependencies, so results do not depend on the local setup. Download the data on the host first (the token file and `data/` are excluded from the image), then mount the folders the scripts read from and write to.

```bash
docker build -t ev-sim .
docker run --rm ev-sim                                   # runs the test suite

docker run --rm \
  -v "$PWD/data:/app/data" \
  -v "$PWD/results:/app/results" \
  ev-sim python -m scripts.run_experiment                # writes results/ on the host

docker run --rm \
  -v "$PWD/results:/app/results" \
  -v "$PWD/figures:/app/figures" \
  ev-sim python -m scripts.summarize_monthly --split 2018-11 \
  --before-label "Free charging" --after-label "Paid charging"   # writes figures/ on the host
```

### Continuous integration

Every push runs the test suite on Python 3.10, 3.11, and 3.12, and builds the Docker image and runs the tests inside it, using GitHub Actions.
