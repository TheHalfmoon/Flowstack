# Official Python MCP client check

This opt-in Django test opens an ephemeral listener on IPv4 loopback. It uses the [official Python SDK](https://github.com/modelcontextprotocol/python-sdk) and a separate HTTP client with proxy inheritance and automatic redirects disabled. No deployed host, live account or external redirect is required.

## Reproduce in CI

Run from the repository root in a fresh test environment with Python 3.13. Install the SDK only in the verification job.

```sh
python -m pip install --no-cache-dir -r saas/requirements.txt 'mcp==1.30.0' 'httpx==0.28.1'
python -m pip check
FLOW_TEST_MCP_SDK=1 python -m django test saas.test_client_sdk --settings=saas.test_settings -v 2
```

For an isolated PostgreSQL service, supply the same disposable database settings and test database creation privileges as the hosted suite. Run the following command after installation.

```sh
FLOW_TEST_MCP_SDK=1 FLOW_TEST_POSTGRES=1 python -m django test saas.test_client_sdk --settings=saas.test_settings -v 2
```

Require the named test to run and pass. A skip is missing evidence. Without the SDK flag the ordinary suite can discover and skip this test without importing optional packages.

## Evidence boundary

The signed-in Django browser fixture selects a workspace and posts the CSRF-protected consent form for a registered public application. It validates state and issuer without visiting the registered callback. HTTPX performs the resource challenge, metadata reads, PKCE exchange and revocation on loopback. The official ClientSession negotiates revision 2025-11-25, lists tools, calls research, validates structured output and observes a denied write operation. Two tenants use the same source identifiers with different openings. The test checks selected content, absence of the control opening, a single settled MCP receipt and HTTP 401 after revocation.

The [1.30.0 wheel](https://pypi.org/project/mcp/1.30.0/) targets the supported protocol revision. The source distribution uses MIT licensing. Keep the copyright and license notice with any redistributed copy. The PyPI [publisher record](https://pypi.org/integrity/mcp/1.30.0/mcp-1.30.0-py3-none-any.whl/provenance) names the upstream GitHub repository and its release workflow. The inspected wheel SHA-256 is `666edb5009503e1047c9d60346a756f94b261f05cc2625f23d41c728ffc484d0`.

This check covers one SDK version and synthetic evidence over HTTP on a private loopback port. TLS termination, a real browser login, automatic client registration, SDK-managed OAuth discovery, deployed uptime and named assistant products each need separate verification.


## Catalog test

A second registered test application obtains read and write permission. The SDK checks the 81 names from the preserved V2 cases. The workspace server accepts 73 and explicitly refuses analyze_video, watch_limit, simulate_delivery, review_delivery, public_lookup, archive_month, report_editions and watch_alerts. These depend on local files, local policy, synthetic feedback or local journaling. The two added operations monitor_changes and export_comparisons share dated results with the dashboard. The latter consumes one export. The test verifies 75 settled operations. Synthetic rows demonstrate interoperability only.
