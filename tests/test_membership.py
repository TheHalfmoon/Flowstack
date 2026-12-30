import json
import sqlite3
import unittest
import uuid

from membership import Conflict, Membership, Principal


class MembershipTests(unittest.TestCase):
    def setUp(self):
        # Two independent handles to one RAM-only store.
        uri = "file:membership-"+uuid.uuid4().hex+"?mode=memory&cache=shared"
        self.db = sqlite3.connect(uri, uri=True)
        self.other = sqlite3.connect(uri, uri=True)
        self.addCleanup(self.db.close)
        self.addCleanup(self.other.close)
        self.verified = {}
        self.service = Membership(self.db, self.verified.get)
        self.peer = Membership(self.other, self.verified.get)
        self.owner_context = self.context("owner")
        self.owner = self.service.create(self.owner_context, "one", approve=True)

    def context(self, subject, client=None):
        handle = object()
        self.verified[handle] = Principal(subject,client)
        return handle

    def join(self, name, role="viewer"):
        invited = self.owner.invite(name,role,approve=True)
        ctx = self.context(name)
        scope = self.peer.bind(ctx,"one")
        accepted = scope.accept(invited["invite_id"],approve=True)
        return ctx,scope,accepted["version"]

    def test_P057_invite_bound_to_recipient_and_single_use(self):
        a = self.owner.invite("a",approve=True)
        b = self.owner.invite("b",approve=True)
        actor = self.peer.bind(self.context("a"),"one")
        with self.assertRaises(PermissionError):
            actor.read()
        with self.assertRaises(PermissionError):
            actor.accept(b["invite_id"],approve=True)
        with self.assertRaises(PermissionError):
            actor.accept(a["invite_id"])
        actor.accept(a["invite_id"],approve=True)
        self.assertEqual(actor.read(),[])
        with self.assertRaises(PermissionError):
            actor.accept(a["invite_id"],approve=True)
        with self.assertRaises(Conflict):
            self.owner.invite("a",approve=True)
        self.owner.revoke("b",version=b["version"],approve=True)
        with self.assertRaises(PermissionError):
            self.peer.bind(self.context("b"),"one")

    def test_P057_revoke_on_open_handle_and_reinvite(self):
        context, actor, version = self.join("user","editor")
        actor.put("evidence","first",approve=True)
        actor.grant("app", "read-write", approve=True)
        app = self.service.bind(self.context("user","app"),"one")
        self.assertEqual(app.read(),actor.read())
        self.owner.revoke("user",version=version,approve=True)
        for active in (actor,app):
            for action in (active.read,lambda:active.put("evidence","later",approve=True),
                           lambda:active.export(approve=True)):
                with self.assertRaises(PermissionError):
                    action()
        with self.assertRaises(PermissionError):
            self.peer.bind(context,"one")
        _,fresh,_ = self.join("user","editor")
        self.assertEqual((fresh.read(),fresh.clients()),([],[]))
        fresh.grant("app","read-write",approve=True)
        for stale in (actor,app):
            with self.assertRaises(PermissionError):
                stale.read()

    def test_P058_client_lease_and_revocation(self):
        self.owner.put("report","ملخص",note="private",approve=True)
        app_context = self.context("owner","consumer")
        with self.assertRaises(PermissionError):
            self.peer.bind(app_context,"one")
        version = self.owner.grant("consumer","read",approve=True)["version"]
        app = self.peer.bind(app_context,"one")
        self.assertEqual(app.read(),[{"key":"report","value":"ملخص"}])
        self.assertEqual(app.permissions()["actions"],["read"])
        for action in (lambda:app.put("report","wrong",approve=True),lambda:app.export(approve=True),
                       app.notes,app.members,app.clients,lambda:app.grant("nested",approve=True)):
            with self.assertRaises(PermissionError):
                action()
        self.owner.revoke_client("consumer",version=version,approve=True)
        with self.assertRaises(PermissionError):
            app.read()
        self.owner.grant("consumer","read-write",approve=True)
        with self.assertRaises(PermissionError):
            app.read()
        current = self.peer.bind(app_context,"one")
        with self.assertRaises(Conflict):
            self.owner.revoke_client("consumer",version=version,approve=True)
        current.put("report","updated",approve=True)
        self.assertEqual(self.owner.notes(),{"report":"private"})
        with self.assertRaises(PermissionError):
            current.put("report","changed",note="overwrite",approve=True)

    def test_P058_direct_role_downgrade_retires_delegated_write(self):
        _, actor, version = self.join("m","editor")
        actor.grant("desk","read-write",approve=True)
        client = self.service.bind(self.context("m","desk"),"one")
        revision = self.owner.set_role("m","viewer",version=version,approve=True)["version"]
        for handle in (actor,client):
            with self.assertRaises(PermissionError):
                handle.put("x","x",approve=True)
        self.owner.set_role("m","editor",version=revision,approve=True)
        actor.put("x","x",approve=True)
        self.assertEqual(actor.clients(),[])
        with self.assertRaises(PermissionError):
            client.put("x","x",approve=True)

    def test_P066_export_excludes_notes_and_foreign_rows(self):
        _, actor, _ = self.join("subject","editor")
        second = self.service.create(self.context("subject"),"two",approve=True)
        self.owner.put("result","other-user",approve=True)
        second.put("result","other-workspace",note="hidden",approve=True)
        actor.put("result","تقرير",note="private",approve=True)
        with self.assertRaises(PermissionError):
            actor.export()
        self.assertEqual(actor.export(approve=True),{
            "schema":"flowstack/subject-1","tenant":"one","subject":"subject",
            "records":[{"key":"result","value":"تقرير"}]})
        self.assertEqual(self.owner.read()[0]["value"],"other-user")
        self.assertEqual(second.export(approve=True)["records"][0]["value"],"other-workspace")
        with self.assertRaises(TypeError):
            actor.export(subject="owner",approve=True)
        with self.assertRaises(PermissionError):
            self.peer.bind(self.owner_context,"two")

    def test_P078_editor_confirmation_and_stale_dialog(self):
        _, viewer, version = self.join("view")
        _, editor, _ = self.join("edit","editor")
        target = self.owner.invite("temporary",approve=True)
        for action in (lambda:viewer.invite("x",approve=True),
                       lambda:viewer.grant("x","read-write",approve=True),
                       lambda:viewer.revoke("temporary",version=target["version"],approve=True),
                       lambda:viewer.set_role("edit","viewer",version=2,approve=True)):
            with self.assertRaises(PermissionError):
                action()
        initial = self.owner.members()
        for approval in (False,1,None):
            with self.assertRaises(PermissionError):
                editor.set_role("view","editor",version=version,approve=approval)
        self.assertEqual(self.owner.members(),initial)
        editor.set_role("view","editor",version=version,approve=True)
        self.assertEqual(viewer.permissions()["role"],"editor")
        viewer.put("ok","الفريق",approve=True)
        with self.assertRaises(Conflict):
            editor.set_role("view","editor",version=version,approve=True)
        with self.assertRaises(PermissionError):
            editor.revoke("owner",version=1,approve=True)
        with self.assertRaises(PermissionError):
            editor.set_role("view","viewer",version=version+1,approve=True)
        with self.assertRaises(PermissionError):
            editor.set_role("edit","owner",version=2,approve=True)

    def test_verifier_required_and_rechecked(self):
        unknown = object()
        for ctx in (unknown, None, "owner", {"subject":"owner","verified":True},
                    json.loads('["owner"]'), Principal("owner")):
            with self.assertRaises(PermissionError):
                self.service.bind(ctx,"one")
        self.verified[unknown] = {"subject":"owner"}
        with self.assertRaises(PermissionError):
            self.service.bind(unknown,"one")
        self.verified[self.owner_context] = Principal("other")
        with self.assertRaises(PermissionError):
            self.owner.read()
        del self.verified[self.owner_context]
        with self.assertRaises(PermissionError):
            self.owner.put("x","x",approve=True)

    def test_no_implicit_writes_or_bootstrap(self):
        before = self.db.total_changes
        for action in (lambda:self.owner.invite("member"),lambda:self.owner.put("row","draft"),
                       lambda:self.owner.grant("app"),lambda:self.service.create(self.owner_context,"new"),
                       lambda:self.service.create(self.context("owner","app"),"new",approve=True)):
            with self.assertRaises(PermissionError):
                action()
        self.assertEqual(self.db.total_changes,before)
        with self.assertRaises(Conflict):
            self.service.create(self.context("someone"),"one",approve=True)
        self.assertEqual(len(self.owner.members()),1)

    def test_revoke_rolls_back_grants_and_members_together(self):
        _, actor, version = self.join("a","editor")
        actor.grant("client",approve=True)
        app = self.peer.bind(self.context("a","client"),"one")
        self.db.execute("""CREATE TEMP TRIGGER force_failure BEFORE UPDATE ON fs_clients
                           BEGIN SELECT raise(abort, 'fixture write interrupted'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.owner.revoke("a",version=version,approve=True)
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(app.read(),[])
        actor.put("test","still active",approve=True)
        self.assertEqual(app.read(),actor.read())

    def test_caller_transaction_intact(self):
        self.db.execute("BEGIN")
        with self.assertRaises(RuntimeError):
            self.owner.read()
        self.assertTrue(self.db.in_transaction)
        self.db.execute("ROLLBACK")


if __name__ == "__main__":
    unittest.main()
