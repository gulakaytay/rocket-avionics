import numpy as np
import pytest
from rocketsim.rocket import G0

from avionics.sensors import SensorConfig, mach_altitude_error, sample

PERFECT = SensorConfig(baro_noise=0.0, accel_noise=0.0, accel_bias=0.0, mach_error=0.0)


def truth_on_sensor_grid(flight, log):
    altitude = np.interp(log.times, flight.times, flight.altitudes)
    sensed = np.interp(log.times, flight.times, flight.sensed_accelerations)
    mach = np.interp(log.times, flight.times, flight.machs)
    return altitude, sensed, mach


def test_samples_at_configured_rate(flight):
    log = sample(flight, SensorConfig(rate_hz=50.0))
    assert np.allclose(np.diff(log.times), 1 / 50)
    assert log.times[-1] <= flight.flight_time


def test_perfect_sensors_read_the_truth(flight):
    log = sample(flight, PERFECT)
    altitude, sensed, _ = truth_on_sensor_grid(flight, log)
    assert np.allclose(log.baro_altitude, altitude)
    assert np.allclose(log.accel, sensed)


def test_noise_has_configured_size(flight):
    config = SensorConfig(mach_error=0.0)
    log = sample(flight, config)
    altitude, sensed, _ = truth_on_sensor_grid(flight, log)
    assert np.std(log.baro_altitude - altitude) == pytest.approx(config.baro_noise, rel=0.05)
    accel_error = log.accel - sensed
    assert np.std(accel_error) == pytest.approx(config.accel_noise, rel=0.05)
    assert np.mean(accel_error) == pytest.approx(config.accel_bias, abs=0.01)


def test_same_seed_same_noise_different_seed_different_noise(flight):
    a, b = sample(flight, SensorConfig(seed=1)), sample(flight, SensorConfig(seed=1))
    c = sample(flight, SensorConfig(seed=2))
    assert np.array_equal(a.baro_altitude, b.baro_altitude)
    assert not np.array_equal(a.baro_altitude, c.baro_altitude)


def test_mach_error_only_above_threshold():
    config = SensorConfig()
    assert mach_altitude_error(np.array([0.5]), config)[0] == pytest.approx(0.0, abs=1e-6)
    assert mach_altitude_error(np.array([0.87]), config)[0] == pytest.approx(config.mach_error, rel=0.01)


def test_baro_falsely_drops_while_still_climbing(flight):
    # Mach 0.8'in altına inerken barometre düşüş gösterir ama roket gerçekte yükseliyordur
    log = sample(flight, SensorConfig(baro_noise=0.0, accel_noise=0.0))
    _, _, mach = truth_on_sensor_grid(flight, log)
    crossing = np.argmax((mach[:-1] >= 0.8) & (mach[1:] < 0.8))
    window = slice(crossing - 10, crossing + 10)   # 0.2 s'lik pencere
    true_altitude, _, _ = truth_on_sensor_grid(flight, log)
    assert true_altitude[window.stop] > true_altitude[window.start]           # gerçek: yükseliyor
    assert log.baro_altitude[window.stop] < log.baro_altitude[window.start]   # barometre: düşüyor!


def test_accelerometer_saturates(flight):
    log = sample(flight, SensorConfig(accel_range=5 * G0))
    assert log.accel.max() == pytest.approx(5 * G0)
