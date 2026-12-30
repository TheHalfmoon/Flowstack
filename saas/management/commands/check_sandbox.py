"""Explicit, read-only verification of a single sandbox price catalog."""
from http.client import HTTPSConnection
import json

from django.core.management.base import BaseCommand, CommandError

from saas import billing
from tools.economics import PLANS


EXPECTED = {(p.tier.lower(), cadence): (p.price * multiplier * 100, period)
            for p in PLANS
            for cadence, multiplier, period in (("monthly", 1, "month"), ("annual", 10, "year"))}
MAX_REPLY = 256 * 1024


def fetch(api, price_id):
    """Fixed HTTPS endpoints, no redirects, query parameters, cookies or proxy credentials."""
    if price_id not in api.prices:
        raise ValueError
    billing.identifier(price_id, api.price_prefix)
    if isinstance(api, billing.Stripe) and api.key.startswith("sk_test_"):
        host, path = "api.stripe.com", "/v1/prices/"
        headers = {"Stripe-Version": "2026-12-16.endive"}
    elif isinstance(api, billing.Paddle) and api.key.startswith("pdl_sdbx_apikey_"):
        host, path = "sandbox-api.paddle.com", "/prices/"
        headers = {"Paddle-Version": "1"}
    else:
        raise ValueError
    headers["Authorization"] = "Bearer " + api.key
    conn = HTTPSConnection(host, timeout=6)
    try:
        conn.request("GET", path + price_id, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError
        body = response.read(MAX_REPLY + 1)
        if len(body) > MAX_REPLY:
            raise ValueError
        payload = json.loads(body)
        return payload if api.name == "STRIPE" else payload["data"]
    finally:
        conn.close()


def matches(provider, row, price_id, slot):
    cents, interval = EXPECTED[slot]
    if row["id"] != price_id:
        return False
    if provider == "stripe":
        cycle = row["recurring"]
        return (row["object"] == "price" and row["livemode"] is False
                and row["active"] is True and row["type"] == "recurring"
                and row["billing_scheme"] == "per_unit" and row["currency"] == "usd"
                and row.get("transform_quantity") is None and row.get("custom_unit_amount") is None
                and type(row["unit_amount"]) is int and row["unit_amount"] == cents
                and row["unit_amount_decimal"] == str(cents)
                and cycle["interval"] == interval and type(cycle["interval_count"]) is int
                and cycle["interval_count"] == 1 and cycle["usage_type"] == "licensed")
    if provider == "paddle":
        cycle, unit = row["billing_cycle"], row["unit_price"]
        return (row["status"] == "active" and unit["currency_code"] == "USD"
                and unit["amount"] == str(cents) and cycle["interval"] == interval
                and type(cycle["frequency"]) is int and cycle["frequency"] == 1
                and row["unit_price_overrides"] == [])
    return False


class Command(BaseCommand):
    help = "Read only configured sandbox prices and check the provisional USD catalog."
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--provider", choices=("stripe", "paddle"), required=True)
        parser.add_argument("--read-prices", action="store_true", help="Permit sandbox price GETs")
        parser.add_argument("--require-complete", action="store_true", help="Require all six offers")

    def handle(self, *args, **options):
        provider = options.get("provider")
        if provider not in ("stripe", "paddle") or options.get("read_prices") is not True:
            raise CommandError("Choose one provider and explicitly pass --read-prices.")
        try:
            api = billing.gateway(provider)
            slots = set(api.prices.values())
            if (not slots or not slots.issubset(EXPECTED)
                    or (options.get("require_complete") and slots != set(EXPECTED))):
                raise ValueError
        except Exception:
            raise CommandError("Sandbox configuration is missing, invalid or incomplete.") from None

        # Never propagate an SDK, transport or provider error that could include sensitive data.
        for price_id, slot in api.prices.items():
            try:
                result = matches(provider, fetch(api, price_id), price_id, slot)
            except Exception:
                raise CommandError(f"{provider} {slot[0]} {slot[1]} sandbox read failed.") from None
            if not result:
                raise CommandError(f"{provider} {slot[0]} {slot[1]} sandbox price mismatch.")
        return f"{provider} sandbox prices verified {len(slots)}/{len(EXPECTED)}."
