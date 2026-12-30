"""No network. The transport is replaced before any command invocation."""
from io import StringIO
import json
import os
import secrets
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from . import billing
from .management.commands import check_sandbox as check


class SandboxChecks(SimpleTestCase):
    def setUp(self):
        self.output = StringIO()
        self.env = {"FLOW_BILLING_MODE": "sandbox"}
        for cls in (billing.Stripe, billing.Paddle):
            ns = "FLOW_" + cls.name
            self.env[ns + "_KEY"] = cls.key_prefix + secrets.token_hex(24)
            self.env[ns + "_WEBHOOK_SECRET"] = cls.hook_prefix + secrets.token_hex(20)
        self.env["FLOW_STRIPE_PRICE_STARTER_MONTHLY"] = "price_example"
        self.env["FLOW_PADDLE_PRICE_SCALE_ANNUAL"] = "pri_example"
        self.enterContext(patch.dict(os.environ, self.env, clear=True))
        self.https = self.enterContext(patch.object(check, "HTTPSConnection"))
        self.conn = self.https.return_value
        self.reply = self.conn.getresponse.return_value
        self.reply.status = 200
        self.stripe = dict(id="price_example", object="price", active=True, livemode=False,
                           type="recurring", billing_scheme="per_unit", currency="usd",
                           unit_amount=2900, unit_amount_decimal="2900",
                           recurring=dict(interval="month", interval_count=1, usage_type="licensed"))
        self.paddle = dict(id="pri_example", status="active", unit_price_overrides=[],
                           billing_cycle=dict(interval="year", frequency=1),
                           unit_price=dict(currency_code="USD", amount="199000"))

    def run_check(self, provider="stripe", **kwargs):
        return call_command("check_sandbox", provider=provider, stdout=self.output,
                            stderr=self.output, read_prices=True, **kwargs)

    def test_opt_in_and_configuration_precede_transport(self):
        with self.assertRaises(CommandError):
            call_command("check_sandbox", provider="stripe")
        with self.assertRaises(CommandError):
            self.run_check(require_complete=True)
        for key, value in (("FLOW_BILLING_MODE", "live"), ("FLOW_STRIPE_KEY", "invalid"),
                           ("FLOW_STRIPE_PRICE_PRO_MONTHLY", "price_example"),
                           ("FLOW_STRIPE_PRICE_STARTER_MONTHLY", "price_a/b")):
            with patch.dict(os.environ, {key: value}), self.assertRaises(CommandError):
                self.run_check()
        self.https.assert_not_called()

    def test_stripe_read_only(self):
        self.reply.read.return_value = json.dumps(self.stripe).encode()
        self.assertIn("1/6", self.run_check())
        self.https.assert_called_once_with("api.stripe.com", timeout=6)
        self.assertEqual(self.conn.request.call_args.args, ("GET", "/v1/prices/price_example"))
        self.assertNotIn("price_example", self.output.getvalue())
        self.conn.close.assert_called_once()

    def test_paddle_annual_read_only(self):
        self.reply.read.return_value = json.dumps({"data": self.paddle}).encode()
        self.assertIn("1/6", self.run_check("paddle"))
        self.https.assert_called_once_with("sandbox-api.paddle.com", timeout=6)
        self.assertEqual(self.conn.request.call_args.args, ("GET", "/prices/pri_example"))
        for changes in (dict(status="archived"), dict(id="pri_other"),
                        dict(unit_price={"currency_code": "GBP", "amount": "199000"}),
                        dict(billing_cycle={"frequency": 2, "interval": "year"}),
                        dict(unit_price_overrides=[{}])):
            row = dict(self.paddle, **changes)
            self.reply.read.return_value = json.dumps({"data": row}).encode()
            with self.assertRaises(CommandError):
                self.run_check("paddle")

    def test_mismatch_and_test_boundary(self):
        for changes in (dict(active=False), dict(livemode=True), dict(id="price_other"),
                        dict(currency="eur"), dict(unit_amount=2901),
                        dict(recurring=dict(self.stripe["recurring"], interval="year")),
                        dict(recurring=dict(self.stripe["recurring"], interval_count=True))):
            self.reply.read.return_value = json.dumps(dict(self.stripe, **changes)).encode()
            with self.assertRaises(CommandError):
                self.run_check()
        self.assertEqual(self.output.getvalue(), "")

    def test_failure_output_is_redacted(self):
        self.reply.status = 302
        with self.assertRaises(CommandError):
            self.run_check()
        self.reply.read.assert_not_called()
        self.reply.status = 200
        self.reply.read.return_value = b"x" * (check.MAX_REPLY + 1)
        with self.assertRaises(CommandError):
            self.run_check()
        self.conn.request.side_effect = OSError(self.env["FLOW_STRIPE_KEY"] + " price_example")
        with self.assertRaises(CommandError) as err:
            self.run_check()
        text = str(err.exception) + self.output.getvalue()
        self.assertNotIn("price_example", text)
        self.assertNotIn(self.env["FLOW_STRIPE_KEY"], text)
        self.assertTrue(err.exception.__suppress_context__)

    def test_provisional_amounts(self):
        self.assertEqual({k: v[0] for k, v in check.EXPECTED.items()}, {
            ("starter", "monthly"): 2900, ("starter", "annual"): 29000,
            ("pro", "monthly"): 8900, ("pro", "annual"): 89000,
            ("scale", "monthly"): 19900, ("scale", "annual"): 199000})
