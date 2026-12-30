import json
from unittest.mock import patch
from django.test import TestCase
from django.core.exceptions import PermissionDenied
from .test_core import identity, row
from .models import Workspace, Membership, Invitation
from .rights import erase, personal, portable, delete_account, reconcile
from .services import start, ingest, invite, accept


class RightsTests(TestCase):
    def setUp(self):
        self.a, self.b = identity("a"), identity("b")
        self.w = start(self.a, "Team", "a.invalid")
        self.other = start(self.b, "Other", "other.invalid")

    def test_portability(self):
        self.w.plan = "pro"
        self.w.save()
        accept(self.b, invite(self.a, self.w.pk, self.b.email, "editor").pk)
        Membership.objects.filter(workspace=self.w, user=self.b).update(private={"note": "private-message"})
        ingest(self.a, self.w.pk, [row()], 7)
        self.assertIn("private-message", str(personal(self.b)))
        self.assertNotIn("private-message", str(personal(self.a)))
        self.assertNotIn("private-message", str(portable(self.a, self.w.pk)))
        with self.assertRaises(PermissionDenied):
            portable(self.b, self.w.pk)

    def test_fail_closed_and_restore(self):
        with self.assertRaises(ValueError):
            erase(self.a, self.w.pk)
        with self.assertRaises(ValueError):
            delete_account(self.a)
        with self.assertRaises(ValueError):
            reconcile(["broken"])
        from .jobs import enqueue
        enqueue(self.w.membership_set.get(), "weekly", "1")
        enqueue(self.other.membership_set.get(), "weekly", "2")
        lines = [json.dumps(["workspace", str(self.w.pk)])+"\n"]
        reconcile(lines)
        reconcile(lines)
        self.assertFalse(Workspace.objects.filter(pk=self.w.pk).exists())
        self.assertTrue(Workspace.objects.filter(pk=self.other.pk).exists())
        self.assertEqual(self.other.delivery_set.get().state, "suppressed")

    @patch("saas.rights.append_marker")
    def test_erase(self, marker):
        erase(self.a, self.w.pk)
        delete_account(self.a)
        self.assertEqual(marker.call_count, 2)
        self.assertEqual(Workspace.objects.count(), 1)
