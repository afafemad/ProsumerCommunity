"""Task A - input data: PV generation, load profiles and price forecast.

All profiles are hourly (1 step = 1 h, energy in kWh per step) and synthetic,
generated from simple parametric models + random noise (numpy only).
"""
import numpy as np

# Default tariff assumptions (EUR/kWh), editable from config.py
RETAIL_F1, RETAIL_F2, RETAIL_F3 = 0.30, 0.26, 0.22   # ARERA-like time-of-use bands
FEED_IN = 0.08                                         # price paid by grid for exports
HISTORY_DAYS = 7 # past days used by the price forecast


def pv_profile(n_steps=24, peak_kw=3.0, sunrise=7, sunset=17, rng=None, cloudiness=0.3):
    """PV energy per hour [kWh]: P(h) = P_peak * sin(pi*(h-sunrise)/(sunset-sunrise)) * (1 - c_d).

    c_d is a daily cloud factor drawn in [0, cloudiness]; small hourly noise is added.
    """
    rng = rng or np.random.default_rng()
    h = np.arange(n_steps) % 24
    shape = np.clip(np.sin(np.pi * (h - sunrise) / (sunset - sunrise)), 0, None)
    shape[(h < sunrise) | (h > sunset)] = 0.0
    n_days = int(np.ceil(n_steps / 24))
    cloud = np.repeat(rng.uniform(0, cloudiness, n_days), 24)[:n_steps]
    noise = rng.normal(1.0, 0.05, n_steps)
    return np.clip(peak_kw * shape * (1 - cloud) * noise, 0, None)


def load_profile(n_steps=24, daily_kwh=10.0, rng=None):
    """Household load per hour [kWh]: base + morning/evening Gaussian peaks,
    scaled so each day sums to daily_kwh, then multiplied by noise N(1, 0.1)."""
    rng = rng or np.random.default_rng()
    h = np.arange(24)
    shape = 0.3 + 0.8 * np.exp(-((h - 8) ** 2) / 4) + 1.2 * np.exp(-((h - 20) ** 2) / 6)
    shape = shape / shape.sum() * daily_kwh
    prof = np.tile(shape, int(np.ceil(n_steps / 24)))[:n_steps]
    return np.clip(prof * rng.normal(1.0, 0.1, n_steps), 0.05, None)


def daily_tariff():
    """Average retail price for each hour of the day [EUR/kWh]."""
    h = np.arange(24)
    return np.where((h >= 8) & (h < 19), RETAIL_F1, np.where((h == 7) | ((h >= 19) & (h < 23)), RETAIL_F2, RETAIL_F3)).astype(float)

def simulate_retail_prices(n_days, feed_in=FEED_IN, rng=None):
    """Made-up real prices, one row per day and one column per hour."""
    rng = rng or np.random.default_rng()
    day = rng.normal(1.0, 0.05, (n_days, 1))
    hour = rng.normal(1.0, 0.05, (n_days, 24))
    return np.maximum(daily_tariff() * day * hour, feed_in + 0.01)

def price_forecast(n_steps=24, feed_in=FEED_IN, seed=42):
    """Real price, forecast price and feed-in price for each step.
    The forecast is the average of the same hour over the previous 7 days."""
    n_days = int(np.ceil(n_steps / 24))
    prices = simulate_retail_prices(HISTORY_DAYS + n_days, feed_in, np.random.default_rng(seed))
    forecast = np.array([prices[d:d + HISTORY_DAYS].mean(axis=0) for d in range(n_days)])
    return {"retail": prices[HISTORY_DAYS:].ravel()[:n_steps], "forecast":forecast.ravel()[:n_steps], "feed_in": np.full(n_steps, feed_in)}


def generate_community_data(n_prosumers=100, n_steps=24, pv_share=0.7, seed=42):
    """Arrays for the whole community: pv (n, T), load (n, T), prices dict.
    Only a pv_share fraction of members own PV (the rest are pure consumers)."""
    rng = np.random.default_rng(seed)
    pv = np.zeros((n_prosumers, n_steps))
    load = np.zeros((n_prosumers, n_steps))
    for i in range(n_prosumers):
        load[i] = load_profile(n_steps, rng.uniform(6, 14), rng)
        if rng.random() < pv_share:
            pv[i] = pv_profile(n_steps, rng.uniform(2, 6), rng=rng)
    return pv, load, price_forecast(n_steps, seed=seed + 3)