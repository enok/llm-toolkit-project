#!/usr/bin/env python3
"""Amounts, statutory checks and CNH points for Brazilian traffic fines.

Values and limits: CTB arts. 258, 259, 261, 281, 282 and 284 (verified 2026-12-28).
Standard library only.

  fine_calc.py --category gravissima --multiplier 3 --infraction 2026-03-02 \
      --na-issued 2026-03-20 --np-issued 2026-06-10 --due 2026-07-20
  fine_calc.py points gravissima gravissima media [--ear]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import ROUND_DOWN, Decimal
from typing import Dict, List, Optional

VALUES = {
    "leve": Decimal("88.38"),
    "media": Decimal("130.16"),
    "grave": Decimal("195.23"),
    "gravissima": Decimal("293.47"),
}
POINTS = {"leve": 3, "media": 4, "grave": 5, "gravissima": 7}
CENT = Decimal("0.01")


def amounts(category: str, multiplier: int = 1) -> Dict[str, str]:
    """Full, 20%-off and 40%-off amounts, truncated to the cent."""
    if multiplier < 1:
        raise ValueError("multiplier must be 1 or more")
    if multiplier > 1 and category != "gravissima":
        raise ValueError("only gravissima fines are multiplied")
    full = VALUES[category] * multiplier

    def cut(rate: str) -> str:
        return str((full * Decimal(rate)).quantize(CENT, rounding=ROUND_DOWN))

    return {"full": str(full), "pay_80": cut("0.80"), "pay_60": cut("0.60")}


def within(start: date, end: date, limit: int) -> Dict[str, object]:
    days = (end - start).days
    if days < 0:
        raise ValueError(f"{end} is before the infraction date {start}")
    return {"days": days, "limit": limit, "ok": days <= limit}


def points_total(categories: List[str], ear: bool = False) -> Dict[str, object]:
    """Points in one 12-month window against the art. 261 limit."""
    total = sum(POINTS[c] for c in categories)
    severe = categories.count("gravissima")
    limit = 40 if ear or severe == 0 else 30 if severe == 1 else 20
    return {"points": total, "limit": limit, "reached": total >= limit,
            "left_before_limit": max(limit - total, 0),
            "note": "list only infractions that score: one with its own suspension is "
                    "excluded (art. 259 par. 4)"}


def report(args: argparse.Namespace) -> Dict[str, object]:
    out: Dict[str, object] = {
        "amounts": amounts(args.category, args.multiplier),
        "points": POINTS[args.category],
    }
    if args.na_issued:
        out["na_30_days"] = within(args.infraction, args.na_issued, 30)
    if args.np_issued:
        limit = 360 if args.defence_filed else 180
        out["np_limit"] = within(args.infraction, args.np_issued, limit)
        if not out["np_limit"]["ok"]:
            out["np_note"] = ("lead only: the term may run from the agency's knowledge when "
                              "the infraction was not caught in the act (art. 282 par. 6-A)")
    if args.due:
        out["days_to_due"] = (args.due - args.today).days
        out["overdue"] = args.today > args.due
    return out


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["points"]:
        parser = argparse.ArgumentParser(prog="fine_calc.py points")
        parser.add_argument("categories", nargs="+", choices=sorted(POINTS))
        parser.add_argument("--ear", action="store_true", help="paid-activity driver")
        args = parser.parse_args(argv[1:])
        result = points_total(args.categories, args.ear)
    else:
        parser = argparse.ArgumentParser(prog="fine_calc.py")
        parser.add_argument("--category", required=True, choices=sorted(VALUES))
        parser.add_argument("--multiplier", type=int, default=1)
        parser.add_argument("--infraction", type=date.fromisoformat)
        parser.add_argument("--na-issued", type=date.fromisoformat)
        parser.add_argument("--np-issued", type=date.fromisoformat)
        parser.add_argument("--defence-filed", action="store_true")
        parser.add_argument("--due", type=date.fromisoformat)
        parser.add_argument("--today", type=date.fromisoformat, default=date.today())
        args = parser.parse_args(argv)
        if (args.na_issued or args.np_issued) and not args.infraction:
            parser.error("--na-issued and --np-issued need --infraction")
        try:
            result = report(args)
        except ValueError as exc:
            parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
