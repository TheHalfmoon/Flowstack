"""Offline price and capacity screen. Run python -B -m tools.economics_v31."""
import csv
from fractions import Fraction as F
from math import ceil, floor
import sys
from typing import NamedTuple

from tools.economics import MIX, PLANS, RATES, TARGET_MARGIN


class Load(NamedTuple):
    lookup_use: F
    research_use: F
    posts_per_lookup: int
    inference_share: F
    media_share: F
    retry_fraction: F
    refund_fraction: F
    support_multiplier: F


# Explicit stress inputs. The app has no unlimited paid AI or media entitlement.
LOADS = {
    "typical": Load(F(".4"), F(".02"), 1, F(".25"), F(".01"), F(".02"), F(".02"), F(1)),
    "heavy": Load(F(".85"), F(".25"), 3, F(".4"), F(".05"), F(".08"), F(".03"), F("1.5")),
    "maximum": Load(F(1), F(1), 10, F(1), F(".1"), F(".2"), F(".05"), F("2.5")),
    "capped": Load(F(1), F(1), 1, F(0), F(0), F(".05"), F(".02"), F(1)),
}
SENSITIVITY = {
    "ten_posts": LOADS["typical"]._replace(posts_per_lookup=10),
    "support_double": LOADS["typical"]._replace(support_multiplier=F(2)),
    "ten_pct_refunds": LOADS["typical"]._replace(refund_fraction=F(".10")),
    "retry_20pct": LOADS["typical"]._replace(retry_fraction=F(".20")),
    "all_research_ai": LOADS["typical"]._replace(inference_share=F(1)),
}
SIZES = (100, 1000, 10000, 100000)
# Research/day, API, MCP, reports, exports, retention days, rows.
CAPS = {"Starter": (100, 500, 250, 31, 5, 30, 1000),
        "Pro": (500, 3000, 1500, 124, 20, 90, 5000),
        "Scale": (1500, 12000, 5000, 372, 60, 180, 10000)}

POST = F(".005")
POST_CAP = 3_000_000
INFERENCE = (1400 * F(".75") + 250 * F("4.50")) / 1_000_000
GB_SECOND = F(".0000166667")
REQUEST = F(".20") / 1_000_000
VIDEO = 40 * GB_SECOND + REQUEST + F(".010") * F(".09")
FIXED = 30
COSTS = ("data", "ai", "media", "storage", "compute", "bandwidth", "email",
         "retries", "support", "payments")


def workload(plan, load, annual=False, route="Paddle"):
    if route not in ("Paddle", "StripeUS"):
        raise ValueError("unknown price reference")
    research_day, api, mcp, reports, exports, days, rows = CAPS[plan.tier]
    lookups = plan.lookups * load.lookup_use
    research = 30 * research_day * load.research_use
    posts = lookups * load.posts_per_lookup
    calls = research * load.inference_share
    videos = lookups * load.media_share
    # Cross-surface operations consume research too. Count each execution once.
    operations = lookups + research + reports
    rate, flat = RATES[route]
    months = 12 if annual else 1
    gross = F(plan.price * (10 if annual else 1), months)
    retained = gross * (1 - load.refund_fraction)
    # 0.25 GB for 250 ms, 100 ms DB compute, 50 KB result per operation.
    compute = operations * (F(".0625") * GB_SECOND + REQUEST + F(".106") / 36000)
    bandwidth = operations * F(".00005") * F(".09")
    ai, media = calls * INFERENCE, videos * VIDEO
    # Retry assumes the same X resources within a UTC day.
    retries = (compute + bandwidth + ai + media) * load.retry_fraction
    return dict(
        mrr=gross, refunds=gross-retained, net_sales=retained, lookups=lookups,
        research=research, api=api*load.research_use, mcp=mcp*load.research_use,
        reports=reports, exports=exports*load.research_use, posts=posts, ai_jobs=calls,
        media_jobs=videos, data=posts*POST, ai=ai, media=media,
        storage=rows*F(".0001")*F(".35"), compute=compute, bandwidth=bandwidth,
        email=(reports + 8*plan.seats)*F(".0001"), retries=retries,
        support=(4 + 2*plan.seats)*F(".50")*load.support_multiplier,
        payments=gross*rate + flat/months,
        storage_limited_tracks=min(plan.targets, rows//days, plan.lookups//30),
        full_monitoring_lookups=30*plan.targets, lookups_left_if_daily=plan.lookups-30*plan.targets,
    )


def scenario(accounts, case, annual=False, route="Paddle", tier="mix"):
    if type(accounts) is not int or accounts <= 0 or accounts % sum(MIX):
        raise ValueError("whole ten-account cohorts required")
    load = LOADS[case] if case in LOADS else SENSITIVITY[case]
    mix = MIX if tier == "mix" else tuple(int(p.tier == tier) for p in PLANS)
    if not sum(mix):
        raise ValueError("unknown tier")
    units = [workload(p, load, annual, route) for p in PLANS]
    data = {k: sum(w*u[k] for w, u in zip(mix, units)) * (accounts // sum(mix))
            for k in units[0]}
    direct = sum(data[k] for k in COSTS) + FIXED
    profit = data["net_sales"] - direct
    budget = data["net_sales"] * (1-TARGET_MARGIN) - direct
    rate, flat = RATES[route]
    flat_bill = flat * accounts / (12 if annual else 1)
    required = (direct - data["payments"] + flat_bill) / (
        (1 - load.refund_fraction) * (1-TARGET_MARGIN) - rate)
    # Hold other costs constant. The two resource ceilings are alternatives.
    post_budget = budget + data["data"]
    ai_budget = budget + data["ai"] * (1 + load.retry_fraction)
    post_limit = floor(post_budget / POST / accounts) if post_budget >= 0 else None
    ai_limit = floor(ai_budget / (INFERENCE * (1+load.retry_fraction)) / accounts) if ai_budget >= 0 else None
    return dict(case=case, accounts=accounts, tier=tier, rate_card=route, annual=annual,
                **data, fixed=FIXED, cogs=direct, gross_profit=profit,
                margin_pct=profit*100/data["net_sales"], arr=data["mrr"]*12,
                usd_per_account=direct/accounts, post_cap_exceeded=data["posts"] > POST_CAP,
                max_posts_each=post_limit, max_ai_jobs_each=ai_limit,
                quota_posts_each=POST_CAP//accounts,
                practical_posts_each=None if post_limit is None else min(post_limit, POST_CAP//accounts),
                floor_list_usd=F(ceil(required * (F(12, 10) if annual else 1) * 100 / accounts), 100))


def rows():
    for case in LOADS:
        for annual in (False, True):
            for count in SIZES:
                yield scenario(count, case, annual)
            for plan in PLANS:
                yield scenario(100, case, annual, tier=plan.tier)
    for count in SIZES:
        yield scenario(count, "typical", route="StripeUS")
    for case in SENSITIVITY:
        yield scenario(100, case)


def report(stream):
    writer = csv.DictWriter(stream, fieldnames=list(next(rows())), lineterminator="\n")
    writer.writeheader()
    for row in rows():
        writer.writerow({k: ("infeasible" if v is None else
                              f"{float(v):.4f}" if isinstance(v, F) else v)
                         for k, v in row.items()})


if __name__ == "__main__":
    report(sys.stdout)
