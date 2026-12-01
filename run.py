"""Uçuş bilgisayarını referans uçuşta çalıştırır, Monte Carlo değerlendirmesi yapar, grafikleri kaydeder.

Kullanım:
    python run.py              # 100 uçuş (~9 dakika)
    python run.py --runs 20    # hızlı deneme
"""

import argparse
import sys
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from rocketsim.presets import teknofest_reference  # noqa: E402
from rocketsim.simulate import simulate  # noqa: E402

from avionics import plots  # noqa: E402
from avionics.apogee import naive_apogee, run_flight_computer  # noqa: E402
from avionics.evaluate import monte_carlo, summarize  # noqa: E402
from avionics.kalman import run_filter  # noqa: E402
from avionics.sensors import sample  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Roket uçuş bilgisayarı: Kalman filtresi ve tepe noktası tespiti")
    parser.add_argument("--runs", type=int, default=100, help="Monte Carlo uçuş sayısı")
    args = parser.parse_args()

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        flight = simulate(teknofest_reference())
    log = sample(flight)
    est = run_filter(log)
    d = run_flight_computer(log, est)

    def true_alt(t):
        return np.interp(t, flight.times, flight.altitudes)

    def true_vel(t):
        return np.interp(t, flight.times, flight.velocities)

    print("\nReferans uçuş")
    print(f"  {'':<26}{'Uçuş bilgisayarı':>18}{'Gerçek':>12}")
    print(f"  {'Kalkış':<26}{d.liftoff:>16.2f} s{flight.events['liftoff'].time:>10.2f} s")
    print(f"  {'Tepe noktası kararı':<26}{d.apogee:>16.2f} s{flight.apogee.time:>10.2f} s"
          f"   (irtifa kaybı {flight.apogee.altitude - true_alt(d.apogee):.2f} m)")
    print(f"  {'Ana paraşüt':<26}{d.main:>16.2f} s{'':>12}   (gerçek irtifa {true_alt(d.main):.0f} m)")
    t_naive = naive_apogee(log)
    print(f"  {'Naif algoritma':<26}{t_naive:>16.2f} s{'':>12}   (roket {true_vel(t_naive):.0f} m/s ile yükselirken!)")

    print(f"\nMonte Carlo: {args.runs} uçuş (gürültü + Cd ±%5 + kütle ±%2)")

    def progress(i, n):
        print(f"\r  {i}/{n} uçuş", end="", flush=True)

    outcomes = monte_carlo(args.runs, progress=progress)
    s = summarize(outcomes)
    print(f"\n  Tepe noktaları            {s['apogee_min']:.0f}-{s['apogee_max']:.0f} m")
    print(f"  Uçuş bilgisayarı başarılı {s['fc_success']}/{s['runs']}  "
          f"(gecikme {s['fc_delay_min'] * 1000:.0f}-{s['fc_delay_max'] * 1000:.0f} ms, "
          f"en kötü irtifa kaybı {s['fc_loss_max'] * 100:.0f} cm, yedek zamanlayıcı {s['fc_backup_timer']} kez)")
    print(f"  Naif algoritma başarılı   {s['naive_success']}/{s['runs']}  "
          f"(tepeden ortalama {s['naive_early_median']:.1f} s önce açıyor)")

    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    plots.mach_trap(flight, log, est, out / "mach_trap.png")
    plots.velocity_estimate(flight, est, out / "velocity_estimate.png")
    plots.monte_carlo(outcomes, out / "monte_carlo.png")
    print(f"\n  Grafikler: {out}")


if __name__ == "__main__":
    main()
