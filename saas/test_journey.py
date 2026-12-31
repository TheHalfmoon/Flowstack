"""HTTP qualification through real Django handlers with isolated inboxes."""
import json
import re
import secrets
from datetime import timedelta
from unittest.mock import patch
from django.core import mail
from django.test import TestCase, Client, override_settings
from django.utils.timezone import now
from allauth.account.models import EmailAddress
from .test_core import row, identity
from .models import Membership, Workspace, Receipt, Monitor, Snapshot, Delivery, Inquiry
from .jobs import tick
from .services import start


class JourneyTests(TestCase):
    def trial(self, lang):
        client = self.client
        email = lang + "@" + "example.invalid"
        password = secrets.token_urlsafe(24)
        direction = "rtl" if lang == "ar" else "ltr"
        self.assertContains(client.get("/?lang="+lang), f'dir="{direction}"')
        self.assertEqual(client.get("/app/?domain=example.invalid").status_code, 302)
        signup = client.get("/accounts/signup/")
        self.assertContains(signup, "إنشاء حساب" if lang == "ar" else "Create account")
        self.assertContains(signup, "تأكيد كلمة المرور" if lang == "ar" else "Confirm password")
        self.assertContains(signup, 'name="csrfmiddlewaretoken"')
        self.assertContains(client.get("/accounts/login/"), "تسجيل الدخول" if lang == "ar" else "Sign in")
        self.assertContains(client.get("/accounts/password/reset/"),
                            "إرسال رابط إعادة التعيين" if lang == "ar" else "Send reset link")
        response = client.post("/accounts/signup/", dict(email=email, password1=password, password2=password))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        address = EmailAddress.objects.get(email=email)
        self.assertFalse(address.verified)
        link = re.search(r"/accounts/confirm-email/[-:\w]+/", mail.outbox[0].body).group()
        confirmation = client.get(link)
        self.assertContains(confirmation, f'dir="{direction}"')
        title = "تأكيد البريد الإلكتروني" if lang == "ar" else "Confirm email"
        self.assertIn(title, mail.outbox[0].body)
        self.assertContains(confirmation, title)
        self.assertContains(confirmation, email)
        self.assertEqual(client.post(link).status_code, 302)
        address.refresh_from_db()
        self.assertTrue(address.verified)
        if "_auth_user_id" not in client.session:
            self.assertEqual(client.post("/accounts/login/", dict(login=email, password=password)).status_code, 302)
        entry = client.get("/app/")
        self.assertEqual(entry.context["domain"], "example.invalid")
        self.assertContains(entry, "example.invalid")
        response = client.post("/app/", dict(task="start", name="Example", domain="example.invalid", kind="team"))
        ws = Workspace.objects.get(owner=address.user)
        path = f"/app/{ws.pk}/"
        self.assertRedirects(response, path)
        self.assertContains(client.get(path), f'dir="{direction}"')
        self.assertTrue(now() < ws.until <= now() + timedelta(days=3))
        self.assertEqual(ws.state, "trial")
        changes = [row("Original"), row("New", 2, 51)]
        self.assertRedirects(client.post(path, dict(task="ingest", events=json.dumps(changes),
                                                   days=7, rights="yes")), path)
        self.assertContains(client.get(path), "New")
        report = client.post(path, {"task": "report", "key": "report"})
        self.assertIn("attachment", report.headers["Content-Disposition"])
        self.assertEqual(len(report.json()["evidence"]), 2)
        item = Receipt.objects.get(workspace=ws, key="report")
        self.assertIn("exports", item.meters)
        for name in ("leaders", "patterns", "creators", "briefing", "sprint"):
            r = client.post(path, dict(task="analysis", key=name, name=name, arguments="{}", product="Example"))
            self.assertEqual(r.status_code, 200, name)
            self.assertIn("items", r.context["result"])
        api = f"/api/workspaces/{ws.pk}/tools/"
        data = dict(name="search_intelligence", arguments={})
        for _ in range(2):
            reply = client.post(api, data, content_type="application/json", HTTP_IDEMPOTENCY_KEY="query1")
            self.assertEqual(reply.status_code, 200)
        self.assertTrue(reply.json()["replayed"])
        client.post(path, dict(task="preferences", digest="daily", alerts="yes"))
        with self.captureOnCommitCallbacks(execute=True):
            tick()
        self.assertEqual(Delivery.objects.filter(workspace=ws, state="sent").count(), 2)
        self.assertIn("موجز" if lang == "ar" else "Daily", mail.outbox[-1].subject)
        guest = identity("guest"+lang)
        self.assertRedirects(client.post(path, dict(task="invite", email=guest.email, role="analyst")), path)
        self.assertEqual(mail.outbox[-1].to, [guest.email])
        second = Client()
        second.force_login(guest)
        second.get("/?lang="+lang)
        invitation = second.get("/app/").context["invitations"].get()
        self.assertRedirects(second.post("/app/", dict(task="accept", token=str(invitation.pk))), path)
        self.assertContains(second.get(path), "New")
        self.assertEqual(second.post(path, {"task": "portable"}).status_code, 403)
        self.assertEqual(len(client.post(path, {"task": "portable"}).json()["events"]), 2)
        self.assertNotIn("password", client.post("/app/", {"task": "personal"}).content.decode())
        self.assertEqual(client.post(path+"checkout/", dict(provider="stripe", plan="pro",
                                                          interval="monthly")).status_code, 503)
        from .checkout_fixture import subscription_journey
        subscription_journey(self, path, second, lang)
        with patch("saas.rights.append_marker") as marker:
            deleted = client.post(path+"delete/", dict(confirm=ws.name))
            if deleted.url.startswith("/accounts/reauthenticate/"):
                self.assertEqual(marker.call_count, 0)
                client.post(deleted.url, {"password": password}, follow=True)
            self.assertFalse(Workspace.objects.filter(pk=ws.pk).exists())
            client.post("/app/delete/", dict(confirm=email))
            self.assertFalse(EmailAddress.objects.filter(email=email).exists())
            self.assertEqual(marker.call_count, 2)

    def test_english(self):
        self.trial("en")

    def test_arabic(self):
        self.trial("ar")

    @override_settings(FLOW_PUBLIC_DATA=True, TEST=False)
    def test_domain_before_trial_and_explicit_discovery(self):
        from .models import Trial
        for lang, company, canonical in (
            ("en", "Faß.DE", "xn--fa-hia.de"),
            ("ar", "مثال.السعودية", "xn--mgbh0fb.xn--mgberp4a5d4ar"),
        ):
            user = identity("intake"+lang)
            self.client.force_login(user)
            self.client.get("/app/?lang="+lang)
            warning = "أدخل نطاق الشركة" if lang == "ar" else "Enter a company domain"
            with patch("saas.providers._read", return_value={"results":{"bindings":[]}}) as read:
                bad = self.client.get("/app/", {"domain":"a." + "a"*248 + ".co.org"})
                self.assertContains(bad, warning)
                self.assertFalse(bad.context["domain"])
                fields = dict(task="start", name="Example", kind="team")
                for name in ("-first.com", "site_.org", "a"*64+".org", "xn--a.org",
                             "site..org", "127.0.0.1", "https://example.org", "x.example/path",
                             "my.invalid", "site.local", "abc.test"):
                    reply = self.client.post("/app/", dict(fields, domain=name), follow=True)
                    self.assertContains(reply, warning)
                self.assertFalse(Trial.objects.filter(user=user).exists())
                self.assertFalse(Workspace.objects.filter(owner=user).exists())
                reply = self.client.post("/app/", dict(fields, domain=company))
                ws = Workspace.objects.get(owner=user)
                self.assertEqual((ws.domain, ws.state), (canonical, "trial"))
                self.assertContains(self.client.get(reply.url), canonical)
                query = dict(task="peers", key="first")
                self.assertEqual(self.client.post(reply.url, query).status_code, 403)
                read.assert_not_called()
                self.assertFalse(Receipt.objects.filter(workspace=ws).exists())
                self.assertEqual(self.client.post(reply.url, dict(query, consent="yes")).status_code, 200)
                read.assert_called_once()
                self.assertIn(canonical, read.call_args.args[1])
                self.assertEqual(Receipt.objects.filter(workspace=ws, settled=True).count(), 1)
            self.client.logout()

    def test_recovery_and_logout(self):
        user = identity("password")
        user.set_password(secrets.token_urlsafe(24))
        user.save()
        resp = self.client.post("/accounts/password/reset/", {"email": user.email})
        self.assertEqual(resp.status_code, 302)
        link = re.search(r"/accounts/password/reset/key/[^\s]+/", mail.outbox[-1].body).group()
        landing = self.client.get(link)
        self.assertEqual(landing.status_code, 302)
        fresh = secrets.token_urlsafe(24)
        self.assertContains(self.client.get(landing.url), 'name="password1"')
        self.client.post(landing.url, dict(password1=fresh, password2=fresh))
        user.refresh_from_db()
        self.assertTrue(user.check_password(fresh))
        self.client.post("/accounts/login/", dict(login=user.email, password=fresh))
        self.assertTrue("_auth_user_id" in self.client.session)
        self.assertContains(self.client.get("/accounts/logout/"), "Sign out")
        self.client.post("/accounts/logout/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_intake_preferences_and_csrf(self):
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(c.post("/inquiry/", {}).status_code, 403)
        c.get("/contact/")
        resp = c.post("/inquiry/", dict(email="test"+"@"+"example.invalid", kind="contact",
                    message="Can I export?", csrfmiddlewaretoken=c.cookies["csrftoken"].value))
        self.assertRedirects(resp, "/contact/")
        self.assertEqual(Inquiry.objects.count(), 1)
        self.assertFalse(mail.outbox)
        redirect = c.get("/language/ar/", {"next": "https://example.invalid"})
        self.assertEqual(redirect.url, "/")
        self.assertContains(c.get("/cookies/"), 'dir="rtl"')

    def test_client_approval_and_shared_evidence(self):
        from .services import execute, ingest, accept, invite, member, Limit
        from .jobs import letter
        owner, guest = identity("chief"), identity("reviewer")
        w = start(owner, "Example", "sample.invalid")
        accept(guest, invite(owner, w.pk, guest.email, "client").pk)
        ingest(owner, w.pk, [row("First"), row("Second", 2, 100)], 7)
        path = f"/app/{w.pk}/"
        self.client.force_login(guest)
        self.assertNotContains(self.client.get(path), "Second")
        self.client.force_login(owner)
        self.client.post(path, {"task": "approval"})
        report = execute(owner, w.pk, "monitor_changes", {}, "changes", "mcp", grant=lambda: True)
        w.refresh_from_db()
        ref = report["evidence"][0]
        self.assertIn(ref, letter(w.membership_set.get(user=owner), "daily")[1])
        self.assertContains(self.client.get(path), ref)
        self.client.force_login(guest)
        self.assertContains(self.client.get(path), ref)
        w.state = "active"
        w.save()
        self.assertNotContains(self.client.get(path), ref)
        w.state = "past_due"
        w.grace = now()+timedelta(days=1)
        w.plan = "pro"
        w.save()
        self.client.force_login(owner)
        self.assertContains(self.client.get(path), ref)
        with self.assertRaises(Limit):
            member(owner, w.pk, "research")

    def test_unrelated_account(self):
        user, other = identity("user"), identity("another")
        w = start(user, "Account", "test.invalid")
        self.client.force_login(other)
        self.assertEqual(self.client.get(f"/app/{w.pk}/").status_code, 403)
        self.assertEqual(self.client.post(f"/app/{w.pk}/", {"task": "portable"}).status_code, 403)
        self.assertEqual(self.client.post(f"/api/workspaces/{w.pk}/tools/", {"name": "research"},
                         content_type="application/json", HTTP_IDEMPOTENCY_KEY="blocked").status_code, 403)
        self.assertEqual(Receipt.objects.count(), 0)
