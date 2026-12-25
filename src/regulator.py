"""Task D - Regulator: rules that push the community toward direct trading."""
import numpy as np

SUNNY_HOURS = range(9, 16) # 09:00 to 15:59, when there is solar energy to share
FULL_BONUS = 0.05 # bonus (EUR/kWh) at which people move as much demand as they can

class Regulator:
    def __init__(self, bonus=0.05, max_shift=0.30, suspend=True, fail_prob=0.10, seed=42):
        self.bonus = bonus # EUR per kWh, paid to both sides of a direct trade
        self.max_shift = max_shift # largest share of evening/nigh demand that can move
        self.suspend = suspend # is the punishment active?
        self.fail_prob = fail_prob # chance that a seller does not deliver
        self.rng = np.random.default_rng(seed)
        self.suspended = set() # who cannot trade in the current hour
        self.times_suspended = {} # prosumer id -> number of suspensiosn

    def move_demand(self, members): # runs once before the day starts
        """Rule 2: people move part of their demand to sunny hours to earn the bonus."""
        for p in members:
            sunny = np.isin(np.arange(len(p.load)) % 24, SUNNY_HOURS)
            share = self.max_shift * p.mu * min(1, self.bonus / FULL_BONUS) # mu is "cares about money"
            moved = p.load[~sunny] * share 
            p.load[~sunny] -= moved
            p.load[sunny] += moved.sum() / sunny.sum()


    def split_suspended(self, balances): # runs before trading. Suspended people skip both markets and deal only with the grid
        """Rule 3: separate who can trade in this hour from who is suspended."""
        allowed = [b for b in balances if b.prosumer_id not in self.suspended]
        blocked = [b for b in balances if b.prosumer_id in self.suspended]
        return allowed, blocked 

    def check_delivery(self, trades): # runs after trading. It decides who failed and suspends them for the next hour.
        """Rule 3: some sellers don't deliver. They are suspended for the next hour."""
        failed_sellers = set()
        for seller in sorted({tx.seller_id for tx in trades}):
            # every past suspension halves the chance of failing again
            chance = self.fail_prob / 2 ** self.times_suspended.get(seller, 0)
            if self.rng.random() < chance:
                failed_sellers.add(seller)

        self.suspended = failed_sellers if self.suspend else set()
        for seller in self.suspended:
            self.times_suspended[seller] = self.times_suspended.get(seller, 0) + 1

        delivered = [tx for tx in trades if tx.seller_id not in failed_sellers]
        failed = [tx for tx in trades if tx.seller_id in failed_sellers]
        return delivered, failed 


if __name__=="__main__":
    from prosumer import build_community
    members, _ = build_community()
    before = sum(p.load for p in members)
    Regulator().move_demand(members)
    after = sum(p.load for p in members)

    print(f"Demand in sunny hours: {before[9:16].sum():.0f} -> {after[9:16].sum():.0f} kWh")
    print(f"Demand in other hours: {before.sum() - before[9:16].sum():.0f} -> {after.sum() - after[9:16].sum():.0f} kWh")
    print(f"Total demand: {before.sum():.0f} -> {after.sum():.0f} kWh")

