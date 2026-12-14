"""Серии прогонов и аналитическая проверка."""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from itertools import product
from math import sqrt
from pathlib import Path
from statistics import mean, stdev
from .model import Config, simulate

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
PRESETS = {
    "Simulation": {}, "Rate_6": {"rate": 6}, "Rate_10": {"rate": 10},
    "Workers_2": {"workers": 2}, "Workers_4": {"workers": 4},
    "Queue_5": {"capacity": 5}, "Queue_20": {"capacity": 20},
    "Service_2": {"mean": 2}, "Service_4": {"mean": 4},
}
METRICS = ("arrivals", "cdn_response", "front_response", "worker_response",
           "front_util", "worker_util", "worker_queue_mean", "front_loss",
           "queue_loss", "message_loss", "cache_hit_rate", "background_per_s")


def write_csv(name, rows):
    with (RESULTS / name).open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


REPEATS = 100
CRITICAL_95 = 1.984217


def plan():
    return [
        ("Ресурсы", Config(rate=r, workers=w))
        for r, w in product((6, 8, 10), (2, 3, 4))
    ] + [
        ("Чувствительность", Config(capacity=q, mean=m))
        for q, m in product((5, 10, 20), (2, 3, 4))
        if (q, m) != (10, 3)  # Контрольная точка уже есть в первой серии.
    ] + [
        ("Фронтенд", Config(rate=r, front_channels=f, static_share=p))
        for r, f, p in product((6, 8, 10), (1, 2), (.1, .2, .4, .5, .6))
    ] + [
        ("Фронтенд", Config(rate=10, front_channels=3, static_share=.2))
    ]


def run_point(point):
    series, cfg = point
    inputs = asdict(cfg)
    del inputs["seed"]
    group = []
    for seed in range(1, REPEATS + 1):
        values, _ = simulate(replace(cfg, seed=seed))
        group.append({"series": series, **inputs, "seed": seed, **values})
    row = {"series": series, **inputs, "n": REPEATS}
    for key in METRICS:
        values = [r[key] for r in group]
        row[key] = mean(values)
        row[key + "_ci95"] = CRITICAL_95 * stdev(values) / sqrt(REPEATS)
    return group, row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1, help="Число параллельных процессов")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs должен быть положительным")
    RESULTS.mkdir(exist_ok=True)
    raw, summary = [], []
    with ProcessPoolExecutor(max_workers=args.jobs) as executor:
        for i, (group, row) in enumerate(executor.map(run_point, plan()), 1):
            raw.extend(group)
            summary.append(row)
            if i % 8 == 0:
                print(f"Готово точек: {i} из 48", flush=True)
    write_csv("replications.csv", raw)
    write_csv("summary.csv", summary)
    base, timeline = simulate(Config(), trace=True)
    write_csv("timeline.csv", timeline)
    write_csv("baseline.csv", [{**asdict(Config()), **base}])
    low = [simulate(Config(rate=.5, seed=seed))[0] for seed in range(1, 21)]
    analytical = {"cdn_response": .02, "front_util": .5 * .7 * .26 / 2,
                  "worker_util": .5 * .7 * .15 * .99 * 3 / 3}
    write_csv("analytical.csv", [
        {"metric": name, "rate": .5, "workers": 3, "capacity": 10, "mean": 3,
         "horizon": 3600, "seeds": "1–20", "analytical": expected,
         "simulation": mean(r[name] for r in low),
         "ci95": 2.093 * stdev(r[name] for r in low) / sqrt(20)}
        for name, expected in analytical.items()
    ])
    print(f"Сохранено {len(raw)} прогонов и {len(summary)} сценариев в {RESULTS}")


if __name__ == "__main__":
    main()
