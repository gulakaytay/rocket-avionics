"""Aviyonik grafikleri. Renk ve stil rocket-sim ile ortaktır."""

from pathlib import Path

import numpy as np
from rocketsim.plots import AQUA, BLUE, GRID, INK, INK_2, MUTED, ORANGE, SURFACE, plt  # stili de yükler
from rocketsim.simulate import FlightResult

from .evaluate import Outcome
from .kalman import FilterResult, KalmanConfig, run_filter
from .sensors import SensorLog

LIGHT_ORANGE = "#fdf0e9"
GRAY_LINE = "#b0aea6"


def _save(fig, path: Path) -> None:
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def mach_trap(flight: FlightResult, log: SensorLog, est: FilterResult, path: Path) -> None:
    """Mach tuzağı: ham barometre, kilitsiz ve kilitli Kalman'ın irtifa hataları."""
    ungated = run_filter(log, KalmanConfig(mach_gate_speed=np.inf))
    truth = np.interp(log.times, flight.times, flight.altitudes)
    window = (log.times > 2.0) & (log.times < 9.0)
    gated = np.flatnonzero(~est.baro_used)
    t = log.times[window]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.axvspan(log.times[gated[0]], log.times[gated[-1]], color=LIGHT_ORANGE, linewidth=0, zorder=0)
    ax.text((log.times[gated[0]] + log.times[gated[-1]]) / 2, 0.03, "Mach kilidi: barometre yok sayılıyor",
            transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=9, color=INK_2)
    ax.plot(t, (log.baro_altitude - truth)[window], color=GRAY_LINE, linewidth=1)
    ax.plot(t, (ungated.altitude - truth)[window], color=ORANGE, linewidth=2)
    ax.plot(t, (est.altitude - truth)[window], color=BLUE, linewidth=2)
    ax.axhline(0, color=INK_2, linewidth=1)

    # Doğrudan etiketler (renk tek başına anlam taşımasın)
    i_baro = np.flatnonzero(window & (log.times > 3.6))[0]
    i_ung = np.argmax(np.where(window, ungated.altitude - truth, -np.inf))
    ax.annotate("Ham barometre", (log.times[i_baro], (log.baro_altitude - truth)[i_baro]),
                xytext=(0, 10), textcoords="offset points", color=INK_2, fontsize=9)
    ax.annotate(f"Kalman, kilitsiz (en kötü {(ungated.altitude - truth)[i_ung]:.0f} m)",
                (log.times[i_ung], (ungated.altitude - truth)[i_ung]),
                xytext=(14, -8), textcoords="offset points", color=ORANGE, fontsize=9)
    ax.annotate("Kalman, Mach kilitli", (t[-1], (est.altitude - truth)[window][-1]),
                xytext=(-4, 10), textcoords="offset points", ha="right", color=BLUE, fontsize=9)

    ax.set_xlabel("Zaman [s]")
    ax.set_ylabel("İrtifa hatası [m]")
    ax.set_title("Mach tuzağı: barometre ses hızı yakınında yanılıyor")
    _save(fig, path)


def velocity_estimate(flight: FlightResult, est: FilterResult, path: Path, t_max: float = 30.0) -> None:
    """Hız tahmini ve filtrenin kendi belirsizliği (±2σ) ile gerçek hata."""
    truth = np.interp(est.times, flight.times, flight.velocities)
    m = est.times <= t_max
    t, err, band = est.times[m], (est.velocity - truth)[m], 2 * est.velocity_std[m]

    fig, axes = plt.subplots(2, 1, figsize=(9, 6.5), sharex=True)
    axes[0].plot(t, truth[m], color=INK_2, linewidth=4, alpha=0.3)
    axes[0].plot(t, est.velocity[m], color=BLUE, linewidth=1.5)
    axes[0].annotate("Gerçek hız (kalın gri)", (t[200], truth[m][200]), xytext=(14, -4),
                     textcoords="offset points", color=INK_2, fontsize=9)
    axes[0].annotate("Kalman tahmini (mavi)", (t[1500], est.velocity[m][1500]), xytext=(10, 10),
                     textcoords="offset points", color=BLUE, fontsize=9)
    axes[0].set_ylabel("Hız [m/s]")
    axes[0].set_title("Hız: hiçbir sensör ölçmüyor, filtre çıkarıyor")

    axes[1].fill_between(t, -band, band, color=BLUE, alpha=0.15, linewidth=0)
    axes[1].plot(t, err, color=BLUE, linewidth=1)
    axes[1].axhline(0, color=INK_2, linewidth=1)
    axes[1].annotate("±2σ: filtrenin kendi belirsizliği", (t[-1], band[-1]), xytext=(-4, 6),
                     textcoords="offset points", ha="right", color=INK_2, fontsize=9)
    axes[1].set_ylabel("Hız hatası [m/s]")
    axes[1].set_xlabel("Zaman [s]")
    axes[1].set_title("Hata, filtrenin kendi belirsizlik bandında kalıyor: filtre tutarlı")
    _save(fig, path)


def monte_carlo(outcomes: list[Outcome], path: Path) -> None:
    """100 uçuşta paraşüt açılış anı: tepe noktasına göre (naif vs uçuş bilgisayarı)."""
    fc = np.array([o.fc_delay for o in outcomes])
    naive = np.array([o.naive_time - o.true_apogee_time for o in outcomes])
    rng = np.random.default_rng(0)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4), gridspec_kw={"width_ratios": [1.4, 1]})

    ax = axes[0]
    ax.axvline(0, color=INK, linewidth=1)
    for y, values, color, label in [(1, fc, BLUE, "Uçuş bilgisayarı\n(Kalman + kilitler)"),
                                    (0, naive, ORANGE, "Naif algoritma")]:
        ax.scatter(values, y + rng.uniform(-0.15, 0.15, len(values)), s=18, color=color,
                   edgecolor=SURFACE, linewidth=0.5, zorder=3)
        ax.text(-30.5, y, label, ha="left", va="center", fontsize=9, color=INK_2)
    ax.text(0.4, 0.5, "← tepeden önce   |   tepeden sonra →", ha="center", fontsize=8, color=MUTED,
            transform=ax.get_yaxis_transform())
    ax.set_xlim(-31, 3)
    ax.set_ylim(-0.6, 1.6)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Paraşüt açılışı, gerçek tepe noktasına göre [s]")
    ax.set_title(f"{len(outcomes)} uçuş: naif {sum(o.naive_success for o in outcomes)}/{len(outcomes)}, "
                 f"uçuş bilgisayarı {sum(o.fc_success for o in outcomes)}/{len(outcomes)} başarılı")

    ax = axes[1]
    ax.hist(fc * 1000, bins=15, color=BLUE, edgecolor=SURFACE, linewidth=1)
    ax.set_xlabel("Uçuş bilgisayarı gecikmesi [ms]")
    ax.set_ylabel("Uçuş sayısı")
    ax.set_title("Yakın plan: hepsi tepeden ~0,1 s sonra")
    _save(fig, path)
