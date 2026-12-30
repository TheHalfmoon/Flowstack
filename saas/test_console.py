from datetime import timedelta
from unittest.mock import patch

from allauth.account.models import EmailAddress
from django.contrib.auth.models import Permission, User
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase
from django.utils.timezone import now

from .commerce import Invoice
from .console import TABS, console, overview, update
from .models import Inquiry, Switch
from .operations_log import OperatorAction, ServiceCost
from .services import start


class ConsoleTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        email = "fixture" + "@" + "example.invalid"
        self.staff = User.objects.create_user(username="operator", email=email, is_staff=True)
        self.email = EmailAddress.objects.create(user=self.staff, email=email,
                                                 verified=True, primary=True)
        self.permission = Permission.objects.get(content_type__app_label="saas", codename="operate")
        self.staff.user_permissions.add(self.permission)
        self.customer = User.objects.create_user(username="ordinary")

    def render(self, tab="overview", language="en"):
        req = self.factory.get("/operations/", {"tab": tab})
        req.LANGUAGE_CODE = language
        req.user = User.objects.get(pk=self.staff.pk)
        return console(req)

    def change(self, action, target, **extra):
        update(self.staff, {"action": action, "target": str(target),
                            "reason": "Reviewed request", **extra})

    def test_staff_permission_and_verified_email_are_all_required(self):
        self.staff.user_permissions.remove(self.permission)
        with self.assertRaises(PermissionDenied):
            self.render()
        self.staff.user_permissions.add(self.permission)
        self.staff.is_staff = False
        self.staff.save()
        with self.assertRaises(PermissionDenied):
            self.render()
        self.staff.is_staff = True
        self.staff.save()
        self.email.verified = False
        self.email.save()
        with self.assertRaises(PermissionDenied):
            self.render()

    def test_deny_cross_site_post_and_get_mutations(self):
        req = self.factory.post("/operations/", {"action": "pause", "target": "pause_data",
                                                "reason": "Reviewing data"})
        req.user = self.staff
        self.assertEqual(console(req).status_code, 403)
        self.assertEqual(self.render().status_code, 200)
        self.assertFalse(Switch.objects.exists())

    def test_customer_protection_and_change_history(self):
        with self.assertRaises(PermissionDenied):
            self.change("suspend", self.staff.pk)
        with self.assertRaises(ValueError):
            self.change("suspend", self.customer.pk, reason=" ")
        self.change("suspend", self.customer.pk)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)
        self.change("restore", self.customer.pk)
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.is_active)
        self.assertEqual(OperatorAction.objects.count(), 2)
        self.customer.is_active = False
        self.customer.save()
        with self.assertRaises(ValueError):
            self.change("restore", self.customer.pk)

    def test_flags_are_limited_and_audit_is_atomic(self):
        with self.assertRaises(ValueError):
            self.change("pause", "other")
        with patch.object(OperatorAction.objects, "create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.change("pause", "pause_data")
        self.assertFalse(Switch.objects.exists())
        for name in ("pause_data", "pause_registration"):
            self.change("pause", name)
            self.assertTrue(Switch.objects.get(name=name).enabled)
            self.change("resume", name)
            self.assertFalse(Switch.objects.get(name=name).enabled)

    def test_inquiry_and_manual_costs(self):
        ticket = Inquiry.objects.create(email=self.staff.email, message="<script>private</script>",
                                        kind="support")
        self.assertNotContains(self.render("support"), "<script>private</script>")
        self.change("close", ticket.pk)
        ticket.refresh_from_db()
        self.assertTrue(ticket.closed)
        month = now().date().replace(day=1).isoformat()
        with self.assertRaises(ValueError):
            self.change("cost", "ai", month=month, usd="-1")
        self.change("cost", "ai", month=month, usd="4.10")
        self.change("cost", "ai", month=month, usd="0.56")
        self.assertEqual(ServiceCost.objects.get().usd_minor, 56)
        self.assertEqual(OperatorAction.objects.filter(action="cost").count(), 2)

    def test_cohorts_and_localized_views(self):
        ws = start(self.staff, "Example", "example.invalid")
        self.change("rename", ws.organization_id, name="Example org")
        ws.organization.refresh_from_db()
        self.assertEqual(ws.organization.name, "Example org")
        ws.state = "active"
        ws.save()
        at = now()
        for key, status, amount, days in [("old", "paid", 2900, 31), ("current", "paid", 2900, 0),
                                         ("retry", "failed", 2900, 0)]:
            Invoice.objects.create(workspace=ws, provider="stripe", external_id=key, status=status,
                                   amount_minor=amount, currency="usd", occurred_at=at-timedelta(days=days))
        data = overview(at)
        self.assertEqual(data["converted"]["count"], 1)
        self.assertEqual(data["retained"]["pct"], 100)
        self.assertEqual(list(data["revenue"])[0]["total"], 2900)
        ws.state = "canceled"
        ws.save()
        self.assertEqual(overview(at)["lost"]["pct"], 100)
        for tab in TABS:
            self.assertContains(self.render(tab), "Service operations")
            self.assertContains(self.render(tab, "ar"), "إدارة الخدمة")
