# Hosted subscription adapters

Sandbox implementation, 2026-12-30. No account provisioning, merchant approval, real checkout, outbound email, production API or payout is evidenced. The [route assessment](economics/payments.md) keeps product and jurisdiction approval separate from technical compatibility. Paddle's acceptable use review remains an explicit blocker even if every sandbox check passes.

## Interface

|POST route|Form or headers|Behavior|
|---|---|---|
|`/app/<workspace_id>/checkout/`|`provider` stripe (default) or paddle, `plan` starter, pro or scale, `interval` monthly or annual|Authenticated owner starts a hosted checkout from trial, expired or canceled state. A repeated request for the same price reopens a pending session when possible.|
|`/app/<workspace_id>/portal/`|`action` manage (default), change, cancel or resume. Change takes the same plan and interval.|Manage opens the hosted customer portal for the bound customer. Change updates a single base price and requests immediate proration. Cancel schedules period-end cancellation. Resume removes a pending cancellation. A completed cancellation requires a new checkout.|
|`/billing/hooks/<provider>/`|Raw signed JSON. Stripe-Signature or Paddle-Signature.|Only this endpoint is CSRF exempt. Signature verification precedes reconciliation. Accepted deliveries return 204. A redirect has no authority to grant access.|

Owners need workspace billing permission. Preserve Django CSRF validation on checkout and portal. Submit the session CSRF token with both forms. The app trial is local and ends on conversion. The subscription quantity is always one workspace. Seat limits and usage allowances belong to the entitlement ledger. No automatic per-seat or metered charges are sent. Enterprise is excluded from self-service checkout and plan changes.

## Configuration

Billing stays disabled unless `FLOW_BILLING_MODE=sandbox` and the selected test keys and endpoint secret are present. Set `FLOW_BILLING_ORIGIN` to a trusted HTTPS origin without a path. Stripe returns to `/app/<workspace_id>/`. Only the configured provider checkout and customer portal destinations can receive redirects. Use dedicated isolated test accounts with no other storefronts or shared customers.

- Stripe uses `FLOW_STRIPE_KEY`, `FLOW_STRIPE_WEBHOOK_SECRET` and the official Python SDK 17.2.0 v1 client. Configure snapshot events for 2026-12-16.endive. Checkout enables hosted promotion codes. Configure the portal to permit payment method updates and invoice downloads. Restrict any portal plan switching to the approved catalog. Stripe can require additional customer authentication. A failed immediate change must be resolved through the provider before retry.
- Paddle uses `FLOW_PADDLE_KEY` and `FLOW_PADDLE_WEBHOOK_SECRET`. The adapter sends v1 requests only to `https://sandbox-api.paddle.com` with redirects disabled. Set `FLOW_PADDLE_CHECKOUT_URL` to an approved HTTPS checkout page without a query. That page must load the sandbox Paddle.js checkout for the returned `_ptxn`, support the intended discount controls and provide its own safe return navigation. Provisioning this page and hosted portal settings remains an external dependency. A gateway redirect alone cannot complete the flow.
- Map provider price IDs using `FLOW_<PROVIDER>_PRICE_<PLAN>_<INTERVAL>`, all uppercase, for example `FLOW_STRIPE_PRICE_PRO_MONTHLY`. Only configured prices are selectable. A duplicate mapping disables that provider. Review amount, USD currency, recurrence, offer terms, tax and discount settings in each isolated catalog before testing. The app cannot attest the commercial amounts from opaque IDs alone.
- Keep credentials in the test environment. Never print them, retain raw notifications, log portal URLs or use customer contact details in test fixtures. Production credentials are unsupported.

## Reconciliation

Stripe subscriptions use Checkout completion, customer subscription created/updated/deleted/paused/resumed and invoice paid/payment_failed. Paddle uses transaction completed/payment_failed and subscription created/updated/activated/canceled/paused/resumed/past_due/trialing. Require synchronized clocks. The Stripe SDK checks the raw body with 300 seconds of tolerance, also bounded against future timestamps. Paddle validates the documented timestamp and HMAC over the unmodified body with five seconds of tolerance.

A new relationship requires the exact pending checkout ID or transaction ID recorded under an owner lock. Later events resolve by provider and subscription. A customer and subscription can each belong to only one workspace per provider. Matching event IDs with identical body digests are idempotent. Conflicts, unknown prices and mismatched customers fail closed. For eligible events, a fresh authenticated subscription read controls plan, access state and term. Subscription objects from incoming JSON never directly grant access. Older events can reconcile separate invoices without rolling back current access. Equal timestamps trigger another provider read. An admin suspension takes precedence. Replay a fresh verified state after manually lifting a suspension.

The first transition from active or canceling to past due allows three days of grace. Repeated failures cannot extend that window. Paid recovery is subject to current subscription status. Provider pauses map to unpaid. The app does not extend access on browser return or grant a new grace period on an incomplete first payment.

`Invoice` records the provider's document ID, timestamp, lowercase currency, paid or failed status and minor-unit amount. Stripe uses amount paid or amount due. Paddle records transaction grand total after credits, before payments. Sum only paid records by currency for a gross billing indicator. Amounts may include tax and are unsuitable for net revenue, MRR or settlement accounting. Hosted receipts, refunds, disputes, credit notes and payout reconciliation need independent verification. Store neither card details nor hosted document bearer links.

## Acceptance and remaining work

Run `python -B manage.py test saas.test_billing` in the integrated Django application. Offline request doubles exercise official client boundaries and signed fixture transitions. Require authorized sandbox evidence for both providers covering successful and abandoned checkout, discounts, payment authentication, tax invoices, receipts, renewal, simultaneous portal changes, grace expiry, retry, cancellation and event redelivery. Check localization and downgrade handling for over-limit teams.

Invalid requests return 400, unmatched or conflicting state 409, unavailable sandbox 503 and failed provider calls 502. An invoice can arrive before checkout completion. Allow a provider retry after binding. Reconcile unbound, permanently failed, stale or ambiguous writes against provider records before any manual retry. A changed checkout choice or abandoned Paddle draft may need operator reconciliation. No cross-provider migration or automatic cancellation of a pending draft is implemented.

Synchronous provider calls under database locks simplify ordering in this sandbox. Timeouts, process interruption, provider delivery deadlines and SQLite concurrency preclude a production reliability claim. Before activation, require a durable inbox, asynchronous retries, outbound idempotency and reconciliation of remote successes after local rollback. Test row locks against Postgres, enforce request size at ingress, measure latency and redact logs. No deployment or merchant activation follows from these tests.

## Official references

- Stripe [Checkout](https://docs.stripe.com/api/checkout/sessions/create), [portal](https://docs.stripe.com/api/customer_portal/sessions/create), [subscriptions](https://docs.stripe.com/api/subscriptions/update), [subscription periods](https://docs.stripe.com/api/subscriptions/object), [invoice parent](https://docs.stripe.com/api/invoices/object), [signature verification](https://docs.stripe.com/webhooks/signature) and [SDK](https://pypi.org/project/stripe/17.2.0/).
- Paddle [sandbox](https://developer.paddle.com/sdks/sandbox/), [keys](https://developer.paddle.com/api-reference/about/authentication/), [transactions](https://developer.paddle.com/api-reference/transactions/create-transaction/), [portal](https://developer.paddle.com/api-reference/customer-portals/create-customer-portal-session/), [updates](https://developer.paddle.com/api-reference/subscriptions/update-subscription/), [cancellation](https://developer.paddle.com/api-reference/subscriptions/cancel-subscription/), [signature verification](https://developer.paddle.com/webhooks/about/signature-verification/) and [completed transaction data](https://developer.paddle.com/webhooks/transactions/transaction-completed/).
