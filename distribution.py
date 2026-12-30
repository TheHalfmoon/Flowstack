"""Local consent and delivery simulator. No I/O, clock, scheduler or real recipients."""
from copy import deepcopy
from datetime import date, datetime
from hashlib import sha256
import json
import re


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _fields(obj, required, optional=""):
    keys = set(required.split())
    _check(type(obj) is dict and keys <= obj.keys() <= keys | set(optional.split()),
           "Missing or unexpected fields")


def _identifier(value):
    _check(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,96}", value),
           "Use a local identifier")
    return value


def _text(value, limit=2000):
    _check(isinstance(value, str) and value.strip() == value and 0 < len(value) <= limit
           and not re.search(r"[\x00-\x08\x0b-\x1f\ud800-\udfff]", value), "Invalid text")


def _utc(value):
    _check(isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value),
           "Use whole UTC seconds ending in Z")
    datetime.fromisoformat(value)


def _encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def _payload(p):
    _check(type(p) is dict, "Expected a payload")
    kind = p.get("kind")
    if kind == "feedback":
        _fields(p, "kind message")
        _text(p["message"])
    elif kind == "inquiry":
        _fields(p, "kind targets")
        targets = p["targets"]
        _check(type(targets) is list and len(targets) == 3, "Select three targets")
        for target in targets:
            _text(target, 128)
        _check(len({x.casefold() for x in targets}) == 3, "Targets must be distinct")
    elif kind == "subscription":
        _fields(p, "kind account stream")
    elif kind == "digest":
        _fields(p, "kind account stream channel week report_id")
        _check(p["channel"] in ("email", "slack"), "Unknown simulated channel")
        week = p["week"]
        _check(isinstance(week, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", week)
               and date.fromisoformat(week).weekday() == 0, "Use the Monday of the digest week")
    elif kind == "tiktok":
        _fields(p, "kind account asset caption scheduled_at")
        _text(p["caption"])
        _utc(p["scheduled_at"])
    else:
        raise ValueError("Unsupported local request")
    for field in ("stream", "account", "asset", "report_id"):
        if field in p:
            _identifier(p[field])


class _Queue:
    """Transient projection rebuilt exclusively from accepted local commands."""
    def __init__(self):
        self.jobs = {}
        self.policy = {}
        self.audit = []
        self.weeks = {}

    def _settings(self, payload):
        account = payload.get("account")
        if payload["kind"] == "tiktok":
            grant = self.policy.get(("grant", account), (False, 0))
            disclosure = self.policy.get(("disclosure", account), (None, 0))
            return dict(granted=grant[0], grant_revision=grant[1],
                        disclosure=disclosure[0], disclosure_revision=disclosure[1])
        if payload["kind"] in ("digest", "subscription"):
            value, revision = self.policy.get(("preference", account, payload["stream"]), (None, 0))
            return dict(enabled=value, revision=revision)
        return {}

    def _edit(self, command):
        action = command["action"]
        _fields(command, "action account approved " + {
            "preference": "stream enabled", "grant": "enabled", "disclosure": "value"
        }[action])
        _check(command["approved"] is True, "Explicit approval required")
        key = (action, _identifier(command["account"]))
        if action == "preference":
            key += (_identifier(command["stream"]),)
        if action == "disclosure":
            value = command["value"]
            _check(value in ("organic", "own_brand", "paid_partnership"), "Choose a disclosure")
        else:
            value = command["enabled"]
            _check(type(value) is bool, "Choose true or false")
        old, revision = self.policy.get(key, (None, 0))
        if value != old:
            revision += 1
            self.policy[key] = (value, revision)
            self.audit.append(dict(action=action, status="updated", revision=revision))
        return dict(status="updated", revision=revision, value=value)

    def _preview(self, payload):
        _payload(payload)
        policy = self._settings(payload)
        review = dict(payload=payload, policy=policy)
        identity = sha256(_encode(review)).hexdigest()
        # A cancelled review cannot be confirmed by replaying its original ID.
        while self.jobs.get(identity, {}).get("status") == "cancelled":
            identity = sha256(identity.encode()).hexdigest()
        return dict(id=identity, status="preview", **review)

    def _change(self, action, job, status):
        job["status"] = status
        self.jobs[job["id"]] = job
        self.audit.append(dict(action=action, status=status, id=job["id"], attempts=job["attempts"]))
        return job

    def _confirm(self, command, identity):
        _fields(command, "action payload id approved")
        _check(command["approved"] is True, "Explicit approval required")
        payload = command["payload"]
        review = self._preview(payload)
        existing = self.jobs.get(identity)
        if existing:
            _check(existing.get("payload") == payload, "Review a new request")
            return existing
        _check(review["id"] == identity, "Review changed content or preferences again")
        policy = review["policy"]
        if payload["kind"] == "tiktok":
            _check(policy["granted"] and policy["disclosure"], "Grant and disclosure required")
        if payload["kind"] == "digest":
            _check(policy["enabled"] is True, "Enable this stream first")
        status = "pending_opt_in" if payload["kind"] == "subscription" else "queued"
        return self._change("confirm", dict(**review, attempts=0), status)

    def _dispatch(self, command, job):
        _fields(command, "action id", "fail now")
        fail = command.get("fail", False)
        _check(type(fail) is bool, "Choose a Boolean simulated outcome")
        if job["status"] not in ("queued", "failed"):
            return job
        payload = job["payload"]
        current = self._settings(payload)
        if payload["kind"] == "tiktok":
            if not current["granted"] or current["grant_revision"] != job["policy"]["grant_revision"]:
                return self._change("dispatch", job, "authorization_withdrawn")
            if current != job["policy"]:
                return self._change("dispatch", job, "approval_stale")
            _utc(command.get("now"))
            if command["now"] < payload["scheduled_at"]:
                return job
        if payload["kind"] == "digest":
            if current != job["policy"] or not current["enabled"]:
                return self._change("dispatch", job, "suppressed")
            key = tuple(payload[k] for k in ("account", "stream", "week", "channel"))
            if key in self.weeks:
                return self._change("dispatch", job, "duplicate_week")
            if not fail:
                self.weeks[key] = job["id"]
        # The stub only records the already reviewed payload and a local outcome.
        job["attempts"] += 1
        return self._change("dispatch", job, "failed" if fail else "simulated_success")

    def run(self, command):
        _check(type(command) is dict, "Expected a command")
        action = command.get("action")
        if action == "view":
            _fields(command, "action")
            return dict(status="view", events=self.audit, requests=len(self.jobs))
        if action == "preview":
            _fields(command, "action payload")
            return self._preview(command["payload"])
        if action in ("preference", "grant", "disclosure"):
            return self._edit(command)
        identity = command.get("id")
        _check(isinstance(identity, str) and re.fullmatch(r"[0-9a-f]{64}", identity), "Invalid review ID")
        if action == "confirm":
            return self._confirm(command, identity)
        job = self.jobs.get(identity)
        if action == "cancel":
            _fields(command, "action id")
            if not job:
                job = dict(id=identity, attempts=0)
            elif job["status"] not in ("queued", "failed", "pending_opt_in"):
                return job
            return self._change("cancel", job, "cancelled")
        _check(job is not None, "Unknown request")
        if action == "status":
            _fields(command, "action id")
            return job
        if action == "dispatch":
            return self._dispatch(command, job)
        raise ValueError("Unknown delivery action")


def _replay(state):
    queue = _Queue()
    _check(type(state) is dict, "Expected local delivery state")
    if state:
        _fields(state, "journal")
        journal = state["journal"]
        _check(type(journal) is list and len(journal) <= 500, "Invalid delivery journal")
        for i, command in enumerate(journal, 1):
            queue.run(command)
            _check(len(queue.audit) == i, "Unexpected read or replay in delivery journal")
        _check(len(_encode(state)) <= 256 * 1024, "Delivery journal exceeds 256 KiB")
    return queue


def validate(state):
    """Reject invalid persisted state before accepting a backup."""
    _replay(state)


def apply(state, command):
    """Return separate JSON state and receipt. Neither input is mutated."""
    queue = _replay(state)
    before = len(queue.audit)
    result = queue.run(command)
    if len(queue.audit) != before:
        state = {"journal": [*state.get("journal", []), command]}
        _check(len(state["journal"]) <= 500 and len(_encode(state)) <= 256 * 1024,
               "Delivery journal full")
    return dict(state=deepcopy(state), result=deepcopy(dict(result, simulated=True)))
