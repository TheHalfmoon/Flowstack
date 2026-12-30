from html.parser import HTMLParser
import sqlite3
import unittest
from unittest.mock import patch

from membership import Membership, Principal, Conflict
import roles


class Form(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.hidden = {}
        self.actions = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "input":
            self.hidden[values["name"]] = values["value"]
        if tag == "button":
            self.actions.append(values.get("value"))


class RoleDialog(unittest.TestCase):
    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.people = {}
        self.service = Membership(db,self.people.get)
        first = self.context("root")
        self.owner = self.service.create(first,"fixture",approve=True)
        self.editor_context = self.context("lead")
        self.editor = self.add("lead","editor",self.editor_context)
        self.viewer = self.add("reader","viewer",self.context("reader"))

    def context(self,name):
        handle = object()
        self.people[handle] = Principal(name)
        return handle

    def add(self,name,role,context):
        invite = self.owner.invite(name,role,approve=True)
        scope = self.service.bind(context,"fixture")
        scope.accept(invite["invite_id"],approve=True)
        return scope

    def review(self,lang="en"):
        html = roles.render(self.editor,language=lang)
        self.assertIn('dir="rtl"' if lang=="ar" else 'dir="ltr"',html)
        fields = Form(html).hidden
        self.assertEqual(fields,dict(subject="reader",version="2",role="editor"))
        markup,handle = roles.preview(self.editor,fields,language=lang)
        form = Form(markup)
        self.assertEqual(form.actions,["cancel","confirm"])
        self.assertEqual(list(form.hidden),["ticket"])
        return handle,dict(form.hidden,action="confirm")

    def test_bilingual_preview_and_commit(self):
        before = self.owner.members()
        handle,fields = self.review("ar")
        self.assertEqual(self.owner.members(),before)
        self.assertEqual(roles.confirm(self.editor,handle,fields,approve=True),
                         dict(changed=True,role="editor",version=3))
        self.assertEqual(self.viewer.permissions()["role"],"editor")
        with self.assertRaises(Conflict):
            roles.confirm(self.editor,handle,fields,approve=True)

    def test_no_role_controls_for_viewer_or_client(self):
        self.editor.grant("app","read-write",approve=True)
        ctx = object()
        self.people[ctx] = Principal("lead","app")
        for scope in (self.viewer,self.service.bind(ctx,"fixture")):
            self.assertNotIn("<form",roles.render(scope))
            self.assertNotIn("reader",roles.render(scope))
            with self.assertRaises(PermissionError):
                roles.preview(scope,Form(roles.render(self.editor)).hidden)

    def test_cancel_denied_or_expired(self):
        before = self.owner.members()
        handle,fields = self.review()
        self.assertFalse(roles.confirm(self.editor,handle,dict(fields,action="cancel"))["changed"])
        with self.assertRaises(Conflict):
            roles.confirm(self.editor,handle,fields,approve=True)
        handle,fields = self.review()
        with self.assertRaises(PermissionError):
            roles.confirm(self.editor,handle,fields,approve=1)
        handle,fields = self.review()
        with patch.object(roles.time,"monotonic",return_value=handle.until):
            with self.assertRaises(Conflict):
                roles.confirm(self.editor,handle,fields,approve=True)
        self.assertEqual(self.owner.members(),before)

    def test_reject_forged_form_or_alternate_scope(self):
        handle,fields = self.review()
        for fake in (dict(fields,ticket="other"),dict(fields,role="owner"),dict(fields,approve=True)):
            with self.assertRaises(ValueError):
                roles.confirm(self.editor,handle,fake,approve=True)
        rebound = self.service.bind(self.editor_context,"fixture")
        for scope,obj in ((rebound,handle),(self.viewer,handle),(self.editor,fields)):
            with self.assertRaises(PermissionError):
                roles.confirm(scope,obj,fields,approve=True)
        with self.assertRaises(ValueError):
            roles.preview(self.editor,dict(subject="reader",version="2",role="owner"))

    def test_target_or_host_changed(self):
        handle,fields = self.review()
        self.owner.set_role("reader","editor",version=2,approve=True)
        self.owner.set_role("reader","viewer",version=3,approve=True)
        with self.assertRaises(Conflict):
            roles.confirm(self.editor,handle,fields,approve=True)
        del self.people[self.editor_context]
        self.assertNotIn("<form",roles.render(self.editor))

    def test_role_rechecked_after_preview(self):
        handle,fields = self.review()
        self.owner.set_role("lead","viewer",version=2,approve=True)
        with self.assertRaises(PermissionError):
            roles.confirm(self.editor,handle,fields,approve=True)
        self.assertEqual(self.viewer.permissions()["role"],"viewer")


if __name__ == "__main__":
    unittest.main()
