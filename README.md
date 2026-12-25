# Prosumer Community Simulator

Group project for the Smart Grids course at Politecnico di Torino. We simulate a community of 100 prosumers over 24 hourly steps. Each prosumer first balances its own energy. Whatever is left is traded bilaterally, then on a local market through an aggregator, and finally with the grid. Every transaction is recorded on a proof-of-stake blockchain, and a regulator steers the community toward one objective.

The work is split into four tasks:

| Task | Content | Files |
|---|---|---|
| A | Data and prosumer models | `src/data.py`, `src/prosumer.py`, `tests/test_task_a.py`, `docs/MODELS.md`, `notebooks/task_a_demo.ipynb` |
| B | Bilateral trading and local market | `src/bilateral.py`, `src/local_market.py`, `tests/test_task_b.py`, `notebooks/task_b_analysis.ipynb` |
| C | Proof-of-stake blockchain | `src/blockchain.py`, `tests/test_task_c.py` |
| D | Regulator, integration and reporting | `src/regulator.py`, `src/main.py`, `src/metrics.py`, `tests/test_task_d.py`, `results/` |

## How to run

## Setup (once)

You need Python 3.10 or newer. In a terminal, inside the project folder:

```
python -m venv .venv
source .venv/Scripts/activate      # Windows, Git Bash
.venv\Scripts\Activate.ps1         # Windows, PowerShell
source .venv/bin/activate          # Mac or Linux
python -m pip install -r requirements.txt
```

Use only the activate line for your system.

## How to run

```
python src/main.py             # full simulation, with and without the regulator
python src/metrics.py          # makes the plots in the results folder
python -m pytest -q            # all the tests
```

Each part can also run alone: `python src/prosumer.py`, `src/bilateral.py`, `src/local_market.py`, `src/blockchain.py` or `src/regulator.py`. The notebooks open with `jupyter notebook`.

## Task A: what was done and why

My part produces the input of the whole simulation. Every other task starts from the surplus or deficit that each prosumer has after balancing its own energy, so I needed it to be simple, reproducible and easy to call.

**Data (`data.py`).** I did not have measured data for 100 households, so I generated synthetic profiles with numpy and a fixed seed. That way everyone in the group gets the same numbers on every run.
- PV follows a half-sine between sunrise and sunset, scaled by a peak power between 2 and 6 kWp, with a daily cloud factor and some hourly noise. It is the simplest shape that still captures that production is zero at night and peaks at noon. About 70% of the members own panels and the rest are pure consumers, which gives us real buyers and sellers.
- The load is a base level plus a morning and an evening peak. This is the typical residential pattern, and it is the reason why PV and demand do not line up.
- Real retail prices follow time-of-use bands similar to the Italian F1/F2/F3, with small random changes, plus a fixed feed-in tariff. The price forecast is the average price at the same hour over the previous 7 days. Prosumers use it to make offers, and the grid charges the real price. The feed-in tariff and the real retail price give Task B its price bounds: nobody should sell to a neighbour for less than the feed-in tariff, or buy for more than the retail price.

**Prosumer model (`prosumer.py`).** Each `Prosumer` has its PV and load series, and about 30% of the PV owners also have a battery. The battery model includes capacity, power limit, charge and discharge efficiency, and a minimum state of charge. Self-balancing follows a fixed priority: PV first supplies the household's own load, then charges the battery. Any remaining demand is covered by the battery first. Whatever is left becomes the surplus to sell or the deficit to buy, never both at the same time. I chose a rule instead of an optimisation because it is transparent, fast for 100 prosumers, and easy to explain in the slides.

**Tests (`tests/test_task_a.py`).** The most important test checks the energy balance for every prosumer at every hour: PV + discharge + import = load + charge + export. The other tests check that PV is zero at night, that the battery respects its limits, that prices stay within their bounds, and that the same seed gives the same data.

**Models and demo.** `docs/MODELS.md` contains the equations for the slides. The notebook runs the models, plots the results, and lists what I observed and what it means for the other tasks. The main finding is that the community produces more than it consumes over the day, but in the wrong hours. Only about 96 kWh can be matched within the same hour, so storage matters at least as much as trading.

## Interface for the other tasks

```python
from prosumer import build_community
members, prices = build_community(n_prosumers=100, n_steps=24, seed=42)
for t in range(24):
    balances = [p.self_balance(t) for p in members]   # b.surplus, b.deficit, b.net
    lo, hi = prices["feed_in"][t], prices["retail"][t]  # price bounds for trading
```

## Task B: what was done and why

My part takes the surplus and deficit that Task A produces and turns them into transactions. The goal was a trading process that is easy to explain and that guarantees every kWh is accounted for.

**Offers (`bilateral.py`).** A prosumer with a surplus becomes a seller, and one with a deficit becomes a buyer. Prices must stay between the feed-in tariff and the retail price, because outside that range the grid is a better deal. Each prosumer has a personal parameter that places its price inside that range:
- Seller ask = feed-in + mu × (foreast − feed-in)
- Buyer bid = feed-in + phi × (forecast − feed-in)

A high `mu` is a greedy seller and a high `phi` is a buyer willing to pay more. The `Offer` and `Transaction` data classes are also defined in `bilateral.py`.

**Bilateral matching.** I did not use an optimisation. The cheapest seller is matched with the highest bidder, the trade price is the midpoint of ask and bid, and a trade only happens if bid ≥ ask. Partial fills are allowed. `match_group()` implements the rule, and `run_bilateral_market()` applies it in two stages: first among prosumers on the same bus, then within the same social circle, so trading is local first.

**Local market (`local_market.py`).** The offers left over from bilateral trading go to the aggregator. The ranking rule is the same, but the whole community is in the pool, so it can match prosumers from different circles that bilateral trading could not. This is why the local market is not redundant: every local trade in our run is cross-circle.

**Grid fallback.** Anything still unmatched is settled with the main grid by `settle_with_grid()`, exported at the feed-in price or imported at the retail price. The grid is not a peer, so grid trades use id `-1`. These are not peer-to-peer trades, so the blockchain (Task C) should only receive the bilateral and local transactions.

**Tests (`tests/test_task_b.py`).** Five checks run on the full 24 hours: energy is conserved in every hour (sold = bought, nothing disappears), all prices stay within [feed-in, retail], no prosumer trades with itself, bilateral trades only happen inside a bus or circle, and every trade price lies between the seller's ask and the buyer's bid.

**Main finding (baseline, without regulator).** Peer-to-peer trading accounts for only about 12% of the community's demand, largely because PV peaks at midday while demand peaks in the evening and at night. Trades are priced between the feed-in tariff and the retail price, so both sides gain compared with using the grid. Storage, adaptive prices or regulator incentives (Task D) are the ways to increase this share. Full numbers are in `notebooks/task_b_analysis.ipynb`.

## Interface for the other tasks

```python
from bilateral import run_bilateral_market, Transaction
from local_market import run_local_market, settle_with_grid

b_tx, rem_sellers, rem_buyers = run_bilateral_market(balances, members, retail, feed_in, t, forecast)
l_tx, rem_sellers, rem_buyers = run_local_market(rem_sellers, rem_buyers, t, retail)
g_tx = settle_with_grid(rem_sellers, rem_buyers, retail, feed_in, t)
# b_tx + l_tx are lists of Transaction(buyer_id, seller_id, qty_kWh, price, step, market_type)
```

## Task C: what was done and why

**Blocks (`blockchain.py`).** Each hour has one block with all the trades agreed in that hour. Every block stores the hash of the block before it, so changing an old trade breaks the chain and `is_valid()` finds it.

**Proof-of-stake.** There are 10 validators with different stakes. Each hour one is chosen at random, and a bigger stake means a bigger chance. The others check its block, and it is accepted if the yes votes hold more than 2/3 of their stake. An accepted block earns 1 coin. A cheater loses 20% of its stake and another validator is chosen. I chose proof-of-stake because it does not waste energy on mining.

## Task D: what was done and why

**Objective.** The regulator wants to maximize direct trading between prosumers.

**Rules (`regulator.py`).**
1. Bonus: both sides earn 0.05 EUR for each kWh traded directly. A small fee on grid energy pays for it.
2. Moving demand: thanks to the bonus, people move up to 30% of their other demand to the sunny hours (9:00 to 15:59).
3. Suspension: a seller who does not deliver cannot trade in the next hour, and is then less likely to fail again.

**Results (seed 42).** Direct trading grows from 72.5 to 119.2 kWh per day, and the community cost drops from 87 to 70 EUR. The local market drops to zero, because everyone who can agree already trades directly.

**Assumptions.** The 0.05 EUR bonus, the 30% limit and the 10% chance of not delivering are our choices, not measured data. Because of failed deliveries, the share without the regulator is slightly lower than the 12% in Task B.