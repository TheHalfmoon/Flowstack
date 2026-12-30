"""Bilingual form adapter for a trusted in-process host. No network routes."""
from html import escape
import re
import threading
import time
import uuid
from membership import Conflict, Scope

_TTL = 300


def _labels(language):
    if language not in ("en","ar"):
        raise ValueError("Choose en or ar")
    return lambda en,ar: ar if language == "ar" else en


def _dialog(language, body):
    tr = _labels(language)
    direction = "rtl" if language == "ar" else "ltr"
    title = tr("Team roles","أدوار الفريق")
    return (f'<dialog open lang="{language}" dir="{direction}" aria-labelledby="role-title">'
            f'<h2 id="role-title">{title}</h2>{body}</dialog>')


def _role(tr, role):
    return tr("Editor","محرّر") if role == "editor" else tr("Viewer","مشاهد")


def _targets(scope):
    if type(scope) is not Scope:
        raise PermissionError("Trusted scope required")
    if "manage" not in scope.permissions()["actions"]:
        raise PermissionError("Role management unavailable")
    roster = scope.members()
    actor = next(r for r in roster if r["subject"] == scope._identity.subject)
    return actor, {r["subject"]:r for r in roster
                   if r["state"]=="active" and r["subject"] != actor["subject"]
                   and (r["role"]=="viewer" or actor["role"]=="owner" and r["role"]=="editor")}


def _hidden(name, value):
    return f'<input type="hidden" name="{name}" value="{escape(str(value),quote=True)}">'


def render(scope, language="en"):
    tr = _labels(language)
    try:
        _, targets = _targets(scope)
    except PermissionError:
        return _dialog(language, tr("Role changes unavailable.","لا يمكنك تعديل الأدوار."))
    parts = []
    for subject,row in targets.items():
        target = "editor" if row["role"]=="viewer" else "viewer"
        parts.append('<form method="dialog" data-role-stage="preview"><fieldset>'
                     f'<legend><bdi>{escape(subject)}</bdi></legend>'
                     +_hidden("subject",subject)+_hidden("version",row["version"])+_hidden("role",target)
                     +f'<p>{_role(tr,row["role"])}</p><button type="submit">'
                     +tr("Review change to ","مراجعة التغيير إلى ")+_role(tr,target)
                     +'</button></fieldset></form>')
    return _dialog(language,"".join(parts) or tr("No eligible members.","لا يوجد أعضاء مؤهلون."))


class _Pending:
    """Retain only in the host's private dialog state."""
    def __init__(self,scope,actor,row,target):
        self.scope = scope
        self.actor = actor
        self.row = row
        self.target = target
        self.ticket = uuid.uuid4().hex
        self.until = time.monotonic()+_TTL
        self.lock = threading.Lock()
        self.used = False


def preview(scope, fields, language="en"):
    tr = _labels(language)
    actor, targets = _targets(scope)
    if (type(fields) is not dict or fields.keys() != {"subject","role","version"}
            or any(type(v) is not str for v in fields.values())
            or not re.fullmatch(r"[1-9][0-9]{0,18}",fields["version"])):
        raise ValueError("Invalid role form")
    row = targets.get(fields["subject"])
    if row is None or row["version"] != int(fields["version"]):
        raise Conflict("Refresh the roster")
    target = fields["role"]
    if target not in ("viewer","editor") or target == row["role"]:
        raise ValueError("Choose a different eligible role")
    handle = _Pending(scope,actor,row,target)
    effect = (tr("Editing and viewer management will be enabled.","سيتم تفعيل التحرير وإدارة المشاهدين.")
              if target=="editor" else tr("Delegated write grants will be revoked.","سيتم إلغاء أذونات الكتابة المفوّضة."))
    html = ('<form method="dialog" data-role-stage="confirm">'
            +_hidden("ticket",handle.ticket)+f'<p><bdi>{escape(row["subject"])}</bdi></p>'
            +tr("From ","من ")+_role(tr,row["role"])+tr(" to "," إلى ")+_role(tr,target)
            +f'<p>{effect}</p><button type="submit" name="action" value="cancel">'
            +tr("Cancel","إلغاء")+'</button><button type="submit" name="action" value="confirm">'
            +tr("Confirm role change","تأكيد تغيير الدور")+'</button></form>')
    return _dialog(language,html),handle


def confirm(scope, handle, fields, *, approve=False):
    """The host passes its private handle and independently verified user approval."""
    if type(handle) is not _Pending or handle.scope is not scope:
        raise PermissionError("Wrong dialog context")
    if (type(fields) is not dict or fields.keys() != {"ticket","action"}
            or fields["ticket"] != handle.ticket or fields["action"] not in ("confirm","cancel")):
        raise ValueError("Invalid confirmation form")
    with handle.lock:
        if handle.used or time.monotonic() >= handle.until:
            raise Conflict("Open a new preview")
        handle.used = True
    if fields["action"] == "cancel":
        return {"changed":False}
    if approve is not True:
        raise PermissionError("Explicit host approval required")
    actor, targets = _targets(scope)
    subject = handle.row["subject"]
    if actor != handle.actor or targets.get(subject) != handle.row:
        raise Conflict("Membership changed. Refresh the roster")
    result = scope.set_role(subject,handle.target,version=handle.row["version"],approve=True)
    return dict(changed=True, **result)
