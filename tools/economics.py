"""Run with python -B tools/economics.py for monthly scenarios in CSV.

Planning estimates only. Inputs, scope and tariff sources are in
docs/flowstack/v3/economics/README.md. No network or billing integration.
"""
import csv
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction as F
from math import ceil
import sys
from typing import NamedTuple


class Plan(NamedTuple):
    tier: str
    price: int
    targets: int
    lookups: int
    seats: int


PLANS = (
    Plan("Starter", 29, 5, 250, 1),
    Plan("Pro", 89, 20, 1000, 3),
    Plan("Scale", 199, 60, 3000, 10),
)
MIX = (6, 3, 1)
SIZES = (10, 100, 1000, 10000, 100000)
FIXED_SERVICE = 30
OPERATING = 6000
TARGET_MARGIN = F("0.70")


class Case(NamedTuple):
    use: F = F("0.4")
    source: F = F("0.002")
    annual: bool = False
    support: int = 1
    ai: int = 1
    route: str = "Paddle"
    calls: int = 1


BASE = Case()
FULL = Case(use=F(1))
CASES = {
    "base": BASE,
    "annual": BASE._replace(annual=True),
    "full": FULL,
    "full_annual": FULL._replace(annual=True),
    "data_10x": BASE._replace(source=F("0.02")),
    "calls_3x": FULL._replace(calls=3),
    "ai_5x": BASE._replace(ai=5),
    "support_3x": BASE._replace(support=3),
    "US_domestic": BASE._replace(route="StripeUS"),
    "international": BASE._replace(route="Lemon"),
    "stress": Case(F(1), F("0.02"), True, 3, 5, "Lemon", 3),
}
RATES = {
    "Paddle": (F("0.05"), F("0.50")),
    "StripeUS": (F("0.036"), F("0.30")),
    "Lemon": (F("0.07"), F("0.50")),
}
COSTS = ("payment", "data", "ai", "db_storage", "video", "bandwidth",
         "email", "monitoring", "support", "compute")


def unit(plan, case):
    """One paying account, presuming one workspace and all seats activated."""
    if not (0 < case.use <= 1 and case.source >= 0 and case.calls >= 1
            and case.ai >= 0 and case.support >= 0):
        raise ValueError("Invalid demand or unit assumptions")
    months, charge = (12, 10 * plan.price) if case.annual else (1, plan.price)
    pct, flat = RATES[case.route]
    lookups = plan.lookups * case.use
    checks = 30 * plan.targets
    events = checks + lookups
    values = dict(
        mrr=F(charge, months), targets=plan.targets, seats=plan.seats,
        lookups=lookups, checks=checks, calls=events * case.calls,
        payment=(pct * charge + flat) / months,
        data=events * case.calls * case.source,
        ai=lookups * F("0.005") * case.ai,
        db_storage=events * F("0.0001") * F("0.35"),
        video=lookups * F("0.1") * F("0.02"),
        bandwidth=lookups * F("0.005") * F("0.09"),
        email=8 * plan.seats * F("0.0001"),
        monitoring=checks * F("0.0002"),
        support=(4 + plan.seats * 2) * F("0.50") * case.support,
        compute=events * F("0.0005"),
    )
    values["variable"] = sum(values[k] for k in COSTS)
    values["contribution"] = values["mrr"] - values["variable"]
    return values


def break_even(contribution, fixed):
    """First profitable or flat account count for linear unit economics."""
    return ceil(F(fixed) / contribution) if contribution > 0 else None


def scenario(count, case=BASE, mix=MIX):
    """Counts must preserve the exact mix. Break-even counts are whole cohorts."""
    if (type(count) is not int or count < 1 or len(mix) != len(PLANS)
            or any(type(w) is not int or w < 0 for w in mix)
            or not sum(mix) or count % sum(mix)):
        raise ValueError("Require complete positive cohorts")
    block = sum(mix)
    units = [unit(plan, case) for plan in PLANS]
    totals = {k: sum(u[k] * w for u, w in zip(units, mix)) * (count // block)
              for k in units[0]}
    totals["arr"] = totals["mrr"] * 12
    totals["service_floor"] = FIXED_SERVICE
    totals["cogs"] = totals["variable"] + FIXED_SERVICE
    totals["gross_profit"] = totals["mrr"] - totals["cogs"]
    totals["margin_pct"] = totals["gross_profit"] * 100 / totals["mrr"]
    totals["operating_result"] = totals["gross_profit"] - OPERATING
    totals["cost_per_account"] = totals["cogs"] / count
    totals["cost_per_target"] = totals["cogs"] / totals["targets"]
    totals["data_per_account"] = totals["data"] / count
    totals["data_per_target"] = totals["data"] / totals["targets"]
    totals["watch_data_per_target"] = case.calls * 30 * case.source
    totals["source_limit_usd"] = (
        totals["mrr"] * (1 - TARGET_MARGIN) - totals["cogs"] + totals["data"]
    ) / totals["calls"]
    per_block = totals["contribution"] * block / count
    for key, fixed in (("gross_be", FIXED_SERVICE), ("operating_be", FIXED_SERVICE + OPERATING)):
        groups = break_even(per_block, fixed)
        totals[key] = groups * block if groups is not None else None
    return totals


def rows():
    for name, case in CASES.items():
        for count in SIZES:
            yield dict(case=name, tier="mix", accounts=count, **scenario(count, case))
        for i, plan in enumerate(PLANS):
            tier = tuple(int(j == i) for j in range(len(PLANS)))
            yield dict(case=name, tier=plan.tier, accounts=100, **scenario(100, case, tier))


def format_cell(key, value):
    if value is None:
        return "none"
    if not isinstance(value, F):
        return value
    decimal = Decimal(value.numerator) / Decimal(value.denominator)
    precision = "0.000001" if key == "source_limit_usd" else "0.01"
    return str(decimal.quantize(Decimal(precision), rounding=ROUND_HALF_UP))


def report(stream):
    writer = csv.DictWriter(stream, fieldnames=list(next(rows())), lineterminator="\n")
    writer.writeheader()
    for row in rows():
        writer.writerow({k: format_cell(k, v) for k, v in row.items()})


if __name__ == "__main__":
    report(sys.stdout)
