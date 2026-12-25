"""Standard-library fixtures for the copyable diagnostic examples."""

# ruff: noqa: PT009, PT027
# Keep the copyable tests runnable with the Python standard library alone.
import unittest

import diagnostics


class DiagnosticExamples(unittest.TestCase):
    def test_counter_observations(self):
        before = {"steady": 3, "up": 1, "reset": 8, "missing": 4}
        after = {"steady": 3, "up": 4, "reset": 2, "appeared": 9}
        result = diagnostics.compare_counters(before, after)
        self.assertEqual(result["steady"], {"state": "unchanged", "change": 0})
        self.assertEqual(result["up"], {"state": "increased", "change": 3})
        self.assertEqual(result["reset"], {"state": "decreased", "change": -6})
        self.assertEqual(result["missing"], {"state": "missing", "change": None})
        self.assertEqual(result["appeared"], {"state": "appeared", "change": None})
        for invalid in (-1, True, 1.0, None):
            with self.assertRaises(ValueError):
                diagnostics.compare_counters({"counter": invalid}, {})

    def test_summary_and_incomplete_tail(self):
        result = diagnostics.summarize_records(['{"watts": 10}\n', '{"watts": 30}\n', "{}\n", '{"watts":'], "watts")
        self.assertEqual(result["summary"], {"min": 10, "median": 20, "mean": 20, "p95": 10, "max": 30})
        self.assertEqual((result["samples"], result["skipped"], result["incomplete_tail"]), (2, 1, True))
        self.assertEqual(diagnostics.summarize_samples([float("nan"), True, 10**500])["summary"], None)
        with self.assertRaises(ValueError):
            diagnostics.summarize_records(["{\n"], "watts")
        with self.assertRaises(ValueError):
            diagnostics.summarize_records(['{"watts": 10}', '{"watts": 20}\n'], "watts")

    def test_midpoint_preserves_numeric_limits(self):
        for value in (5e-324, 1.7e308):
            self.assertEqual(diagnostics.summarize_samples([value, value])["summary"]["median"], value)
        result = diagnostics.summarize_samples([2**60 + 1, 2**60 + 3])
        self.assertEqual(result["summary"]["median"], 2**60 + 2)

    def test_recording_budget_uses_observed_now(self):
        self.assertEqual(diagnostics.recording_budget(10, 20, 15, 5), {"remaining": 5, "fits": True})
        self.assertFalse(diagnostics.recording_budget(10, 20, 15, 6)["fits"])
        self.assertTrue(diagnostics.recording_budget(10, 20, 20, 0)["fits"])
        self.assertFalse(diagnostics.recording_budget(10, 20, 21, 0)["fits"])
        for invalid in ((10, 20, 9, 0), (10, 9, 10, 0), (10, 20, 10, -1), (10, float("inf"), 10, 1)):
            with self.assertRaises(ValueError):
                diagnostics.recording_budget(*invalid)


if __name__ == "__main__":
    unittest.main()
