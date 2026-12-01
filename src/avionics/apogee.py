"""Uçuş bilgisayarının karar mantığı: paraşütler ne zaman açılır?

Durum makinesi (yalnızca sensörleri ve Kalman tahminlerini görür):

    RAMPADA ──(hissedilen ivme > 3 g, 0.05 s boyunca)──► MOTOR YANIYOR
    MOTOR YANIYOR ──(hissedilen ivme < 0: itki bitti, roket frenleniyor)──► SÜZÜLÜYOR
    SÜZÜLÜYOR ──(tahmini hız < 0, 0.1 s boyunca, Mach kilidi altında)──► TEPE NOKTASI
              └─(yedek zamanlayıcı: kalkıştan 30 s sonra)───────────────► TEPE NOKTASI
    TEPE NOKTASI ──(tahmini irtifa < 500 m, 0.1 s boyunca)──► ANA PARAŞÜT

Güvenlik: motor yanarken tepe noktası kontrolü hiç yapılmaz; ana paraşüt tepe
noktasından önce açılamaz. Tek bir okumaya değil, ardışık okumalara güvenilir.
"""

from dataclasses import dataclass, field
from enum import Enum

import numpy as np
from rocketsim.rocket import G0

from .kalman import FilterResult
from .sensors import SensorLog


class State(Enum):
    PAD = "rampada"
    BOOST = "motor yanıyor"
    COAST = "süzülüyor"
    DROGUE = "sürüklenme paraşütü"
    MAIN = "ana paraşüt"


@dataclass(frozen=True)
class ApogeeConfig:
    liftoff_accel: float = 3 * G0     # bu hissedilen ivmenin üstü kalkış sayılır [m/s²]
    liftoff_samples: int = 5          # ...bu kadar ardışık okuma boyunca (0.05 s)
    burnout_samples: int = 5          # hissedilen ivme < 0, bu kadar ardışık okuma
    descent_samples: int = 10         # tahmini hız < 0, bu kadar ardışık okuma (0.1 s)
    mach_lockout_speed: float = 220.0 # tahmini hız bunun üstündeyse paraşüt açma [m/s]
    backup_timer: float = 30.0        # kalkıştan bu kadar sonra hâlâ karar yoksa yine de aç [s]
    main_altitude: float = 500.0      # ana paraşüt irtifası [m]
    main_samples: int = 10


@dataclass
class FlightDecisions:
    """Uçuş bilgisayarının verdiği kararların zamanları [s]."""
    liftoff: float | None = None
    burnout: float | None = None
    apogee: float | None = None
    apogee_reason: str | None = None   # "hız" ya da "yedek zamanlayıcı"
    main: float | None = None
    states: list[State] = field(default_factory=list, repr=False)


class ApogeeDetector:
    """Her sensör okumasında bir kez çağrılan durum makinesi."""

    def __init__(self, config: ApogeeConfig = ApogeeConfig()):
        self.config = config
        self.state = State.PAD
        self.counter = 0  # koşulun kaç ardışık okumadır sağlandığı
        self.decisions = FlightDecisions()

    def _held(self, condition: bool, samples: int) -> bool:
        """Koşul 'samples' ardışık okuma boyunca sağlandı mı?"""
        self.counter = self.counter + 1 if condition else 0
        return self.counter >= samples

    def _go(self, new_state: State) -> None:
        self.state, self.counter = new_state, 0

    def step(self, t: float, accel: float, est_altitude: float, est_velocity: float) -> State:
        c, d = self.config, self.decisions

        if self.state is State.PAD:
            if self._held(accel > c.liftoff_accel, c.liftoff_samples):
                d.liftoff = t
                self._go(State.BOOST)

        elif self.state is State.BOOST:
            if self._held(accel < 0.0, c.burnout_samples):
                d.burnout = t
                self._go(State.COAST)

        elif self.state is State.COAST:
            descending = est_velocity < 0.0 and abs(est_velocity) < c.mach_lockout_speed
            if self._held(descending, c.descent_samples):
                d.apogee, d.apogee_reason = t, "hız"
                self._go(State.DROGUE)
            elif t - d.liftoff >= c.backup_timer:
                d.apogee, d.apogee_reason = t, "yedek zamanlayıcı"
                self._go(State.DROGUE)

        elif self.state is State.DROGUE:
            if self._held(est_altitude < c.main_altitude, c.main_samples):
                d.main = t
                self._go(State.MAIN)

        # Yanma sırasında da yedek zamanlayıcı geçerli (ivmeölçer arızasına karşı)
        if self.state is State.BOOST and d.liftoff is not None and t - d.liftoff >= c.backup_timer:
            d.apogee, d.apogee_reason = t, "yedek zamanlayıcı"
            self._go(State.DROGUE)

        d.states.append(self.state)
        return self.state


def run_flight_computer(log: SensorLog, est: FilterResult,
                        config: ApogeeConfig = ApogeeConfig()) -> FlightDecisions:
    """Sensör kaydı ve Kalman tahminleri üzerinden kararları üretir."""
    detector = ApogeeDetector(config)
    for t, a, h, v in zip(log.times, log.accel, est.altitude, est.velocity):
        detector.step(t, a, h, v)
    return detector.decisions


def naive_apogee(log: SensorLog, config: ApogeeConfig = ApogeeConfig()) -> float | None:
    """Karşılaştırma için en basit algoritma: kalkıştan sonra barometre bir öncekinden düşükse 'tepe'.

    Kalkışı uçuş bilgisayarıyla aynı şekilde tespit eder; fark yalnızca tepe kararındadır.
    """
    streak, launched = 0, False
    for i in range(1, len(log.times)):
        if not launched:
            streak = streak + 1 if log.accel[i] > config.liftoff_accel else 0
            launched = streak >= config.liftoff_samples
        elif log.baro_altitude[i] < log.baro_altitude[i - 1]:
            return float(log.times[i])
    return None
