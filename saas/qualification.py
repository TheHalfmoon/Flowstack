"""Prevent a green hosted qualification run when device or database checks skip."""
from unittest import TextTestResult
from django.db import connection
from django.test.runner import DiscoverRunner

REQUIRED = {
    "saas.test_browser.BrowserTests.test_two_sessions_and_membership_removal",
    "saas.test_concurrency.ConcurrencyTests.test_one_trial_at_a_time_and_period_boundaries",
    "saas.test_journey.JourneyTests.test_domain_before_trial_and_explicit_discovery",
    "saas.test_concurrency.ConcurrencyTests.test_expired_lease_two_workers",
    "saas.test_browser.BrowserTests.test_controlled_review",
    "saas.test_client_sdk.OfficialClientTest.test_catalog_over_streamable_http",
    "saas.test_client_sdk.OfficialClientTest.test_read_scope_over_streamable_http",
    "saas.test_concurrency.ConcurrencyTests.test_last_research_unit",
    "saas.test_concurrency.ConcurrencyTests.test_last_seat",
    "saas.test_browser.BrowserTests.test_pages",
    "saas.test_browser.BrowserTests.test_research",
    "saas.test_codex.InventoryTest.test_registered_and_hosted_names",
    "saas.test_money_concurrency.MoneyConcurrency.test_subscription_changes_keep_newest_state",
    "saas.test_money_concurrency.MoneyConcurrency.test_two_reservations_cannot_exceed_paid_invoice",
    "saas.test_journey.JourneyTests.test_arabic",
    "saas.test_journey.JourneyTests.test_english",
    "saas.test_billing.BillingTests.test_owner_bound_sandbox_page",
}


class Evidence(TextTestResult):
    def startTestRun(self):
        super().startTestRun()
        self.passed = set()

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.add(test.id())


class HostedRunner(DiscoverRunner):
    def get_resultclass(self):
        return Evidence

    def suite_result(self, suite, result, **kwargs):
        failed = super().suite_result(suite, result, **kwargs)
        missing = REQUIRED.difference(result.passed)
        if connection.vendor != "postgresql" or result.skipped or missing:
            self.log("Hosted checks incomplete. Backend %s, skips %d, missing %s" %
                     (connection.vendor, len(result.skipped), sorted(missing)))
            return failed or 1
        return failed
