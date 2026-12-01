"""Kalman filtresi: ivmeölçer ve barometreyi birleştirip irtifa, hız ve ivmeölçer kaymasını tahmin eder.

Durum vektörü   x = [irtifa h, hız v, ivmeölçer kayması b]
Belirsizlik     P = 3x3 kovaryans matrisi (köşegen: her tahminin varyansı, yani belirsizliğin karesi)

Her adımda (dt = 0.01 s):
  1. TAHMİN  (ivmeölçerle): fizikle ileri git, belirsizlik büyür
       a  = ivmeölçer - b - g              (gerçek ivme tahmini)
       h' = h + v·dt + ½·a·dt²
       v' = v + a·dt
       b' = b
  2. DÜZELTME (barometreyle): ölçümle tahmini harmanla, belirsizlik küçülür
       fark = barometre - h
       K    = P·Hᵀ / (H·P·Hᵀ + R)          (Kalman kazancı: kime ne kadar güvenelim?)
       x    = x + K·fark

Mach kilidi: tahmini hız eşiği aşınca barometre güvenilmez sayılır ve düzeltme atlanır.

KURAL: Bu modül yalnızca sensör okumalarını görür (SensorLog). Gerçek uçuşu bilmez.
"""

from dataclasses import dataclass

import numpy as np
from rocketsim.rocket import G0

from .sensors import SensorLog


@dataclass(frozen=True)
class KalmanConfig:
    # Uçuş bilgisayarının sensörler hakkında bildikleri (veri sayfasından). Mach hatasını BİLMEZ.
    baro_noise: float = 1.5            # barometre gürültüsü [m]
    accel_noise: float = 0.05 * G0     # ivmeölçer gürültüsü [m/s²]
    bias_drift: float = 0.001          # kaymanın zamanla ne kadar değişebileceği [m/s² / √s]
    initial_bias_std: float = 0.5      # açılışta kaymayı ne kadar bilmiyoruz [m/s²]
    mach_gate_speed: float = 220.0     # bu hızın üstünde barometreyi dinleme [m/s] (~Mach 0,65)


@dataclass(frozen=True)
class FilterResult:
    times: np.ndarray
    altitude: np.ndarray        # tahmini irtifa [m]
    velocity: np.ndarray        # tahmini hız [m/s]
    bias: np.ndarray            # tahmini ivmeölçer kayması [m/s²]
    altitude_std: np.ndarray    # irtifa belirsizliği, 1σ [m]
    velocity_std: np.ndarray    # hız belirsizliği, 1σ [m/s]
    baro_used: np.ndarray       # o adımda barometre dinlendi mi?


class KalmanFilter:
    def __init__(self, dt: float, config: KalmanConfig = KalmanConfig()):
        self.dt, self.config = dt, config

        # Başlangıç: rampadayız (irtifa 0, hız 0), kaymayı bilmiyoruz
        self.x = np.zeros(3)
        self.P = np.diag([0.1**2, 0.1**2, config.initial_bias_std**2])

        # Durum geçiş matrisi F: x' = F·x + B·(ivmeölçer - g)
        #   h' = h + v·dt - ½·dt²·b      v' = v - dt·b      b' = b
        self.F = np.array([[1.0, dt, -0.5 * dt**2],
                           [0.0, 1.0, -dt],
                           [0.0, 0.0, 1.0]])
        self.B = np.array([0.5 * dt**2, dt, 0.0])

        # Süreç gürültüsü Q: tahmin adımının ne kadar belirsizlik eklediği
        #   ivmeölçer gürültüsü irtifa ve hıza B üzerinden yayılır; kayma da yavaşça değişebilir
        self.Q = np.outer(self.B, self.B) * config.accel_noise**2
        self.Q[2, 2] += config.bias_drift**2 * dt

        # Ölçüm modeli: barometre yalnızca irtifayı ölçer
        self.H = np.array([[1.0, 0.0, 0.0]])
        self.R = np.array([[config.baro_noise**2]])

    def predict(self, accel: float) -> None:
        """Tahmin adımı: ivmeölçer okumasıyla dt saniye ileri git."""
        self.x = self.F @ self.x + self.B * (accel - G0)
        self.P = self.F @ self.P @ self.F.T + self.Q

    def update(self, baro_altitude: float) -> bool:
        """Düzeltme adımı. Mach kilidi devredeyse barometreyi yok sayar ve False döner."""
        if abs(self.x[1]) > self.config.mach_gate_speed:
            return False
        innovation = baro_altitude - (self.H @ self.x)[0]    # "sürpriz": ölçüm - tahmin
        S = self.H @ self.P @ self.H.T + self.R               # sürprizin beklenen büyüklüğü
        K = self.P @ self.H.T / S                             # Kalman kazancı (3x1)
        self.x = self.x + K[:, 0] * innovation
        # Joseph biçimi: sayısal olarak kararlı, P'nin simetrik ve pozitif kalmasını garanti eder
        I_KH = np.eye(3) - K @ self.H
        self.P = I_KH @ self.P @ I_KH.T + K @ self.R @ K.T
        return True


def run_filter(log: SensorLog, config: KalmanConfig = KalmanConfig()) -> FilterResult:
    """Sensör kaydının tamamını filtreden geçirir. Yalnızca sensör okumalarını kullanır."""
    kf = KalmanFilter(dt=1.0 / log.rate_hz, config=config)
    n = len(log.times)
    out = np.zeros((n, 5))
    used = np.zeros(n, dtype=bool)

    for i in range(n):
        if i > 0:
            # Adım boyunca ivme: başındaki ve sonundaki okumaların ortalaması (yamuk kuralı).
            # Yalnızca öncekini kullanmak, ivmenin hızla değiştiği kalkış anında hız tahmininde
            # gecikme yaratır; filtre bu açığı yanlışlıkla ivmeölçer kaymasına bağlar.
            kf.predict((log.accel[i - 1] + log.accel[i]) / 2)
        used[i] = kf.update(log.baro_altitude[i])
        out[i] = (*kf.x, np.sqrt(kf.P[0, 0]), np.sqrt(kf.P[1, 1]))

    return FilterResult(times=log.times, altitude=out[:, 0], velocity=out[:, 1], bias=out[:, 2],
                        altitude_std=out[:, 3], velocity_std=out[:, 4], baro_used=used)
