"""Task D - Runs the full simulation, with and without the regulator."""
import pandas as pd

from prosumer import build_community
from bilateral import Transaction, generate_offers, run_bilateral_market
from local_market import run_local_market, settle_with_grid
from blockchain import Blockchain
from regulator import Regulator

def energy(trades):
    return sum(tx.qty_kWh for tx in trades)

def run_simulation(regulator, n_prosumers=100, n_steps=24, seed=42):
    """Simulate the community. Returns one row of results per hour, and the blockchain."""
    members, prices = build_community(n_prosumers, n_steps, seed=seed)
    regulator.move_demand(members)
    blockchain = Blockchain(seed=seed)
    rows = []

    for t in range(n_steps):
        retail, feed_in, forecast = prices["retail"][t], prices["feed_in"][t], prices["forecast"][t]

        # 1. self-balancing
        balances = [p.self_balance(t) for p in members]
        allowed, blocked = regulator.split_suspended(balances)

        # 2. direct trading, then 3. local market
        direct, sellers, buyers = run_bilateral_market(allowed, members, retail, feed_in, t, forecast, regulator.bonus)
        local, sellers, buyers = run_local_market(sellers, buyers, t, retail)

        # 4. every agreed trade goes on the blockchain
        blockchain.add_block(direct + local, t)

        # 5. the regulator checks who delivered
        delivered, failed = regulator.check_delivery(direct + local)

        # 6. the grid covers what is left, the suspended prosumers and the failed trades
        blocked_sellers, blocked_buyers = generate_offers(blocked, members, forecast, feed_in)
        grid = settle_with_grid(sellers + blocked_sellers, buyers + blocked_buyers, retail, feed_in, t)

        for tx in failed:
            grid.append(Transaction(-1, tx.seller_id, tx.qty_kWh, feed_in, t, "grid"))
            grid.append(Transaction(tx.buyer_id, -1, tx.qty_kWh, retail, t, "grid"))

        # 7. save the results of this hour
        exported = energy(tx for tx in grid if tx.buyer_id == -1)
        imported = energy(tx for tx in grid if tx.seller_id == -1)
        rows.append({
            "hour": t,
            "pv": sum(b.pv for b in balances),
            "demand": sum(b.load for b in balances),
            "deficit": sum(b.deficit for b in balances),
            "direct": energy(tx for tx in delivered if tx.market_type == "bilateral"),
            "local": energy(tx for tx in delivered if tx.market_type == "local"),
            "failed": energy(failed),
            "imported": imported,
            "exported": exported,
            "cost": imported * retail - exported * feed_in,
            "suspended": len(regulator.suspended)
            })
    return pd.DataFrame(rows), blockchain

def summarize(results, blockchain, regulator):
    """The main numbers of the day."""
    total = results.sum()
    bonus_paid = 2 * regulator.bonus * total.direct
    return {
        "Direct trades (kWh)": total.direct,
        "Local market (kWh)": total.local,
        "Direct share of deficit (%)": 100 * total.direct / total.deficit,
        "Solar energy used locally (%)": 100 * (1 - total.exported / total.pv),
        "Failed trades (kWh)": total.failed,
        "Suspensions": total.suspended,
        "Community cost (EUR)": total.cost,
        "Bonus paid (EUR)": bonus_paid,
        "Grid fee to pay for it (EUR/kWh)": bonus_paid / (total.imported + total.exported),
        "Trades on the blockchain": sum(len(b.transactions) for b in blockchain.chain),
        "Blockchain valid": blockchain.is_valid(),
    }


if __name__ == "__main__":
    scenarios = {
        "No regulator": Regulator(bonus=0, max_shift=0, suspend=False),
        "With regulator": Regulator(),
    }
    table = {}
    for name, regulator in scenarios.items():
        results, blockchain = run_simulation(regulator)
        table[name] = summarize(results, blockchain, regulator)

    print(pd.DataFrame(table).to_string(float_format=lambda x: f"{x:.3f}"))