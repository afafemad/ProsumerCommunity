"""Task D - Plots for the slies."""

import os
import matplotlib.pyplot as plt
import numpy as np

from main import run_simulation
from regulator import Regulator

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#8a8984"
RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")

def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(RESULTS, name), dpi=200)
    print("Saved results/" + name)

def new_plot(title, xlabel, ylabel):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    return fig, ax

def plot_direct_trades(without, with_rules):
    fig, ax = new_plot("The regulator increases direct trading", "Hour of the day", "Direct trades (kWh)")
    ax.bar(without.hour - 0.2, without.direct, width=0.36, color=GREY, label="No regulator")
    ax.bar(with_rules.hour + 0.2, with_rules.direct, width=0.36, color=BLUE, label="With regulator")
    ax.set_xlim(6.5, 17.5)
    ax.set_xticks(range(7, 18))
    ax.legend(frameon=False)
    save(fig, "direct_trades.png")

def plot_demand(without, with_rules):
    fig, ax = new_plot("Demand moves to the sunny hours", "Hour of the day", "Energy (kWh)")
    ax.fill_between(without.hour, without.pv, color=ORANGE, alpha=0.2, label="Solar production")
    ax.plot(without.hour, without.demand, color=GREY, lw=2, label="Demand, no regulator")
    ax.plot(with_rules.hour, with_rules.demand, color=BLUE, lw=2, label="Demand, with regulator")
    ax.set_xticks(range(0, 24, 2))
    ax.legend(frameon=False)
    save(fig, "demand_shift.png")

def plot_bonus(bonuses=(0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08), n_communities=20):
    """Average direct trading for each bonus, over several random communities."""
    average = []
    for bonus in bonuses:
        totals = [run_simulation(Regulator(bonus=bonus, seed=seed), seed=seed)[0].direct.sum()
                  for seed in range(n_communities)]
        average.append(np.mean(totals))
    fig, ax = new_plot("A bigger bonus means more direct trading, up to 0.05 EUR/kWh",
                       "Bonus (EUR/kWh)", "Direct trades (kWh per day)")
    ax.plot(bonuses, average, color=BLUE, lw=2, marker="o", ms=7)
    ax.set_ylim(0, max(average) * 1.15)
    save(fig, "bonus_effect.png")
    return average


if __name__ == "__main__":
    os.makedirs(RESULTS, exist_ok=True)
    without, _ = run_simulation(Regulator(bonus=0, max_shift=0, suspend=False))
    with_rules, _ = run_simulation(Regulator())
    plot_direct_trades(without, with_rules)
    plot_demand(without, with_rules)
    average = plot_bonus()
    print("Average direct trades per bonus:", [round(float(a), 1) for a in average])