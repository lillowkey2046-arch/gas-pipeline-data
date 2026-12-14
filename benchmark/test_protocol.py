"""Local checks for isolation, tie handling and time boundaries. No archive required."""
import unittest
import tempfile
from pathlib import Path
import numpy as np
from prepare import HERE
from peak_pairs import delay, trace
from run import features, load_index, score, simple


class ProtocolTests(unittest.TestCase):
    def test_pressure_pair_window(self):
        p = np.full((39, 3001), 9.0)
        p[1, 398] = 9.1
        p[1, 1001] = 9.1
        self.assertEqual(delay(trace(p)), "")
        p[38, 1000] = 8.875
        self.assertEqual(delay(trace(p)), 60.0)
        p[0, 400] = 9.125
        self.assertEqual(delay(trace(p)), 0.0)
        self.assertEqual(trace(p).max(), 125)
        self.assertEqual(delay(np.array([0.99, 1.0, 2.0])), 0.1)

    def test_exact_endpoints(self):
        pressure = np.full((39, 3001), 9.0)
        pressure[:, 0:399] = 123
        pressure[0, 1000] = 8.875
        pressure[:, 1001:] = -500
        peak, x = features(pressure, "all", 60)
        self.assertEqual(x.shape, (2, 61))
        self.assertEqual(peak, 125)
        self.assertTrue(np.all(x[:, :-1] == 0))
        np.testing.assert_allclose(x[:, -1], np.log1p([125, 125/39]), rtol=1e-6)
        self.assertEqual(features(pressure, "all", 20)[0], 0)

    def test_channel_selection(self):
        p = np.zeros((39, 3001))
        p[9:11, 401] = 1
        self.assertEqual(features(p, "no_10_11", 60)[0], 0)
        self.assertEqual(features(p, "all", 60)[0], 1000)

    def test_split_guard(self):
        records = load_index(HERE.parent / "metadata")
        self.assertEqual(len(records), 1344)
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            original = (HERE.parent / "metadata/split.csv").read_bytes()
            (root / "split.csv").write_bytes(original.replace(b"train,", b"test,", 1))
            with self.assertRaisesRegex(ValueError, "split.csv"):
                load_index(root)

    def test_no_test_label_dependency(self):
        x = np.zeros((9, 2, 61))
        y = np.array([7, 0, 1, 2, 3, 4, 5, 6, 2])
        train = np.arange(9) < 8
        for label in [2, 5]:
            y[-1] = label
            pred = simple(np.zeros(9), x, y, train, ~train)
            self.assertEqual(pred["Peak"].item(), 0)
            self.assertEqual(pred["1NN"].item(), 7)

    def test_f1(self):
        self.assertEqual(score(np.arange(8), np.arange(8))[0]["macro_f1"], 1)
        stats, cm = score(np.arange(8), np.zeros(8, dtype=int))
        self.assertEqual(stats["accuracy"], 1/8)
        self.assertAlmostEqual(stats["macro_f1"], (2/9)/8)
        self.assertEqual(cm.sum(), 8)


if __name__ == "__main__":
    unittest.main()
