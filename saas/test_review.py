from unittest.mock import patch
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.utils.timezone import now
from .models import BillingAccount, Invoice, Refund
from .test_core import identity
from .services import start
from .rights import erase, portable


class RefundReview(TestCase):
    def test_bilingual_owner_reservation_review_and_recovery(self):
        owner, reviewer = identity("purchase"), identity("approver")
        reviewer.is_staff = True
        reviewer.save()
        reviewer.user_permissions.add(Permission.objects.get(content_type__app_label="saas", codename="operate"))
        ws = start(owner, "Example", "example.invalid")
        ws.state = "canceled"
        ws.save()
        BillingAccount.objects.create(workspace=ws, customer="cus_session", provider="stripe")
        doc = Invoice.objects.create(workspace=ws, external_id="in_s", status="paid", amount_minor=100,
                                     currency="usd", occurred_at=now(), provider="stripe")
        path = f"/app/{ws.pk}/"
        self.client.force_login(owner)
        page = self.client.get(path+"?lang=ar")
        self.assertContains(page, "طلب استرداد تجريبي")
        body = dict(invoice_id=doc.pk, amount_minor=35, request_id=page.context["invoices"][0].request_key)
        for _ in range(2):
            self.assertEqual(self.client.post(path+"refund/",body).status_code,302)
        r = Refund.objects.get()
        self.assertEqual(doc.available_minor,65)
        self.assertEqual(portable(owner,ws.pk)["refunds"][0]["amount_minor"],35)
        with self.assertRaises(ValueError):
            erase(owner,ws.pk)
        self.client.force_login(reviewer)
        self.assertContains(self.client.get("/operations/?lang=en"),"Refunds under review")
        self.assertContains(self.client.get("/operations/?lang=ar"),"الاستردادات قيد المراجعة")
        response = self.client.post(f"/operations/refunds/{r.pk}/", {"action":"reject","reason":"Duplicate request"})
        self.assertEqual(response.status_code,302)
        self.assertEqual(doc.available_minor,100)
        with patch("saas.rights.append_marker"):
            erase(owner,ws.pk)
        self.assertFalse(Refund.objects.exists())
