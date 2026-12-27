"""Checks for the bridge from OD stream counters to station forecasts."""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'extension'))
from count_replay import OUT, MAIN, replay_day, station_counts, summarize
from stream import lossy


class CheckReplay(unittest.TestCase):
    def test_hourly_snapshots_match_tick_implementation(self):
        keys = np.random.default_rng(94).integers(0, 27, 113)
        ends = [0, 7, 7, 9, 22, 89, 110, 113]
        for width in (2, 7, 11, 200):
            for reset in [True, False]:
                table, peak, cleanings = summarize(keys, ends, width, 27, reset)
                start = expected_peak = 0
                for row, end in zip(table, ends):
                    actual, n, _ = lossy(keys[start:end].tolist(), width)
                    self.assertEqual({k: row[k] for k in np.flatnonzero(row)}, actual)
                    expected_peak = max(expected_peak, n)
                    if reset:
                        start = end
                self.assertEqual(peak, expected_peak)
                lengths = np.diff([0] + ends) if reset else [ends[-1]]
                self.assertEqual(cleanings, sum(x // width for x in lengths))

    def test_aggregate_station_first_and_clip_only_after_differencing(self):
        table = np.array([[3, 2, 0, 1], [1, 3, 1, 0], [0, 2, 4, 0]])
        reconstructed, clipped = station_counts(table, np.array([0, 0]), 2, 1, False)
        np.testing.assert_array_equal(reconstructed[:, 0], [6, 0, 1])
        self.assertEqual(clipped, 1)
        reset, clipped = station_counts(table, np.array([0, 0]), 2, 1, True)
        np.testing.assert_array_equal(reset[:, 0], [6, 5, 6])
        self.assertEqual(clipped, 0)

    def test_exact_origin_counts_merge_codes_and_empty_hours(self):
        keys = np.array([0, 1, 2, 4, 5, 4, 3])
        hours = np.array([0, 0, 0, 0, 0, 2, 2])
        streams, _ = replay_day(keys, hours, np.array([0, 1, 0]), 2, 2)
        for x in streams.values():
            np.testing.assert_array_equal(x[:3], [[4, 1], [0, 0], [1, 1]])
            self.assertEqual(x[3:].sum(), 0)

    def test_packed_precision_and_shared_exponent(self):
        from repair_counts import Ledger
        for bits, size in [(8,120), (12,180)]:
            rng = np.random.default_rng(99)
            ledger = Ledger(119, bits, rng)
            ledger.add(np.arange(119))
            np.testing.assert_array_equal(ledger.read(), np.arange(119))
            ledger.add(np.full(119, 8192))
            self.assertEqual(len(ledger.state), size)
            diff = ledger.read() - (8192+np.arange(119))
            self.assertLess(np.abs(diff).max(), 1 << ledger.state[0])

    def test_repaired_mass_and_time_cutoff(self):
        from repair_counts import repair
        rng = np.random.default_rng(15)
        od = rng.integers(0, 40, 19033)
        hours = np.repeat([1,8,9], [4250, 10000, 4783])
        origin = np.array([0,1,2,1])
        def replay(end):
            return repair(od[:end], hours[:end], origin, 10, 3, '2026-11-30', width=40)
        whole = replay(len(od))[0]
        prefix = replay(14250)[0]
        for m in whole:
            np.testing.assert_array_equal(whole[m][:9], prefix[m][:9])
        truth = np.zeros((24,3), dtype=int)
        np.add.at(truth, (hours, origin[od//10]), 1)
        np.testing.assert_array_equal(whole['restored'], truth)

    def test_paired_repair_results(self):
        s = pd.read_csv(OUT/'repair_inference.csv').query('block == 7').set_index('method')
        d = pd.read_csv(OUT/'repair_daily_loss.csv')
        self.assertEqual(len(d),91)
        self.assertEqual(d.n.sum(),205870)
        np.testing.assert_array_equal(d.restored, d.exact)
        for key in ['bits8','bits12']:
            self.assertAlmostEqual((d[key]-d.exact).sum()/d.n.sum(),s.at[key,'delta'])
        self.assertGreater(s.at['bits12','holm_diff'], .05)
        self.assertLess(s.at['bits12','holm_tost'], .05)
        self.assertGreater(s.at['bits8','holm_tost'], .05)
        self.assertGreater(s.at['bits8','lo95'], 1)

    def test_forecast_report_consistency(self):
        daily = pd.read_csv(OUT / 'daily_loss.csv')
        audit = pd.read_csv(OUT / 'counter_audit.csv').query('method == @MAIN')
        summary = pd.read_csv(OUT / 'summary.csv').set_index('method').loc[MAIN]
        self.assertEqual(len(audit), 91)
        self.assertEqual(daily.n.sum(), 205870)
        np.testing.assert_array_equal(daily.exact, daily.counter119)
        self.assertAlmostEqual(summary.excess_mae, (daily[MAIN]-daily.exact).sum()/daily.n.sum())
        self.assertAlmostEqual(summary.peak_reduction, 1-audit.peak_keys.sum()/audit.days_peak_exact.sum())
        self.assertAlmostEqual(summary.trip_fraction, audit.retained.sum()/audit.ticks.sum())
        demo = audit.iloc[-1]
        self.assertEqual((demo.days_peak_exact, demo.peak_keys, demo.true_hot, demo.extra),
                         (12769, 3900, 72, 0))
        self.assertGreater(summary.lo7, 0)


if __name__ == '__main__':
    unittest.main()
