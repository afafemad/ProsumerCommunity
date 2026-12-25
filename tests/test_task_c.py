import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

from bilateral import Transaction
from blockchain import Blockchain


def _trades(hour):
    return [Transaction(1, 2, 1.5, 0.15, hour), Transaction(3, 4, 0.5, 0.20, hour)]


def _run_24_hours(cheat_prob):
    bc = Blockchain(cheat_prob=cheat_prob)
    for hour in range(24):
        bc.add_block(_trades(hour), hour)
    return bc


def test_at_least_10_validators():
    assert len(Blockchain().validators) >= 10


def test_every_trade_is_on_the_chain_even_with_cheaters():
    bc = _run_24_hours(cheat_prob=0.5)
    assert sum(v.times_slashed for v in bc.validators) > 0
    for hour in range(24):
        assert bc.chain[hour + 1].transactions == _trades(hour)
    assert bc.is_valid()


def test_changing_an_old_trade_is_detected():
    bc = _run_24_hours(cheat_prob=0)
    assert bc.is_valid()
    bc.chain[5].transactions[0].qty_kWh = 100
    assert not bc.is_valid()


def test_recomputing_the_hash_does_not_hide_the_change():
    bc = _run_24_hours(cheat_prob=0)
    bc.chain[5].transactions[0].qty_kWh = 100
    bc.chain[5].hash = bc.chain[5].compute_hash()
    assert not bc.is_valid()    # block 6 still points to the old hash


def test_honest_validators_earn_and_are_never_slashed():
    bc = Blockchain(cheat_prob=0)
    before = sum(v.stake for v in bc.validators)
    for hour in range(24):
        bc.add_block(_trades(hour), hour)
    after = sum(v.stake for v in bc.validators)
    assert abs(after - before - 24 * bc.reward) < 1e-9
    assert all(v.times_slashed == 0 for v in bc.validators)


def test_cheating_block_is_rejected():
    bc = Blockchain(cheat_prob=1)
    block = bc.propose_block(_trades(0), 0, bc.validators[0])
    assert not bc.is_approved(block, _trades(0))


def test_bigger_stake_is_chosen_more_often():
    bc = Blockchain()
    for v in bc.validators:
        v.stake = 10
    bc.validators[0].stake = 90    # half of the total stake (90 of 180)
    picks = [bc.choose_validator().id for _ in range(2000)]
    assert 0.45 < picks.count(0) / 2000 < 0.55