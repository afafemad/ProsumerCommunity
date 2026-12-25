import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

from bilateral import Transaction
from main import run_simulation
from prosumer import build_community
from regulator import Regulator


def _no_regulator():
    return Regulator(bonus=0, max_shift=0, suspend=False)


def test_moving_demand_keeps_the_total():
    members, _ = build_community()
    before = [p.load.sum() for p in members]
    Regulator().move_demand(members)
    after = [p.load.sum() for p in members]
    assert all(abs(a - b) < 1e-9 for a, b in zip(after, before))


def test_seller_who_fails_is_suspended_for_one_hour():
    regulator = Regulator(fail_prob=1)
    delivered, failed = regulator.check_delivery([Transaction(1, 2, 1.5, 0.15, 10)])
    assert delivered == [] and len(failed) == 1
    assert regulator.suspended == {2}
    regulator.check_delivery([])    # next hour: seller 2 could not trade
    assert regulator.suspended == set()


def test_suspended_prosumers_cannot_trade():
    members, _ = build_community()
    regulator = Regulator()
    regulator.suspended = {5}
    allowed, blocked = regulator.split_suspended([p.self_balance(0) for p in members])
    assert len(allowed) == 99 and [b.prosumer_id for b in blocked] == [5]


def test_energy_is_balanced_every_hour():
    for regulator in (_no_regulator(), Regulator()):
        r, _ = run_simulation(regulator)
        assert len(r) == 24
        assert ((r.direct + r.local + r.imported - r.deficit).abs() < 1e-6).all()


def test_blockchain_is_valid_after_a_full_day():
    _, blockchain = run_simulation(Regulator())
    assert len(blockchain.chain) == 25 and blockchain.is_valid()


def test_regulator_increases_direct_trading():
    for seed in range(5):
        without, _ = run_simulation(_no_regulator(), seed=seed)
        with_rules, _ = run_simulation(Regulator(), seed=seed)
        assert with_rules.direct.sum() > without.direct.sum()