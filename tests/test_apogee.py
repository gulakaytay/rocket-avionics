import numpy as np
import pytest
from rocketsim.rocket import G0

from avionics.apogee import ApogeeConfig, ApogeeDetector, State, naive_apogee, run_flight_computer
from avionics.kalman import run_filter
from avionics.sensors import SensorConfig, sample


@pytest.fixture(scope="module")
def run(flight):
    log = sample(flight)
    est = run_filter(log)
    return log, est, run_flight_computer(log, est)


def true_altitude(flight, t):
    return np.interp(t, flight.times, flight.altitudes)


def true_velocity(flight, t):
    return np.interp(t, flight.times, flight.velocities)


def test_states_progress_in_order(run):
    *_, d = run
    order = [State.PAD, State.BOOST, State.COAST, State.DROGUE, State.MAIN]
    seen = list(dict.fromkeys(d.states))
    assert seen == order


def test_detects_liftoff_quickly(run, flight):
    *_, d = run
    assert flight.events["liftoff"].time <= d.liftoff < 0.2


def test_detects_end_of_thrust(run, flight):
    *_, d = run
    # Hissedilen ivme, itki sürüklemenin altına inince (en yüksek hız anı) negatife döner
    t_max_speed = flight.times[flight.velocities.argmax()]
    assert d.burnout == pytest.approx(t_max_speed, abs=0.3)


def test_apogee_detected_just_after_true_apogee(run, flight):
    *_, d = run
    assert d.apogee_reason == "hız"
    assert 0.0 < d.apogee - flight.apogee.time < 0.5
    assert flight.apogee.altitude - true_altitude(flight, d.apogee) < 2.0
    assert abs(true_velocity(flight, d.apogee)) < 5.0


def test_main_deploys_near_500_m(run, flight):
    *_, d = run
    assert true_altitude(flight, d.main) == pytest.approx(500, abs=10)


def test_naive_algorithm_deploys_dangerously_early(run, flight):
    log, *_ = run
    t = naive_apogee(log)
    assert t < 2.0                         # gerçek tepe ~23.6 s'de
    assert true_velocity(flight, t) > 0    # roket hâlâ yükselirken (gürültü yüzünden)


def test_no_drogue_during_boost_even_if_velocity_looks_negative():
    # İvmeölçer motor yanıyor diyor, Kalman (hatalı olarak) düşüyoruz diyor: açmamalı
    det = ApogeeDetector()
    for i in range(10):
        det.step(i * 0.01, accel=10 * G0, est_altitude=0, est_velocity=0)
    for i in range(10, 200):
        state = det.step(i * 0.01, accel=8 * G0, est_altitude=100, est_velocity=-50)
    assert state is State.BOOST
    assert det.decisions.apogee is None


def test_no_drogue_above_mach_lockout_speed():
    det = ApogeeDetector()
    det.state, det.decisions.liftoff = State.COAST, 0.0
    for i in range(50):
        state = det.step(5 + i * 0.01, accel=-2 * G0, est_altitude=1000, est_velocity=-250)
    assert state is State.COAST


def test_backup_timer_fires_if_velocity_estimate_is_broken(flight):
    # Kalman'ın hız tahmini bozuk (hep pozitif): yedek zamanlayıcı devreye girmeli
    log = sample(flight)
    est = run_filter(log)
    broken = type(est)(**{**est.__dict__, "velocity": np.abs(est.velocity) + 10})
    d = run_flight_computer(log, broken, ApogeeConfig(backup_timer=30.0))
    assert d.apogee_reason == "yedek zamanlayıcı"
    assert d.apogee == pytest.approx(d.liftoff + 30.0, abs=0.011)


def test_robust_across_noise_seeds(flight):
    # 10 farklı gürültü tohumu: her uçuşta tepe kararı gerçek tepeden sonra ve 0.5 s içinde
    for seed in range(10):
        log = sample(flight, SensorConfig(seed=seed))
        d = run_flight_computer(log, run_filter(log))
        assert 0.0 < d.apogee - flight.apogee.time < 0.5, f"tohum {seed}"
