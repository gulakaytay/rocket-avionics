import ast
from pathlib import Path

import numpy as np
import pytest
from rocketsim.rocket import G0

import avionics.kalman as kalman_module
from avionics.kalman import KalmanConfig, run_filter
from avionics.sensors import SensorConfig, SensorLog, sample


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


@pytest.fixture(scope="module")
def setup(flight):
    config = SensorConfig()
    log = sample(flight, config)
    truth_alt = np.interp(log.times, flight.times, flight.altitudes)
    truth_vel = np.interp(log.times, flight.times, flight.velocities)
    return config, log, run_filter(log), truth_alt, truth_vel


def test_flight_software_never_imports_the_truth():
    # Mimari kural: Kalman modülü simülatörün gerçek uçuş sonucuna erişemez
    tree = ast.parse(Path(kalman_module.__file__).read_text(encoding="utf-8"))
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert "rocketsim.simulate" not in imported


def test_learns_accelerometer_bias_while_sitting_still():
    # Rampada 30 s bekleyen roket: gerçek irtifa 0, ivmeölçer +g + kayma okur
    rng = np.random.default_rng(0)
    n, bias = 3000, 0.3
    log = SensorLog(
        times=np.arange(n) / 100,
        baro_altitude=rng.normal(0, 1.5, n),
        accel=G0 + bias + rng.normal(0, 0.05 * G0, n),
        rate_hz=100.0,
    )
    est = run_filter(log)
    assert est.bias[-1] == pytest.approx(bias, abs=0.03)
    assert abs(est.altitude[-1]) < 1.0
    assert abs(est.velocity[-1]) < 0.2


def test_filter_is_much_better_than_raw_barometer(setup):
    config, log, est, truth_alt, _ = setup
    assert rms(est.altitude - truth_alt) < config.baro_noise / 2
    assert rms(est.altitude - truth_alt) < rms(log.baro_altitude - truth_alt) / 5


def test_estimates_velocity_without_any_speed_sensor(setup):
    *_, est, _, truth_vel = setup
    assert rms(est.velocity - truth_vel) < 1.0
    assert np.abs(est.velocity - truth_vel).max() < 5.0


def test_estimates_accelerometer_bias(setup):
    config, _, est, _, _ = setup
    assert est.bias[-1] == pytest.approx(config.accel_bias, rel=0.05)


def test_no_false_descent_before_apogee(setup, flight):
    _, log, est, _, _ = setup
    climbing = (log.times > 0.5) & (log.times < flight.apogee.time - 0.5)
    assert (est.velocity[climbing] > 0).all()


def test_mach_gate_ignores_barometer_only_when_fast(setup):
    _, _, est, _, truth_vel = setup
    gated = ~est.baro_used
    assert gated.sum() > 0
    assert (np.abs(truth_vel[gated]) > 200).all()


def test_uncertainty_grows_while_barometer_is_ignored(setup):
    _, _, est, _, _ = setup
    gated = np.flatnonzero(~est.baro_used)
    before, during = est.altitude_std[gated[0] - 1], est.altitude_std[gated[-1]]
    assert during > 2 * before


def test_without_mach_gate_velocity_estimate_is_corrupted(setup):
    _, log, gated_est, _, truth_vel = setup
    ungated = run_filter(log, KalmanConfig(mach_gate_speed=np.inf))
    near_mach = (log.times > 4.5) & (log.times < 6.5)
    assert np.abs(ungated.velocity - truth_vel)[near_mach].max() > 20
    assert np.abs(gated_est.velocity - truth_vel)[near_mach].max() < 5


def test_filter_is_consistent_about_its_own_uncertainty(flight):
    # Filtre kendi belirsizliğini doğru biliyorsa hata zamanın yalnızca ~%5'inde ±2σ dışına çıkar.
    # (Önceki okumayı tek başına kullanan sürüm kalkışta kaymayı yanlış öğreniyor ve Mach kilidi
    # sırasında bandın çok dışına çıkıyordu.)
    for seed in range(5):
        log = sample(flight, SensorConfig(seed=seed))
        est = run_filter(log)
        truth = np.interp(log.times, flight.times, flight.velocities)
        outside = np.abs(est.velocity - truth) > 2 * est.velocity_std
        assert outside.mean() < 0.10, f"tohum {seed}"
