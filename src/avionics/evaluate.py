"""Değerlendirme: uçuş bilgisayarının kararlarını gerçek uçuşla karşılaştırır.

Bu modül uçuş yazılımının parçası DEĞİLDİR; gerçeği görmesine izin verilen tek yer burasıdır.

Monte Carlo: her uçuşta hem sensör gürültüsü hem roketin kendisi (Cd, kütle) rastgele
değişir. Tek uçuşta başarı şans olabilir; 100 farklı uçuşta tutarlılık güvenilirliktir.
"""

import dataclasses
import warnings
from dataclasses import dataclass

import numpy as np
from rocketsim.presets import teknofest_reference
from rocketsim.rocket import Rocket
from rocketsim.simulate import FlightResult, simulate

from .apogee import naive_apogee, run_flight_computer
from .kalman import run_filter
from .sensors import SensorConfig, sample

# "Başarılı" paraşüt açılışı: tepeden sonra ve en fazla bu kadar geç
MAX_DEPLOY_DELAY = 1.0      # [s]
MAX_DEPLOY_SPEED = 10.0     # o anki gerçek hız [m/s]


@dataclass(frozen=True)
class Outcome:
    seed: int
    true_apogee_time: float
    true_apogee_altitude: float
    fc_time: float              # uçuş bilgisayarının tepe kararı [s]
    fc_reason: str
    fc_speed: float             # karar anındaki gerçek hız [m/s]
    fc_altitude_loss: float     # gerçek tepe - karar anındaki gerçek irtifa [m]
    naive_time: float
    naive_speed: float

    @property
    def fc_delay(self) -> float:
        return self.fc_time - self.true_apogee_time

    @property
    def fc_success(self) -> bool:
        return 0.0 <= self.fc_delay <= MAX_DEPLOY_DELAY and abs(self.fc_speed) <= MAX_DEPLOY_SPEED

    @property
    def naive_success(self) -> bool:
        delay = self.naive_time - self.true_apogee_time
        return 0.0 <= delay <= MAX_DEPLOY_DELAY and abs(self.naive_speed) <= MAX_DEPLOY_SPEED


def evaluate_flight(flight: FlightResult, sensor_config: SensorConfig) -> Outcome:
    """Bir uçuşu sensörlerden geçirir, uçuş bilgisayarını çalıştırır, kararları gerçekle karşılaştırır."""
    log = sample(flight, sensor_config)
    decisions = run_flight_computer(log, run_filter(log))
    naive = naive_apogee(log)

    def altitude(t):
        return float(np.interp(t, flight.times, flight.altitudes))

    def velocity(t):
        return float(np.interp(t, flight.times, flight.velocities))

    return Outcome(
        seed=sensor_config.seed,
        true_apogee_time=flight.apogee.time,
        true_apogee_altitude=flight.apogee.altitude,
        fc_time=decisions.apogee,
        fc_reason=decisions.apogee_reason,
        fc_speed=velocity(decisions.apogee),
        fc_altitude_loss=flight.apogee.altitude - altitude(decisions.apogee),
        naive_time=naive,
        naive_speed=velocity(naive),
    )


def disperse(rocket: Rocket, rng: np.random.Generator,
             cd_spread: float = 0.05, mass_spread: float = 0.02) -> Rocket:
    """Roketi üretim farklarını temsil edecek şekilde rastgele değiştirir (1σ oranları)."""
    return dataclasses.replace(
        rocket,
        cd=rocket.cd * rng.normal(1.0, cd_spread),
        dry_mass=rocket.dry_mass * rng.normal(1.0, mass_spread),
    )


def monte_carlo(runs: int = 100, seed: int = 0, dispersions: bool = True,
                progress=None) -> list[Outcome]:
    """'runs' adet farklı uçuşu değerlendirir."""
    rng = np.random.default_rng(seed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # motor dosyasındaki bilinen tekrar uyarısı
        base = teknofest_reference()

    outcomes = []
    for i in range(runs):
        rocket = disperse(base, rng) if dispersions else base
        flight = simulate(rocket)
        outcomes.append(evaluate_flight(flight, SensorConfig(seed=seed * 10_000 + i)))
        if progress:
            progress(i + 1, runs)
    return outcomes


def summarize(outcomes: list[Outcome]) -> dict[str, float]:
    delays = np.array([o.fc_delay for o in outcomes])
    losses = np.array([o.fc_altitude_loss for o in outcomes])
    naive_early = np.array([o.true_apogee_time - o.naive_time for o in outcomes])
    apogees = np.array([o.true_apogee_altitude for o in outcomes])
    return {
        "runs": len(outcomes),
        "fc_success": sum(o.fc_success for o in outcomes),
        "fc_backup_timer": sum(o.fc_reason != "hız" for o in outcomes),
        "fc_delay_median": float(np.median(delays)),
        "fc_delay_max": float(delays.max()),
        "fc_delay_min": float(delays.min()),
        "fc_loss_max": float(losses.max()),
        "naive_success": sum(o.naive_success for o in outcomes),
        "naive_early_median": float(np.median(naive_early)),
        "apogee_min": float(apogees.min()),
        "apogee_max": float(apogees.max()),
    }
