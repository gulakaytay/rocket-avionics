"""Sahte sensörler: simülatörün gerçek uçuşundan, rokette okunacak değerleri üretir.

Gerçek uçuş (rocketsim.FlightResult) -> SensorLog (yalnızca sensör okumaları)

Barometre: irtifa [m], fırlatma noktasına göre (uçuş bilgisayarı rampada sıfırlar)
    - beyaz gürültü (her okuma bağımsız, ortalaması 0)
    - Mach etkisi: ses hızına yaklaşınca roketin etrafındaki basınç bozulur.
      Burada BASİT bir senaryo modeliyle temsil ediliyor: Mach 0.8 üstünde okuma
      ~80 m yüksek. Roket yavaşlayıp Mach 0.8'in altına inince okuma aniden düşer
      ve roket hâlâ yükselirken "irtifa azalıyor" gibi görünür. Gerçek fiziğin
      birebir modeli değil, kötü durumu temsil eden bir test senaryosudur.

İvmeölçer: hissedilen ivme [m/s²] (yerçekimi hariç kuvvetler / kütle)
    - beyaz gürültü
    - sabit kayma (bias): kalibrasyon hatası; zamanla toplanınca hız tahminini bozar
    - doyma: sensörün ölçebileceği en büyük değerde kırpılır
"""

from dataclasses import dataclass

import numpy as np
from rocketsim.rocket import G0
from rocketsim.simulate import FlightResult


@dataclass(frozen=True)
class SensorConfig:
    rate_hz: float = 100.0              # okuma sıklığı [Hz]
    baro_noise: float = 1.5             # barometre gürültüsü, 1 standart sapma [m]
    accel_noise: float = 0.05 * G0      # ivmeölçer gürültüsü, 1 standart sapma [m/s²]
    accel_bias: float = 0.02 * G0       # ivmeölçer sabit kayması [m/s²]
    accel_range: float = 16 * G0        # ivmeölçerin ölçebildiği en büyük değer [m/s²]
    mach_error: float = 80.0            # Mach eşiğinin üstünde barometrenin fazladan okuduğu [m]
    mach_threshold: float = 0.8
    mach_width: float = 0.002           # geçişin keskinliği: ~0.1 s içinde gerçekleşir (şok dalgası ani geçer)
    seed: int = 42                      # aynı tohum -> aynı "rastgele" gürültü


@dataclass(frozen=True)
class SensorLog:
    times: np.ndarray           # [s]
    baro_altitude: np.ndarray   # [m]
    accel: np.ndarray           # [m/s²]
    rate_hz: float


def mach_altitude_error(mach: np.ndarray, config: SensorConfig) -> np.ndarray:
    """Mach etkisinin barometreye eklediği hata [m]: eşiğin altında ~0, üstünde ~mach_error."""
    return config.mach_error / (1.0 + np.exp(-(mach - config.mach_threshold) / config.mach_width))


def sample(flight: FlightResult, config: SensorConfig = SensorConfig()) -> SensorLog:
    """Gerçek uçuştan sensör okumaları üretir."""
    rng = np.random.default_rng(config.seed)
    times = np.arange(0.0, flight.flight_time, 1.0 / config.rate_hz)
    n = len(times)

    true_altitude = np.interp(times, flight.times, flight.altitudes)
    true_sensed = np.interp(times, flight.times, flight.sensed_accelerations)
    mach = np.interp(times, flight.times, flight.machs)

    baro = true_altitude + mach_altitude_error(mach, config) + rng.normal(0.0, config.baro_noise, n)

    accel = true_sensed + config.accel_bias + rng.normal(0.0, config.accel_noise, n)
    accel = np.clip(accel, -config.accel_range, config.accel_range)

    return SensorLog(times=times, baro_altitude=baro, accel=accel, rate_hz=config.rate_hz)
