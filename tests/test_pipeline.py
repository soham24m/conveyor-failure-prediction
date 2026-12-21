import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.loader import load_run
from src.data.simulator import simulate_run
from src.features.bearing import FEATURE_NAMES, extract_features
from src.detection.models import MahalanobisDetector, alarm_index
from src.rul.estimate import estimate_rul


class PipelineTests(unittest.TestCase):
    def test_simulator_and_11_features(self):
        signal = simulate_run(files=3, samples=20480, fault_start=1)[0, :, 0]
        values = extract_features(signal)
        self.assertEqual(len(FEATURE_NAMES), len(values))
        self.assertTrue(np.isfinite(values).all())

    def test_loader_orders_by_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for stamp, value in [("2003.11.25.12.06.24", 2), ("2003.11.25.12.16.24", 1)]:
                pd.DataFrame(np.full((32, 4), value)).to_csv(root/stamp, sep="\t", header=False, index=False)
            files, times, data = load_run(root, expected_rows=32)
            self.assertLess(times[0], times[1])
            self.assertEqual(data.shape, (2, 32, 4))
            self.assertTrue(files[0].name.endswith("12.06.24"))

    def test_alarm_five_consecutive_and_rul(self):
        self.assertEqual(alarm_index(np.array([0, 5, 5, 5, 5, 5, 0]), 4, 5), 1)
        self.assertIsNone(alarm_index(np.array([0, 5, 5, 0, 5, 5]), 4, 5))
        estimate = estimate_rul(np.arange(10, dtype=float), 2, 20, 1/6, smoothing_window=3)
        self.assertIsNotNone(estimate["rul_hours"])

    def test_mahalanobis_scores_have_one_per_snapshot(self):
        rng = np.random.default_rng(2)
        x = rng.normal(size=(20, 11))
        scores = MahalanobisDetector().fit(x[:10]).score(x)
        self.assertEqual(scores.shape, (20,))
        self.assertTrue(np.isfinite(scores).all())


if __name__ == "__main__":
    unittest.main()
