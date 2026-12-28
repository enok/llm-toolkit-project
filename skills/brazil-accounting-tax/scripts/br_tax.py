#!/usr/bin/env python3
"""Deterministic Brazilian company-tax arithmetic for the brazil-accounting-tax skill.

Subcommands: presumido, quotas, late, simples, dividends.
Rates that change (Selic) are inputs, never built in. A period the rules below were
not checked for is refused instead of guessed. Offline, standard library only.

Rules checked on 2026-12-28 (see references/sources.md):
  Lei 9.430/1996 arts. 4, 5, 28, 61; LC 224/2025 art. 4 with LC 239/2026;
  LC 123/2006 art. 18 and Annexes I-V, with LC 214/2025 for 2027-2028; Lei 15.270/2025.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
ZERO = Decimal(0)
HUNDRED = Decimal(100)
QUARTER_LIMIT = Decimal(1250000)

# activity -> (IRPJ presumption %, CSLL presumption %)
ACTIVITIES = {
    "commerce": (Decimal(8), Decimal(12)),
    "services": (Decimal(32), Decimal(32)),
    "passenger-transport": (Decimal(16), Decimal(12)),
    "fuel-resale": (Decimal("1.6"), Decimal(12)),
}

# annex -> six (nominal %, amount to deduct), 2018 to 2026
SIMPLES_CEILINGS = [180000, 360000, 720000, 1800000, 3600000, 4800000]
SIMPLES = {
    "I": [("4", 0), ("7.3", 5940), ("9.5", 13860), ("10.7", 22500), ("14.3", 87300), ("19", 378000)],
    "II": [("4.5", 0), ("7.8", 5940), ("10", 13860), ("11.2", 22500), ("14.7", 85500), ("30", 720000)],
    "III": [("6", 0), ("11.2", 9360), ("13.5", 17640), ("16", 35640), ("21", 125640), ("33", 648000)],
    "IV": [("4.5", 0), ("9", 8100), ("10.2", 12420), ("14", 39780), ("22", 183780), ("33", 828000)],
    "V": [("15.5", 0), ("18", 4500), ("19.5", 9900), ("20.5", 17100), ("23", 62100), ("30.5", 540000)],
}
# LC 214/2025 Annexes XVIII to XXII: in 2027 and 2028 only the sixth nominal rate changes.
SIMPLES_SIXTH_2027 = {"I": "18.9", "II": "29.9", "III": "32.9", "IV": "32.9", "V": "30.4"}


class TaxInputError(ValueError):
    """The input is invalid or outside the periods the rules were checked for."""


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def amount(text: str) -> Decimal:
    """Parse a plain decimal such as 12345.67; reject Brazilian formatting."""
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise argparse.ArgumentTypeError(f"use a plain decimal such as 12345.67, not {text!r}")
    if not value.is_finite() or value < 0:
        raise argparse.ArgumentTypeError("value must be zero or positive")
    return value


def uplift_percent(year: int, quarter: int, tax: str) -> Decimal:
    """Increase of the presumption percentages above the revenue limit."""
    if quarter not in (1, 2, 3, 4):
        raise TaxInputError("quarter must be 1 to 4")
    if year == 2026:
        return ZERO if tax == "CSLL" and quarter == 1 else Decimal(10)
    if year == 2027:
        if tax == "CSLL" and quarter == 1:
            raise TaxInputError(
                "CSLL uplift for 2027 Q1 changes inside the quarter (10% until February, 20% from "
                "March) and no official apportionment was found; pass --csll-uplift explicitly"
            )
        return Decimal(20)
    raise TaxInputError(f"presumption uplift was not checked for {year}; verify LC 224/2025 first")


def presumed_base(revenue: dict, column: int, uplift: Decimal, limit: Decimal) -> Decimal:
    """Presumed profit, sharing the limit between activities by their revenue."""
    total = sum(revenue.values(), ZERO)
    excess = max(ZERO, total - limit)
    base = ZERO
    for name, value in revenue.items():
        rate = ACTIVITIES[name][column] / HUNDRED
        above = excess * value / total if total else ZERO
        base += value * rate + above * rate * uplift / HUNDRED
    return base


def presumido(year, quarter, revenue, other_income=ZERO, irrf=ZERO, csll_withheld=ZERO,
              limit=QUARTER_LIMIT, csll_limit=None, csll_uplift=None, months=3) -> dict:
    if not revenue:
        raise TaxInputError("inform at least one --revenue activity=value")
    unknown = set(revenue) - set(ACTIVITIES)
    if unknown:
        raise TaxInputError(f"unknown activity {sorted(unknown)}; use {sorted(ACTIVITIES)}")
    if months not in (1, 2, 3):
        raise TaxInputError("months must be 1 to 3")
    irpj_up = uplift_percent(year, quarter, "IRPJ")
    total = sum(revenue.values(), ZERO)
    csll_limit = limit if csll_limit is None else csll_limit
    if csll_uplift is not None:
        csll_up = csll_uplift
    elif total <= csll_limit:
        csll_up = ZERO
    else:
        csll_up = uplift_percent(year, quarter, "CSLL")
    irpj_base = presumed_base(revenue, 0, irpj_up, limit) + other_income
    csll_base = presumed_base(revenue, 1, csll_up, csll_limit) + other_income
    irpj_15 = money(irpj_base * Decimal("0.15"))
    extra = money(max(ZERO, irpj_base - Decimal(20000) * months) * Decimal("0.10"))
    csll = money(csll_base * Decimal("0.09"))
    return {
        "period": f"{year}-Q{quarter}",
        "irpj_base": money(irpj_base), "irpj_15": irpj_15, "irpj_additional_10": extra,
        "irpj_due": max(ZERO, irpj_15 + extra - irrf),
        "csll_base": money(csll_base), "csll_due": max(ZERO, csll - csll_withheld),
        "unused_limit_irpj": max(ZERO, limit - total),
        "note": "Quarter only. In Q4 redo the annual limit check. PIS/Cofins/CBS, ISS and INSS not included.",
    }


def quotas(tax: Decimal, count: int, selic_second_month: Decimal) -> dict:
    """Split one quarterly IRPJ or CSLL amount into monthly quotas, each paid in its due month."""
    if count not in (1, 2, 3):
        raise TaxInputError("quotas must be 1, 2 or 3")
    if count > 1 and tax < 2000:
        raise TaxInputError("tax below R$ 2,000.00 must be paid in a single quota")
    if count > 1 and tax / count < 1000:
        raise TaxInputError("no quota may be below R$ 1,000.00; use fewer quotas")
    # Quota 1: no interest. Quota 2: 1% of the payment month. Quota 3: Selic of the
    # second month after the quarter plus 1% of the payment month.
    interest = [ZERO, Decimal(1), selic_second_month + 1]
    share = money(tax / count)
    rows = []
    for index in range(count):
        principal = share if index < count - 1 else tax - share * (count - 1)
        charge = money(principal * interest[index] / HUNDRED)
        rows.append({"quota": index + 1, "principal": money(principal), "interest_percent": interest[index],
                     "interest": charge, "total": money(principal) + charge})
    return {"tax": money(tax), "quotas": rows, "total_paid": sum((r["total"] for r in rows), ZERO),
            "note": "Compute IRPJ and CSLL separately. A quota paid after its due date also needs `late`."}


def late(principal: Decimal, due: date, paid: date, selic_accumulated: Decimal) -> dict:
    """Late fine and interest of a federal tax (Lei 9.430 art. 61)."""
    if paid < due:
        raise TaxInputError("payment date is before the due date")
    days = (paid - due).days
    fine_pct = min(Decimal("0.33") * days, Decimal(20))
    months_apart = (paid.year - due.year) * 12 + paid.month - due.month
    if months_apart < 2 and selic_accumulated:
        raise TaxInputError("no Selic month lies between the due month and the payment month; use 0")
    if months_apart >= 2 and not selic_accumulated:
        raise TaxInputError(f"inform the Selic of the {months_apart - 1} month(s) between due and payment months")
    interest_pct = selic_accumulated + 1 if months_apart else ZERO
    fine = money(principal * fine_pct / HUNDRED)
    interest = money(principal * interest_pct / HUNDRED)
    return {"days_late": days, "fine_percent": fine_pct, "fine": fine, "interest_percent": interest_pct,
            "interest": interest, "total": money(principal) + fine + interest,
            "note": "Selic input = sum of the monthly rates from the month after the due date to the month "
                    "before payment. Same-month payment is shown without interest; confirm in Sicalc."}


def simples_table(year: int, annex: str) -> list:
    """Brackets of an annex for a calendar year the tables were checked for."""
    if 2018 <= year <= 2026:
        return SIMPLES[annex]
    if year in (2027, 2028):
        return SIMPLES[annex][:5] + [(SIMPLES_SIXTH_2027[annex], SIMPLES[annex][5][1])]
    raise TaxInputError(f"Simples tables were not checked for {year}")


def simples(year: int, annex: str, rbt12: Decimal, month_revenue: Decimal, payroll12=None) -> dict:
    """Effective rate and DAS of one ordinary domestic revenue stream."""
    if rbt12 <= 0:
        raise TaxInputError("RBT12 must be positive; a company in its first year needs the pro-rata rule")
    if rbt12 > SIMPLES_CEILINGS[-1]:
        raise TaxInputError("RBT12 above R$ 4.8 million: exclusion rules apply, not this calculation")
    factor = None
    if annex == "factor-r":
        if payroll12 is None:
            raise TaxInputError("factor-r needs --payroll12 (salaries, pro-labore, CPP and FGTS, 12 months)")
        factor = payroll12 / rbt12
        annex = "III" if factor >= Decimal("0.28") else "V"
    bracket = next(i for i, top in enumerate(SIMPLES_CEILINGS) if rbt12 <= top)
    nominal, deduct = simples_table(year, annex)[bracket]
    effective = (rbt12 * Decimal(nominal) / HUNDRED - deduct) / rbt12
    result = {"year": year, "annex": annex, "bracket": bracket + 1, "nominal_percent": Decimal(nominal),
              "effective_percent": (effective * HUNDRED).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
              "das": money(month_revenue * effective),
              "note": "Ordinary domestic revenue only: no export, ICMS-ST, monophasic, withheld ISS or "
                      "sublimit case. PGDAS-D is the official calculation."}
    if rbt12 > SIMPLES_CEILINGS[4]:
        result["warning"] = "RBT12 above R$ 3.6 million: ICMS/ISS leave the DAS and the sublimit rules apply."
    if year == 2027:
        result["note_2027"] = ("January and February: no guidance was found on the annex and tables while IPI and "
                               "PIS/Cofins continue; confirm in PGDAS-D.")
    if factor is not None:
        result["factor_r"] = factor.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        result["payroll12_needed_for_annex_iii"] = money(rbt12 * Decimal("0.28"))
    return result


def dividends(month_total: Decimal, annual_income=None) -> dict:
    """10% withholding on one month's profits from one company to one resident individual."""
    withheld = money(month_total * Decimal("0.10")) if month_total > 50000 else ZERO
    result = {"withholding": withheld, "net": money(month_total) - withheld,
              "note": "Sum every payment of the month from the same company to the same person. Profits "
                      "earned up to 2025 and approved in time follow the transition rule."}
    if annual_income is not None:
        rate = min(max(annual_income / Decimal(60000) - 10, ZERO), Decimal(10))
        result["minimum_tax_rate_percent"] = rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        result["minimum_tax_note"] = "Rate only: the amount due subtracts tax already paid and the company-level reducer."
    return result


def activity_value(text: str) -> tuple:
    name, sep, value = text.partition("=")
    if not sep:
        raise argparse.ArgumentTypeError("use activity=value, for example services=300000")
    return name, amount(value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("presumido", help="quarterly IRPJ and CSLL under lucro presumido")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--quarter", type=int, required=True)
    p.add_argument("--revenue", type=activity_value, action="append", required=True,
                   metavar="ACTIVITY=VALUE", help=f"one of {', '.join(ACTIVITIES)}; repeatable")
    p.add_argument("--other-income", type=amount, default=ZERO, help="financial income and capital gains (100%% taxed)")
    p.add_argument("--irrf", type=amount, default=ZERO, help="income tax withheld at source")
    p.add_argument("--csll-withheld", type=amount, default=ZERO)
    p.add_argument("--limit", type=amount, default=QUARTER_LIMIT,
                   help="limit available this quarter: 1250000 plus what earlier quarters of the year left unused")
    p.add_argument("--csll-limit", type=amount, help="only when it differs from --limit (2026)")
    p.add_argument("--csll-uplift", type=amount, help="percent, overrides the built-in rule")
    p.add_argument("--months", type=int, default=3, help="months of activity in the quarter")

    p = sub.add_parser("quotas", help="split a quarterly IRPJ or CSLL amount into quotas")
    p.add_argument("--tax", type=amount, required=True)
    p.add_argument("--count", type=int, default=3)
    p.add_argument("--selic-second-month", type=amount, required=True,
                   help="Selic %% of the second month after the quarter (November for Q3)")

    p = sub.add_parser("late", help="late fine and interest")
    p.add_argument("--principal", type=amount, required=True)
    p.add_argument("--due", type=date.fromisoformat, required=True)
    p.add_argument("--paid", type=date.fromisoformat, required=True)
    p.add_argument("--selic-accumulated", type=amount, required=True,
                   help="sum of the monthly Selic %% strictly between the due month and the payment month")

    p = sub.add_parser("simples", help="effective rate and DAS")
    p.add_argument("--year", type=int, required=True, help="calendar year of the month assessed")
    p.add_argument("--annex", choices=[*SIMPLES, "factor-r"], required=True)
    p.add_argument("--rbt12", type=amount, required=True,
                   help="gross revenue of 12 months: up to 2026 those before the month assessed; "
                        "from 2027 those before the month that precedes it")
    p.add_argument("--month-revenue", type=amount, required=True)
    p.add_argument("--payroll12", type=amount, help="payroll with charges, same 12 months as --rbt12")

    p = sub.add_parser("dividends", help="withholding on distributed profits")
    p.add_argument("--month-total", type=amount, required=True)
    p.add_argument("--annual-income", type=amount)
    return parser


def run(args: argparse.Namespace) -> dict:
    if args.command == "presumido":
        revenue: dict = {}
        for name, value in args.revenue:
            revenue[name] = revenue.get(name, ZERO) + value
        return presumido(args.year, args.quarter, revenue, args.other_income, args.irrf,
                         args.csll_withheld, args.limit, args.csll_limit, args.csll_uplift, args.months)
    if args.command == "quotas":
        return quotas(args.tax, args.count, args.selic_second_month)
    if args.command == "late":
        return late(args.principal, args.due, args.paid, args.selic_accumulated)
    if args.command == "simples":
        return simples(args.year, args.annex, args.rbt12, args.month_revenue, args.payroll12)
    return dividends(args.month_total, args.annual_income)


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = run(args)
    except TaxInputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, default=str, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
