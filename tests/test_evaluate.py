import numpy as np
import pytest

from avionics.evaluate import disperse, evaluate_flight, monte_carlo, summarize
from avionics.sensors import SensorConfig


def test_single_flight_outcome(flight):
    o = evaluate_flight(flight, SensorConfig(seed=42))
    assert o.fc_success
    assert not o.naive_success
    assert o.fc_altitude_loss < 2.0


def test_dispersion_changes_rocket_slightly(flight):
    rng = np.random.default_rng(0)
    base = flight.rocket
    rockets = [disperse(base, rng) for _ in range(200)]
    cds = np.array([r.cd for r in rockets])
    assert np.std(cds) / base.cd == pytest.approx(0.05, rel=0.2)
    assert all(r.motor is base.motor for r in rockets)  # motor değişmiyor


def test_small_monte_carlo_all_successful():
    outcomes = monte_carlo(runs=5, seed=1)
    s = summarize(outcomes)
    assert s["fc_success"] == 5
    assert s["naive_success"] == 0
    assert s["apogee_max"] > s["apogee_min"]   # dağılım sayesinde her uçuş farklı
