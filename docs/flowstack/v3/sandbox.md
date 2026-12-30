# Sandbox catalog check and independent acceptance

The management command requires an explicit provider and read opt-in. Keep it out of startup, migrations and routine CI. No real credentials or provider responses were used to qualify this implementation. The read-only command tests replace the HTTPS transport. The bilingual [customer journey](../../../saas/checkout_fixture.py) separately executes the official Stripe SDK with a controlled transport. It inspects the outgoing line item, proration request and cancellation operation. Both gateways still require real sandbox verification.

## Controlled reads

In an authorized isolated Django environment, configure the selected test API key, endpoint secret, sandbox mode and catalog mappings described in [billing](billing.md). Do not put credentials or price IDs in the command line. Disable HTTP tracing. Use the installed project settings and an approved secret store. The following commands are examples for a separately authorized sandbox session.

```sh
python -B -m django check_sandbox --settings=saas.settings --provider stripe --read-prices --require-complete
python -B -m django check_sandbox --settings=saas.settings --provider paddle --read-prices --require-complete
```

The default checks only the configured subset. Zero prices fail. With `--require-complete`, a missing offer fails before any request. A successful result such as 1/6 covers one configured offer only. No IDs, keys, headers or raw service responses belong in evidence. Errors report the public slot or a configuration failure. A transport or authorization error needs investigation in the approved sandbox. No redirects or automatic retries are followed.

Only authenticated GETs for individual prices are permitted. Stripe uses its shared API hostname with a test key and requires a false live-mode flag. Paddle uses its dedicated sandbox hostname and key. A successful read demonstrates access to that resource. The endpoint secret is checked for local format only. No customer, subscription, charge, transaction, session, receipt or webhook is created.

Check the same ID and an active, recurring base price in whole USD cents. Monthly Starter, Pro and Scale are 2900, 8900 and 19900. Annual amounts are ten times those values for one year. Stripe prices must use per-unit licensed billing without quantity transformation. Paddle country-specific price overrides are excluded. The [catalog](../../../tools/economics.py) is provisional. Taxes, trial periods, discounts, regional currency conversion, product eligibility and payout amounts require separate review.

## Independent sandbox acceptance

1. A second reviewer compares the public plan table with six provider dashboard entries per selected provider, verifies that the environment is isolated and checks the contractual right to sell the product. Record the revision, timestamp, provider, public slots and pass counts only.
2. Run the read check. Change a mocked price locally and confirm a failing exit. Run the offline suite with `python -B -m django test saas.test_sandbox --settings=saas.test_settings`. Keep API read evidence distinct from offline results.
3. With separate approval for test writes, use synthetic accounts and the provider's test checkout instruments. Verify monthly and annual terms, localized totals, promotion handling, cancellation and abandoned checkout recovery. Check that redirect alone never grants access.
4. Verify signed event delivery, replay, stale notifications, failed renewal, grace, payment recovery, upgrades, downgrade limits, proration, cancellation and reactivation. Reconcile invoices by currency against the hosted portal and the application ledger. Confirm a second workspace cannot view the first workspace's billing.
5. Record failures and stop activation if discrepancies remain. Never attach bearer links, customer data or private fixture credentials. Production approval is a separate decision.

Official references checked 2026-12-30 include [Stripe keys](https://docs.stripe.com/keys), [Stripe price retrieval](https://docs.stripe.com/api/prices/retrieve), [Paddle sandbox](https://developer.paddle.com/sdks/sandbox/), [Paddle authentication](https://developer.paddle.com/api-reference/about/authentication/) and [Paddle price retrieval](https://developer.paddle.com/api-reference/prices/get-price/).
