"""Tests for skills/brazil-accounting-tax/scripts/br_tax.py."""

import contextlib
import importlib.util
import io
import json
import unittest
from datetime import date
from decimal import Decimal as D
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/brazil-accounting-tax/scripts/br_tax.py"
spec = importlib.util.spec_from_file_location("br_tax", SCRIPT)
br_tax = importlib.util.module_from_spec(spec)
spec.loader.exec_module(br_tax)


class PresumidoTests(unittest.TestCase):
    def test_services_below_limit(self):
        r = br_tax.presumido(2026, 3, {"services": D(300000)})
        # base 96,000: 14,400 + 10% x 36,000; CSLL 9% x 96,000
        self.assertEqual((r["irpj_due"], r["csll_due"]), (D("18000.00"), D("8640.00")))

    def test_receita_worked_example_mixed_activities(self):
        # Receita Q&A on LC 224, question 14: 1,440,000 commerce + 360,000 services
        r = br_tax.presumido(2026, 2, {"commerce": D(1440000), "services": D(360000)})
        expected = D(1000000) * D("0.08") + D(440000) * D("0.088") + D(250000) * D("0.32") + D(110000) * D("0.352")
        self.assertEqual(r["irpj_base"], expected.quantize(D("0.01")))

    def test_2027_uplift_is_20_percent(self):
        r = br_tax.presumido(2027, 2, {"services": D(2250000)})
        self.assertEqual(r["irpj_base"], D("784000.00"))  # 1.25m x 32% + 1m x 38.4%

    def test_csll_uplift_starts_in_second_quarter_of_2026(self):
        r = br_tax.presumido(2026, 1, {"services": D(2250000)})
        self.assertEqual(r["csll_base"], D("720000.00"))
        self.assertEqual(r["irpj_base"], D("752000.00"))

    def test_refuses_unsettled_or_unchecked_periods(self):
        with self.assertRaises(br_tax.TaxInputError):
            br_tax.presumido(2027, 1, {"services": D(2250000)})
        with self.assertRaises(br_tax.TaxInputError):
            br_tax.presumido(2028, 1, {"services": D(1000)})

    def test_2027_q1_below_limit_needs_no_csll_uplift(self):
        self.assertEqual(br_tax.presumido(2027, 1, {"services": D(300000)})["csll_due"], D("8640.00"))


class QuotaTests(unittest.TestCase):
    def test_interest_per_quota_and_principal_adds_up(self):
        r = br_tax.quotas(D("10000.00"), 3, D("0.90"))
        self.assertEqual([q["interest_percent"] for q in r["quotas"]], [D(0), D(1), D("1.90")])
        self.assertEqual(sum(q["principal"] for q in r["quotas"]), D("10000.00"))
        self.assertEqual(r["quotas"][2]["total"], D("3396.67"))

    def test_minimums(self):
        for tax, count in ((D("1999.99"), 2), (D(2500), 3)):
            with self.assertRaises(br_tax.TaxInputError):
                br_tax.quotas(tax, count, D(1))
        self.assertEqual(len(br_tax.quotas(D(2000), 2, D(1))["quotas"]), 2)


class LateTests(unittest.TestCase):
    def test_same_month_has_fine_only(self):
        r = br_tax.late(D(1000), date(2026, 3, 10), date(2026, 3, 20), D(0))
        self.assertEqual((r["fine"], r["interest"]), (D("33.00"), D("0.00")))

    def test_cap_and_interest(self):
        r = br_tax.late(D(1000), date(2026, 1, 30), date(2026, 5, 29), D("3.00"))
        self.assertEqual((r["fine_percent"], r["interest_percent"], r["total"]), (D(20), D("4.00"), D("1240.00")))

    def test_next_month_payment_has_only_one_percent(self):
        r = br_tax.late(D(1000), date(2026, 12, 30), date(2027, 1, 4), D(0))
        self.assertEqual(r["interest_percent"], D(1))

    def test_refuses_selic_that_does_not_match_the_dates(self):
        for due, paid, selic in ((date(2026, 10, 30), date(2026, 11, 10), D("0.9")),
                                 (date(2026, 3, 31), date(2026, 10, 10), D(0))):
            with self.assertRaises(br_tax.TaxInputError):
                br_tax.late(D(1000), due, paid, selic)

    def test_rejects_payment_before_due_date(self):
        with self.assertRaises(br_tax.TaxInputError):
            br_tax.late(D(1), date(2026, 2, 2), date(2026, 2, 1), D(0))


class SimplesTests(unittest.TestCase):
    def test_brackets_are_continuous(self):
        # The deduction exists so the tax does not jump between brackets 1 to 5.
        for annex, rows in br_tax.SIMPLES.items():
            for i in range(4):
                top = br_tax.SIMPLES_CEILINGS[i]
                low = top * D(rows[i][0]) / 100 - rows[i][1]
                high = top * D(rows[i + 1][0]) / 100 - rows[i + 1][1]
                self.assertEqual(low, high, f"annex {annex} bracket {i + 1}")

    def test_sixth_bracket_changes_in_2027(self):
        das = [br_tax.simples(y, "I", D(4000000), D(300000))["das"] for y in (2026, 2027, 2028)]
        self.assertEqual(das, [D("28650.00"), D("28350.00"), D("28350.00")])
        self.assertEqual(br_tax.simples(2027, "II", D(4000000), D(1))["nominal_percent"], D("29.9"))
        self.assertIn("note_2027", br_tax.simples(2027, "I", D(100000), D(1)))
        self.assertNotIn("note_2027", br_tax.simples(2026, "I", D(100000), D(1)))

    def test_refuses_unchecked_years(self):
        for year in (2017, 2029):
            with self.assertRaises(br_tax.TaxInputError):
                br_tax.simples(year, "I", D(100000), D(1000))

    def test_factor_r_boundary(self):
        at = br_tax.simples(2026, "factor-r", D(360000), D(30000), D(100800))
        below = br_tax.simples(2026, "factor-r", D(360000), D(30000), D("100799.99"))
        self.assertEqual((at["annex"], at["das"]), ("III", D("2580.00")))
        self.assertEqual((below["annex"], below["das"]), ("V", D("5025.00")))


class DividendAndCliTests(unittest.TestCase):
    def test_withholding_applies_to_the_whole_amount(self):
        self.assertEqual(br_tax.dividends(D(50000))["withholding"], D(0))
        self.assertEqual(br_tax.dividends(D("50000.01"))["withholding"], D("5000.00"))

    def test_minimum_tax_rate(self):
        for income, rate in ((600000, 0), (900000, 5), (1200000, 10), (3000000, 10)):
            self.assertEqual(br_tax.dividends(D(1), D(income))["minimum_tax_rate_percent"], D(rate))

    def test_cli_json_and_error_code(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(br_tax.main(["dividends", "--month-total", "60000"]), 0)
        self.assertEqual(json.loads(out.getvalue())["withholding"], "6000.00")
        with contextlib.redirect_stderr(err):
            self.assertEqual(br_tax.main(["quotas", "--tax", "500", "--selic-second-month", "1"]), 2)

    def test_brazilian_number_format_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            br_tax.main(["dividends", "--month-total", "1.234,56"])


if __name__ == "__main__":
    unittest.main()
