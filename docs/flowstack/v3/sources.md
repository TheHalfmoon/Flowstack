# Source selection for the commercial service

Inspected upstream repository license and revision metadata on 2026-12-30. Each link pins the reviewed upstream head for discovery. Runtime versions come from the Python dependency file, independently of repository heads. An upstream license flag is screening evidence. It grants no service access, commercial data license or rights to enterprise subtrees. No third-party project was vendored into the hosted app.

Reviewed the Django authentication model and session handling, allauth account, provider and session URL routes, Django OAuth Toolkit resource checks and consent endpoints, the Stripe SDK checkout and event verification code, and the [Python checkout example](https://raw.githubusercontent.com/stripe-samples/checkout-single-subscription/e10502c690110040377bb05bb3916a8a19ee034b/server/python/server.py). The [Postral integration point](https://raw.githubusercontent.com/TheHalfmoon/Postral/0ddf1b80ed27c73a76512b7b58e5e1626d8e1e89/libraries/nestjs-libraries/src/chat/start.mcp.ts) uses a separate application, organizations and agent tooling. Its source stays separate. The [MCP transport reference](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/528341bdd3b0a60b68823050865b18243e6c49ac/src/mcp/server/streamable_http.py) distinguishes protocol transport from authorization.

|Candidate|License screening|Decision and operational cost|
|---|---|---|
|[supabase/supabase](https://github.com/supabase/supabase/tree/96cdb6db8cadc3425289c0d046ddf5a189b4e39d)|Apache-2.0|Alternative BaaS including additional services and operations. Keep one relational database first.|
|[keycloak/keycloak](https://github.com/keycloak/keycloak/tree/bd9c8c3e98239639343467a3f4e938ce3f244e77)|Apache-2.0|OIDC alternative. Requires administration, federation and a second runtime.|
|[better-auth/better-auth](https://github.com/better-auth/better-auth/tree/498825473a8b1482ed39ac1a1e897db96a9214c3)|MIT|Node identity alternative. Would add a separate service and session integration.|
|[goauthentik/authentik](https://github.com/goauthentik/authentik/tree/496079c21490d14785b66c6dcc2cfe42cbd6ceaa)|NOASSERTION|Mixed licenses including web assets. Defer pending component review.|
|[logto-io/logto](https://github.com/logto-io/logto/tree/0701d5ee39e9efcc31b52bc54a0667db46324ff6)|MPL-2.0|External identity alternative. MPL applies at file level. Adds auth service.|
|[zitadel/zitadel](https://github.com/zitadel/zitadel/tree/58fb60c800e740100f22638ece630eafe2872ad7)|AGPL-3.0|AGPL requires a network and distribution assessment before integration.|
|[stripe/stripe-python](https://github.com/stripe/stripe-python/tree/5cf9510ea9185b7de432a446f798707e8fa7d475)|MIT|Adopt official SDK in test mode only. Funds, pricing and billing credentials stay external.|
|[stripe-samples/checkout-single-subscription](https://github.com/stripe-samples/checkout-single-subscription/tree/e10502c690110040377bb05bb3916a8a19ee034b)|MIT|Checkout workflow reference. Use SDK calls and independent workspace binding.|
|[getlago/lago](https://github.com/getlago/lago/tree/3a56e4a8910dc379553bd8d7b9be13a45372c4e1)|AGPL-3.0|AGPL billing engine adds an additional store and process.|
|[killbill/killbill](https://github.com/killbill/killbill/tree/36c3921d0d81cdad34371925ce828382d4336764)|Apache-2.0|Apache billing service for complex contracts. Defer JVM and operational cost.|
|[openmeterio/openmeter](https://github.com/openmeterio/openmeter/tree/19ce7e5a62c9c600f8bc1b642f87f19e6767a1fd)|Apache-2.0|Dedicated metering is premature for transactional workspace quotas.|
|[polarsource/polar](https://github.com/polarsource/polar/tree/060fed58dc856c5e0c250d26f799040f26f45bd0)|Apache-2.0|External commerce service still requires commercial terms and seller eligibility.|
|[novuhq/novu](https://github.com/novuhq/novu/tree/c64acab17445c8c93094a45a6bf087364266032b)|NOASSERTION|Additional notification service and component licenses. Defer.|
|[knadh/listmonk](https://github.com/knadh/listmonk/tree/f1ab9b37b57adadedaabbf54ce4ed78e716ca8a1)|AGPL-3.0|Network copyleft and subscriber database add operational dependencies.|
|[resend/resend-python](https://github.com/resend/resend-python/tree/391011af8f69948a35bc007be85611b00b4053ca)|MIT|Provider SDK candidate after approval. SMTP can preserve portability.|
|[resend/react-email](https://github.com/resend/react-email/tree/2e4d5b85760715e20339daf534e62677e581b01d)|MIT|React email build chain duplicates server templates.|
|[chatwoot/chatwoot](https://github.com/chatwoot/chatwoot/tree/1c3094e974253d0a6641fde7590c7e8cba33a036)|NOASSERTION|Separate support deployment and enterprise restrictions. Keep first-party ticket intake.|
|[PostHog/posthog](https://github.com/PostHog/posthog/tree/91bf421c3992a75773e7b2a5194978f76b57fa22)|NOASSERTION|Mixed community and enterprise packages. Retain only first-party counters.|
|[highlight/highlight](https://github.com/highlight/highlight/tree/61b2287752997a54d2a48469f64b649883aa9f35)|NOASSERTION|Component restrictions and replay privacy require further review.|
|[grafana/grafana](https://github.com/grafana/grafana/tree/2cf42da84bb74c3831c0b04378cc24f66805f07c)|AGPL-3.0|Separate metrics UI with network license obligations. Defer.|
|[open-telemetry/opentelemetry-python](https://github.com/open-telemetry/opentelemetry-python/tree/b2fb5f13069864099672bd8f4c2cd0c4613f018c)|Apache-2.0|Open instrumentation candidate after data minimization review.|
|[temporalio/temporal](https://github.com/temporalio/temporal/tree/3d5633b060526deb3c357ed5158a7518b1004c45)|MIT|Worker orchestration service and state store exceed current job complexity.|
|[triggerdotdev/trigger.dev](https://github.com/triggerdotdev/trigger.dev/tree/33ff850594f22d5bb0303c45cc9a5be500c6e039)|Apache-2.0|Additional external automation or runtime operation. Defer.|
|[taskforcesh/bullmq](https://github.com/taskforcesh/bullmq/tree/2a6994c1c1af71bab03b5854089ea82fc1cbb603)|MIT|Requires Redis and Node workers. Defer.|
|[valkey-io/valkey](https://github.com/valkey-io/valkey/tree/50bc6883834e639c3f0ea8b94691b294e9b7878a)|BSD-3-Clause|If lock contention warrants a broker, retain notices in distributions.|
|[postgres/postgres](https://github.com/postgres/postgres/tree/8a892d6cbd1e84048456bc8f0f92b67de21dea7d)|[PostgreSQL](<https://raw.githubusercontent.com/postgres/postgres/8a892d6cbd1e84048456bc8f0f92b67de21dea7d/COPYRIGHT>)|Choose PostgreSQL. Keep copyright and permission notice with redistribution.|
|[ClickHouse/ClickHouse](https://github.com/ClickHouse/ClickHouse/tree/958dc7a2c986cc4b103131fcddfd09628da28583)|Apache-2.0|Consider only if event aggregation outgrows the measured relational path.|
|[duckdb/duckdb](https://github.com/duckdb/duckdb/tree/b9d35b2778576a838489ffd8770f54f8376ae69a)|MIT|Embedded analytical engine candidate for offline summaries.|
|[meilisearch/meilisearch](https://github.com/meilisearch/meilisearch/tree/e324d79e79413bb557f30c66eecb127ae028a6a0)|NOASSERTION|Mixed BSL enterprise and open components. Avoid additional search service.|
|[typesense/typesense](https://github.com/typesense/typesense/tree/107fca9068542f5abc12c524b359c4a9d7389b1a)|GPL-3.0|GPL distribution assessment and standalone service required.|
|[qdrant/qdrant](https://github.com/qdrant/qdrant/tree/59dc45d1027ff33546093a6448b28a53d719544b)|Apache-2.0|Vector storage not needed for exact source links and dated comparisons.|
|[nextjs/saas-starter](https://github.com/nextjs/saas-starter/tree/6e33e58b1e553a41fe22e6b941a7229a002de361)|MIT|JavaScript checkout reference. Additional runtime and separate ORM.|
|[cookiecutter/cookiecutter-django](https://github.com/cookiecutter/cookiecutter-django/tree/7f6f7e65cfe5274b917fd5b443b28af95262f1e5)|BSD-3-Clause|Considered Django defaults. No template import or generated starter.|
|[django/django](https://github.com/django/django/tree/448beca884b5f83bb7fca762114b6f0a634c6c4e)|BSD-3-Clause|Adopt Python web framework with its notices, session, templates and ORM.|
|[pennersr/django-allauth](https://github.com/pennersr/django-allauth/tree/0bd3884053b543a0b1c100f2c278a378a708506f)|MIT|Adopt verified account lifecycle, MFA and session UI from upstream.|
|[jazzband/django-oauth-toolkit](https://github.com/jazzband/django-oauth-toolkit/tree/275b13c4c272559e70183f1267d1104b819577ce)|[BSD terms](<https://raw.githubusercontent.com/jazzband/django-oauth-toolkit/275b13c4c272559e70183f1267d1104b819577ce/LICENSE>)|Adopt delegated token and client consent library. Inspect BSD conditions manually.|
|[oauthlib/oauthlib](https://github.com/oauthlib/oauthlib/tree/179287a5f9067aac7b1c0d71c4c5e083ccbf58f2)|BSD-3-Clause|Use via OAuth Toolkit and allauth. Preserve license when distributing.|
|[modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk/tree/528341bdd3b0a60b68823050865b18243e6c49ac)|MIT|Independent protocol implementation references the HTTP semantics. Qualify via real clients.|
|[TheHalfmoon/Postral](https://github.com/TheHalfmoon/Postral/tree/0ddf1b80ed27c73a76512b7b58e5e1626d8e1e89)|AGPL-3.0|AGPL independent service. Use a pending draft document with explicit operator boundary.|
|LemonSqueezy/lemonsqueezy.js|Unconfirmed|No reliable pinned source at this coordinate. Defer.|
|[PaddleHQ/paddle-python-sdk](https://github.com/PaddleHQ/paddle-python-sdk/tree/7b26ec70cd5180111dcaea00defd5104968957d5)|Apache-2.0|Alternative Merchant of Record SDK. Seller approval needed.|
|[dj-stripe/dj-stripe](https://github.com/dj-stripe/dj-stripe/tree/dd8708122446ed2bbe49b63bb4b8a3bd1e5b5a9e)|MIT|Adds a synchronized mirror of processor objects. Prefer a narrow payment adapter.|

## Obligations

Preserve the upstream Python packages and their license files intact. Include copyright, disclaimers and conditions with the binary or source distributions. For modified code keep source and modification notices under the applicable license. Review the LGPL terms of psycopg and jwcrypto, permit replacement of these libraries, and make corresponding source and required notices available before redistribution. Review the complete image and transitive inventory at the final pinned build. A Docker base image, provider contract or hosted dataset has separate terms. No use of existing private Volume data, visuals, internal endpoints or client credentials is required.
