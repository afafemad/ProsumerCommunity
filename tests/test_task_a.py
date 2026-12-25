import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import numpy as np
from prosumer import Battery, Prosumer, build_community
from data import pv_profile, load_profile, price_forecast, generate_community_data, simulate_retail_prices

def test_pv_zero_at_night_and_nonneg():
    pv = pv_profile(24, rng=np.random.default_rng(0))
    assert (pv >= 0).all() and pv[:7].sum() == 0 and pv[18:].sum() == 0 and pv[12] > 0


def test_load_daily_energy_close():
    ld = load_profile(24, daily_kwh=10, rng=np.random.default_rng(0))
    assert abs(ld.sum() - 10) < 1.5 and (ld > 0).all()


def test_price_bounds():
    p = price_forecast(48)
    assert (p["feed_in"] < p["retail"]).all() and len(p["retail"]) == 48

def test_price_forecast_is_average_of_past_week():
    past = simulate_retail_prices(8, rng=np.random.default_rng(1))[:7]
    p = price_forecast(24, seed=1)
    assert np.allclose(p["forecast"], past.mean(axis=0))


def test_price_forecast_is_close_but_not_perfect():
    p = price_forecast(24)
    error = np.abs(p["forecast"] - p["retail"]) / p["retail"]
    assert 0 < error.mean() < 0.15
    
def test_community_shapes_reproducible():
    a = generate_community_data(100, 24, seed=1)
    b = generate_community_data(100, 24, seed=1)
    assert a[0].shape == (100, 24) and np.array_equal(a[1], b[1])


def test_battery_limits():
    b = Battery(capacity=10, p_max=3, soc=0.95)
    assert b.charge(5) <= 3 and b.soc <= 1.0 + 1e-9
    b.soc = 0.12
    b.discharge(5)
    assert b.soc >= b.soc_min - 1e-9


def test_surplus_deficit_exclusive_and_energy_balance():
    members, _ = build_community(100, 24, seed=3)
    for p in members:
        for t in range(24):
            b = p.self_balance(t)
            assert b.surplus >= 0 and b.deficit >= 0 and min(b.surplus, b.deficit) == 0
            # pv + discharge + import = load + charge + export
            assert abs(b.pv + b.battery_discharge + b.deficit
                       - b.load - b.battery_charge - b.surplus) < 1e-9


def test_battery_reduces_deficit():
    pv, load = np.zeros(3), np.ones(3)
    a = Prosumer(0, pv, load).self_balance(0)
    b = Prosumer(1, pv, load, Battery()).self_balance(0)
    assert b.deficit < a.deficit


def test_bus_circle_attitude():
    members, _ = build_community(100, 24, seed=5, n_buses=33, n_circles=5)
    assert all(2 <= p.bus <= 33 and 0 <= p.circle < 5 for p in members)
    assert all(0 <= p.mu <= 1 and 0 <= p.phi <= 1 for p in members)
    assert len({p.circle for p in members}) == 5


def test_course_sign_convention():
    b = Prosumer(0, np.array([0.0]), np.array([2.0])).self_balance(0)
    assert b.power == 2.0 == -b.net   # P = Pc - Pg - Ps > 0 means withdrawal
