"""Tests for skills/brazil-traffic-fines/scripts/fine_calc.py."""

import contextlib
import importlib.util
import io
import json
import unittest
from datetime import date
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/brazil-traffic-fines/scripts/fine_calc.py"
spec = importlib.util.spec_from_file_location("fine_calc", SCRIPT)
fine_calc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fine_calc)


class FineCalcTest(unittest.TestCase):
    def test_amounts_truncate_cents(self):
        self.assertEqual(fine_calc.amounts("gravissima"),
                         {"full": "293.47", "pay_80": "234.77", "pay_60": "176.08"})
        self.assertEqual(fine_calc.amounts("gravissima", 3),
                         {"full": "880.41", "pay_80": "704.32", "pay_60": "528.24"})

    def test_multiplier_only_for_gravissima(self):
        with self.assertRaises(ValueError):
            fine_calc.amounts("media", 2)

    def test_limits_are_inclusive(self):
        start = date(2026, 1, 1)
        self.assertTrue(fine_calc.within(start, date(2026, 1, 31), 30)["ok"])
        self.assertFalse(fine_calc.within(start, date(2026, 2, 1), 30)["ok"])

    def test_notice_before_infraction_is_an_error(self):
        with self.assertRaises(ValueError):
            fine_calc.within(date(2026, 1, 2), date(2026, 1, 1), 30)

    def test_points_limits(self):
        total = fine_calc.points_total
        self.assertEqual(total(["media"] * 9)["limit"], 40)
        self.assertEqual(total(["gravissima", "media"])["limit"], 30)
        two = total(["gravissima", "gravissima"])
        self.assertEqual((two["points"], two["limit"], two["reached"], two["left_before_limit"]),
                         (14, 20, False, 6))
        self.assertTrue(total(["gravissima"] * 3)["reached"])
        self.assertEqual(total(["gravissima"] * 3, ear=True)["limit"], 40)

    def _report(self, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = fine_calc.main(["--category", "media", "--infraction", "2026-01-01",
                                   "--np-issued", "2026-07-20", "--due", "2026-08-20",
                                   "--today", "2026-08-21", *extra])
        self.assertEqual(code, 0)
        return json.loads(out.getvalue())

    def test_late_penalty_notice_is_a_lead_and_defence_extends_the_limit(self):
        late = self._report()
        self.assertFalse(late["np_limit"]["ok"])
        self.assertIn("lead only", late["np_note"])
        self.assertTrue(late["overdue"])
        filed = self._report("--defence-filed")
        self.assertTrue(filed["np_limit"]["ok"])
        self.assertNotIn("np_note", filed)


if __name__ == "__main__":
    unittest.main()
