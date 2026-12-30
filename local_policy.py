"""In-memory synthetic policy exercise. No accounts, transactions, network or persistent state."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import re
import sys

VERSION = "fixture-2026-12-30"
START = datetime(2027, 1, 1, tzinfo=timezone.utc)
TRIAL = 7
TERMS = {
    "solo": dict(price_minor=3001, period_days=30, watches=10, seats=1,
                 workspaces=1, lookups=100, lookup_days=7, images=12,
                 capabilities=("research", "images")),
    "studio": dict(price_minor=8101, period_days=90, watches=50, seats=5,
                   workspaces=3, lookups=800, lookup_days=30, images=60,
                   capabilities=("research", "images", "team")),
}
# Actors are predefined test fixtures. Picking one provides no identity assurance.
PRINCIPALS = {
    "guest": (False, ("research", "images", "team")),
    "analyst": (True, ("research",)),
    "operator": (True, ("research", "images", "team")),
}
FIELDS = {"catalog": (), "status": (), "access": ("capability",),
          "start": ("plan", "trial"), "advance": ("to",), "cancel": (),
          "preview": ("plan",), "discard": ("quote_id",), "confirm": ("quote_id",),
          "fail": ("invoice_id",), "settle": ("invoice_id",),
          "reserve": ("job_id", "units"), "release": ("job_id",), "complete": ("job_id",)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stamp(value):
    return value.isoformat().replace("+00:00", "Z") if value else None


def parse(value):
    require(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value),
            "Expected UTC time to whole seconds")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise ValueError("Invalid calendar date") from None


def prorate(amount, numerator, denominator):
    """Nearest minor unit with exact half-cent ties rounded up."""
    require(0 <= numerator <= denominator and denominator > 0, "Invalid proportion")
    return (2 * amount * numerator + denominator) // (2 * denominator)


def catalog(language="en"):
    plans = []
    for key, t in TERMS.items():
        quotas = [dict(unit=k, quantity=t[k], reset_days=None)
                  for k in ("watches","seats","workspaces")]
        quotas.extend([dict(unit="lookups", quantity=t["lookups"], reset_days=t["lookup_days"]),
                       dict(unit="image_credits", quantity=t["images"], reset_days=t["period_days"])])
        plans.append(dict(plan=key, price_minor=t["price_minor"], period_days=t["period_days"],
                          quotas=quotas, capabilities=list(t["capabilities"])))
    warning = ("بيانات تجريبية فقط. لا توجد مدفوعات أو حسابات حقيقية."
               if language == "ar" else "Simulation only. No payments or real accounts.")
    return dict(fixture=VERSION, effective="2026-12-30", currency="USD", minor_per_unit=100,
                trial_days=TRIAL, plans=plans, notice=warning)


class Sandbox:
    """One deterministic, sequential exercise. Each instance owns all its records."""

    def __init__(self):
        self.now = START
        self.phase = "inactive"
        self.plan = self.cutoff = self.pending = None
        self.renew = False
        self.balance = self.charges = self.restorations = self.revision = self.serial = 0
        self.invoices = {}
        self.jobs = {}
        self.quotes = {}

    def allowed(self, actor):
        verified, granted = PRINCIPALS[actor]
        if not verified or self.phase not in ("active","trial"):
            return []
        return sorted(set(granted).intersection(TERMS[self.plan]["capabilities"]))

    def credits(self):
        limit = TERMS[self.plan]["images"] if self.phase in ("trial","active") else 0
        reserved = sum(r["units"] for r in self.jobs.values() if r["state"] == "held")
        return dict(allowance=limit, reserved=reserved, charged=self.charges,
                    available=max(0, limit-reserved-self.charges))

    def status(self, actor):
        return dict(fixture=VERSION, revision=self.revision, now=stamp(self.now), phase=self.phase,
                    plan=self.plan, renew=self.renew, cutoff=stamp(self.cutoff), currency="USD",
                    carry_minor=self.balance, credits=self.credits(), capabilities=self.allowed(actor),
                    restored=self.restorations, invoice_count=len(self.invoices),
                    last_invoice=deepcopy(next(reversed(self.invoices.values()), None)))

    def _change(self):
        self.revision += 1
        self.pending = None

    def _term(self, plan, at, *, trial=False, due=False, credit=0):
        terms = TERMS[plan]
        self.plan, self.renew = plan, True
        self.cutoff = at + timedelta(days=TRIAL if trial else terms["period_days"])
        self.charges = 0
        if trial:
            self.phase = "trial"
            return
        amount = terms["price_minor"] - self.balance - credit
        # An unpaid renewal reserves the carry balance only on settlement.
        self.phase = "due" if due and amount > 0 else "active"
        if self.phase == "active":
            self.balance = max(0, -amount)
        key = "invoice-" + str(len(self.invoices)+1)
        self.invoices[key] = dict(invoice_id=key, state="due" if self.phase == "due" else "settled",
                                  plan=plan, issued=stamp(at), due_minor=max(0, amount),
                                  period_end=stamp(self.cutoff), credit_minor=credit)

    def _expire(self):
        if self.phase in ("due","failed"):
            next(reversed(self.invoices.values()))["state"] = "void"
        self.phase, self.renew = "expired", False
        self.charges = 0

    def _advance(self, target):
        require(self.now <= target < datetime(2031,1,1,tzinfo=timezone.utc), "Outside fixture clock")
        if target == self.now:
            return
        while self.phase not in ("inactive","expired") and target >= self.cutoff:
            for item in self.jobs.values():
                if item["state"] == "held":
                    item["state"] = "released"
            if self.phase in ("due","failed") or not self.renew:
                self._expire()
            else:
                self._term(self.plan, self.cutoff, due=True)
        self.now = target
        self._change()

    def _preview(self, target):
        require(self.phase == "active" and self.renew and target != self.plan, "No eligible plan change")
        require(not self.credits()["reserved"], "Resolve reserved jobs first")
        current, new = TERMS[self.plan], TERMS[target]
        remaining = self.cutoff - self.now
        seconds = remaining.days*86400 + remaining.seconds
        time_part = prorate(current["price_minor"], seconds, current["period_days"]*86400)
        unused = prorate(current["price_minor"], current["images"]-self.charges, current["images"])
        credit = min(time_part,unused)
        net = new["price_minor"] - self.balance - credit
        self.serial += 1
        self.pending = dict(quote_id=f"quote-{self.serial}", revision=self.revision, fixture=VERSION,
                            from_plan=self.plan, to_plan=target, effective=stamp(self.now),
                            period_end=stamp(self.now+timedelta(days=new["period_days"])),
                            currency="USD", time_credit_minor=time_part, usage_cap_minor=unused,
                            credit_minor=credit, price_minor=new["price_minor"], carry_minor=self.balance,
                            due_minor=max(0, net), carry_after_minor=max(0, -net))
        return self.pending.copy()

    def _quote(self, key, confirm):
        if key in self.quotes and confirm:
            return dict(self.quotes[key], replayed=True)
        require(self.pending and self.pending["quote_id"] == key and
                self.pending["revision"] == self.revision, "Stale or unknown quote")
        if not confirm:
            self.pending = None
            return dict(discarded=True)
        q = self.pending
        self._term(q["to_plan"], self.now, credit=q["credit_minor"])
        self._change()
        receipt = dict(q, invoice_id=next(reversed(self.invoices)), committed_revision=self.revision)
        self.quotes[key] = receipt
        return dict(receipt, replayed=False)

    def _invoice(self, key, settle):
        require(key in self.invoices, "Unknown invoice")
        row = self.invoices[key]
        result = "settled" if settle else "failed"
        if row["state"] == result:
            return dict(row, replayed=True)
        require(key == next(reversed(self.invoices)) and row["state"] in ("due","failed"),
                "Invoice is closed")
        if settle:
            if row["state"] == "failed":
                self.restorations += 1
            self.phase = "active"
            self.balance = 0
        else:
            self.phase = "failed"
        row["state"] = result
        self._change()
        return dict(row, replayed=False)

    def _job(self, op, key, units=None):
        row = self.jobs.get(key)
        if op == "reserve":
            require(type(units) is int and units > 0, "Expected positive integer credits")
            if row:
                require(row["units"] == units, "Job terms differ")
                return dict(row, replayed=True)
            require("images" in self.allowed("operator") and units <= self.credits()["available"],
                    "Insufficient image credits")
            row = dict(job_id=key, units=units, state="held", period_end=stamp(self.cutoff))
            self.jobs[key] = row
        else:
            require(row, "Unknown job")
            target = "charged" if op == "complete" else "released"
            if row["state"] == target:
                return dict(row, replayed=True)
            require(row["state"] == "held", "Job is closed")
            if target == "charged":
                self.charges += row["units"]
            row["state"] = target
        self._change()
        return dict(row, replayed=False)

    def apply(self, command):
        require(type(command) is dict, "Expected a command object")
        op = command.get("op")
        require(type(op) is str and op in FIELDS, "Unknown operation")
        actor = command.get("actor","guest")
        require(type(actor) is str and actor in PRINCIPALS, "Unknown fixture")
        surface = command.get("surface","desktop")
        require(surface in ("desktop","mcp"), "Unknown policy context")
        language = command.get("language","en")
        require(language in ("en","ar"), "Unknown language")
        required = set(FIELDS[op])
        allowed = required | {"op","actor","surface","language"}
        if op not in ("status","access","catalog"):
            require(actor == "operator" and command.get("approve") is True,
                    "Explicit test operator approval required")
            allowed.add("approve")
        require(required <= command.keys() <= allowed, "Unexpected or missing field")
        if "plan" in command:
            require(type(command["plan"]) is str and command["plan"] in TERMS, "Unknown fixture plan")
        for field in ("invoice_id","job_id","quote_id"):
            if field in command:
                require(type(command[field]) is str and
                        re.fullmatch(field[:-3]+r"-[1-9][0-9]{0,8}",command[field]), "Expected fixture ID")
        if op == "catalog":
            return catalog(language)
        if op == "access":
            feature = command["capability"]
            require(feature in ("research","team","images"), "Unknown capability")
            return dict(surface=surface, capability=feature, allowed=feature in self.allowed(actor))
        if op == "start":
            require(self.phase == "inactive" and type(command["trial"]) is bool,
                    "Expected a new sandbox and explicit trial choice")
            self._term(command["plan"],self.now,trial=command["trial"])
            self._change()
        elif op == "advance":
            self._advance(parse(command["to"]))
        elif op == "cancel":
            require(self.phase not in ("inactive","expired"), "No renewable term")
            if self.renew:
                if self.phase in ("due","failed"):
                    self._expire()
                    self.cutoff = self.now
                self.renew = False
                self._change()
        elif op == "preview":
            return self._preview(command["plan"])
        elif op in ("confirm","discard"):
            return self._quote(command["quote_id"],op == "confirm")
        elif op in ("fail","settle"):
            return self._invoice(command["invoice_id"],op == "settle")
        elif op in ("reserve","release","complete"):
            return self._job(op,command["job_id"],command.get("units"))
        return self.status(actor)


def unique(pairs):
    values = dict(pairs)
    require(len(values) == len(pairs), "Duplicate command field")
    return values


def run(reader, writer):
    sandbox = Sandbox()
    failed = False
    for line in reader:
        try:
            require(len(line) <= 2048, "Command exceeds 2048 bytes")
            command = json.loads(line.decode("utf8"), object_pairs_hook=unique)
            reply = dict(ok=True, result=sandbox.apply(command))
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            reply = dict(ok=False, error="Invalid UTF-8 JSON")
        except ValueError as exc:
            reply = dict(ok=False, error=str(exc))
        reply["simulation"] = True
        writer.write((json.dumps(reply,ensure_ascii=False,allow_nan=False)+"\n").encode("utf8"))
        writer.flush()
        failed |= not reply["ok"]
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(run(sys.stdin.buffer,sys.stdout.buffer))
