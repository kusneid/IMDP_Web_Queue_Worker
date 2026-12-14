"""Проверка контрольных сценариев без запуска браузера."""
import unittest
from dataclasses import replace
from pathlib import Path
from web_queue_worker.experiments import PRESETS
from web_queue_worker.input_data import read_arrivals
from web_queue_worker.model import Config, simulate


class ModelTest(unittest.TestCase):
    def test_presets_are_reproducible(self):
        for name, changes in PRESETS.items():
            with self.subTest(preset=name):
                config = Config(**changes)
                result, timeline = simulate(config, trace=True)
                self.assertEqual(result, simulate(config)[0])
                self.assertEqual(timeline[-1]["time"], config.horizon)

    def test_csv_burst_pair(self):
        demo = Path(__file__).resolve().parents[1] / "data" / "arrival_demo.csv"
        arrivals = read_arrivals(demo.read_text(encoding="utf-8"), 120)
        cfg = Config(horizon=120)
        base, _ = simulate(cfg, arrivals=arrivals)
        changed, _ = simulate(replace(cfg, workers=2), arrivals=arrivals)
        self.assertEqual(base["arrivals"], 843)
        self.assertEqual(changed["arrivals"], base["arrivals"])
        self.assertEqual(changed["front_done"], base["front_done"])
        self.assertGreater(changed["worker_response"], base["worker_response"])

    def test_full_front_buffer(self):
        cfg = Config(horizon=10, front_channels=1, front_capacity=0,
                     static_share=0, heavy_share=0, hit_probability=1)
        result, _ = simulate(cfg, arrivals=[0, 0, 0])
        self.assertEqual(result["front_rejected"], 2)
        self.assertEqual(result["cache_hit"], 1)

    def test_csv_validation(self):
        self.assertEqual(read_arrivals("\ufeffarrival_s\n3\n0\n3\n", 10), [0, 3, 3])
        for text in ("t\n1", "arrival_s\nNaN", "arrival_s\n10", "arrival_s\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                read_arrivals(text, 10)


if __name__ == "__main__":
    unittest.main()
