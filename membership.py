"""Offline membership policy. Only a trusted in-process host can bind these scopes."""
from contextlib import contextmanager
from dataclasses import dataclass, field
import re
import threading
import uuid

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS fs_members(
        tenant TEXT NOT NULL, subject TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('owner','editor','viewer')),
        state TEXT NOT NULL CHECK(state IN ('invited','active','revoked')),
        invite_id TEXT UNIQUE, epoch INTEGER NOT NULL, version INTEGER NOT NULL,
        PRIMARY KEY(tenant, subject))""",
    """CREATE TABLE IF NOT EXISTS fs_clients(
        tenant TEXT NOT NULL, subject TEXT NOT NULL, epoch INTEGER NOT NULL, client TEXT NOT NULL,
        permission TEXT NOT NULL CHECK(permission IN ('read','read-write','revoked')),
        version INTEGER NOT NULL, PRIMARY KEY(tenant, subject, epoch, client))""",
    """CREATE TABLE IF NOT EXISTS fs_subject_records(
        tenant TEXT NOT NULL, subject TEXT NOT NULL, epoch INTEGER NOT NULL,
        name TEXT NOT NULL, value TEXT NOT NULL, note TEXT NOT NULL,
        PRIMARY KEY(tenant, subject, epoch, name))""",
)
_MEMBER = """SELECT role,state,epoch,version FROM fs_members WHERE tenant=? AND subject=?"""
_GRANT = """SELECT permission,version FROM fs_clients
            WHERE tenant=? AND subject=? AND epoch=? AND client=?"""


class Conflict(ValueError):
    """The operator needs a fresh roster or grant version."""


def _require(test):
    if not test:
        raise PermissionError("Access denied")


def _key(value):
    if type(value) is not str or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,95}",value):
        raise ValueError("Expected an opaque identifier")
    return value


def _text(value):
    if type(value) is not str or len(value) > 4096 or re.search(r"[\x00\ud800-\udfff]",value):
        raise ValueError("Invalid record text")
    return value


def _current(row, version):
    if not row or type(version) is not int or row[-1] != version:
        raise Conflict("Refresh before applying this change")


@dataclass(frozen=True)
class Principal:
    """Trusted verifier output. subject is the user. client is optional delegation."""
    subject: str
    client: str | None = None

    def __post_init__(self):
        _key(self.subject)
        if self.client is not None:
            _key(self.client)


class Membership:
    """One dedicated SQLite connection plus a host-supplied verifier."""

    def __init__(self, connection, resolve):
        if not callable(resolve):
            raise TypeError("Provide a trusted principal resolver")
        self._db = connection
        self._resolve = resolve
        self._lock = threading.RLock()

    @contextmanager
    def _transaction(self, context, *, write=False, approval=True):
        _require(approval is True)
        # Reject values deserialized from JSON and direct Principal substitution.
        # The real trust decision belongs to the host's per-request verifier.
        _require(context is not None and not isinstance(context,
                 (dict, list, tuple, str, int, float, bytes, bytearray, Principal)))
        with self._lock:
            db = self._db
            if db.in_transaction:
                raise RuntimeError("A dedicated idle connection is required")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                actor = self._resolve(context)
                _require(type(actor) is Principal)
                yield db, actor
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def create(self, context, tenant, *, approve=False):
        """Host-only bootstrap. Never expose this method on a user transport."""
        _key(tenant)
        with self._transaction(context, write=True, approval=approve) as (db, actor):
            _require(actor.client is None)
            for statement in _SCHEMA:
                db.execute(statement)
            if db.execute("SELECT 1 FROM fs_members WHERE tenant=? LIMIT 1",(tenant,)).fetchone():
                raise Conflict("Workspace already initialized")
            db.execute("INSERT INTO fs_members VALUES(?,?,'owner','active',NULL,1,1)",
                       (tenant, actor.subject))
            return Scope(self, context, tenant, actor, 1, None)

    def bind(self, context, tenant):
        _key(tenant)
        with self._transaction(context) as (db, actor):
            row = db.execute(_MEMBER,(tenant,actor.subject)).fetchone()
            _require(row and row[1] in ("active","invited"))
            grant = None
            if actor.client is not None:
                _require(row[1] == "active")
                item = db.execute(_GRANT,(tenant,actor.subject,row[2],actor.client)).fetchone()
                _require(item and item[0] != "revoked")
                grant = item[1]
            return Scope(self,context,tenant,actor,row[2],grant)


@dataclass(frozen=True)
class Scope:
    _service: Membership = field(repr=False)
    _context: object = field(repr=False)
    tenant: str
    _identity: Principal = field(repr=False)
    _epoch: int = field(repr=False)
    _grant: int | None = field(repr=False)

    @property
    def _partition(self):
        return (self.tenant, self._identity.subject, self._epoch)

    @contextmanager
    def _access(self, action="read", *, write=False, approval=True):
        with self._service._transaction(self._context,write=write,approval=approval) as (db,actor):
            _require(actor == self._identity)
            row = db.execute(_MEMBER,(self.tenant,actor.subject)).fetchone()
            required_state = "invited" if action == "accept" else "active"
            _require(row and row[1] == required_state and row[2] == self._epoch)
            rights = {"read"}
            if row[0] in ("owner","editor"):
                rights.update(("put","members","manage"))
            if actor.client is None:
                rights.update(("notes","export","grant","accept"))
            else:
                grant = db.execute(_GRANT,(*self._partition,actor.client)).fetchone()
                _require(grant and grant[0] != "revoked" and grant[1] == self._grant)
                rights.intersection_update(("read","put") if grant[0]=="read-write" else ("read",))
            _require(action in rights)
            yield db,row[0],rights

    def permissions(self):
        with self._access() as (_,role,rights):
            return dict(role=role, actions=sorted(rights-{"accept"}))

    def members(self):
        with self._access("members") as (db,_,_):
            rows = db.execute("SELECT subject,role,state,version FROM fs_members "
                              "WHERE tenant=? AND state!='revoked' ORDER BY subject",(self.tenant,))
            return [dict(subject=s,role=r,state=x,version=v) for s,r,x,v in rows]

    def invite(self, subject, role="viewer", *, approve=False):
        _key(subject)
        _require(role in ("viewer","editor"))
        with self._access("manage",write=True,approval=approve) as (db,caller,_):
            _require(caller == "owner" or role == "viewer")
            prior = db.execute(_MEMBER,(self.tenant,subject)).fetchone()
            if prior and prior[1] != "revoked":
                raise Conflict("Membership already exists")
            invite = uuid.uuid4().hex
            db.execute("""INSERT INTO fs_members VALUES(?,?,?,'invited',?,1,1)
                ON CONFLICT(tenant,subject) DO UPDATE SET role=excluded.role,state='invited',
                invite_id=excluded.invite_id,epoch=epoch+1,version=version+1""",
                (self.tenant,subject,role,invite))
            return dict(invite_id=invite,version=prior[3]+1 if prior else 1)

    def accept(self, invite_id, *, approve=False):
        _key(invite_id)
        with self._access("accept",write=True,approval=approve) as (db,_,_):
            changed = db.execute("""UPDATE fs_members SET state='active',invite_id=NULL,version=version+1
                     WHERE tenant=? AND subject=? AND epoch=? AND invite_id=?""",
                     (*self._partition,invite_id))
            _require(changed.rowcount == 1)
            return dict(version=db.execute(_MEMBER,self._partition[:2]).fetchone()[3])

    def set_role(self, subject, role, *, version, approve=False):
        _key(subject)
        _require(subject != self._identity.subject and role in ("viewer","editor"))
        with self._access("manage",write=True,approval=approve) as (db,caller,_):
            target = db.execute(_MEMBER,(self.tenant,subject)).fetchone()
            _current(target,version)
            _require(target[1]=="active" and target[0] != "owner" and role != target[0])
            _require(caller == "owner" or target[0] == "viewer")
            db.execute("UPDATE fs_members SET role=?,version=version+1 WHERE tenant=? AND subject=?",
                       (role,self.tenant,subject))
            # An old delegated write grant must never return after a downgrade.
            if role == "viewer":
                db.execute("""UPDATE fs_clients SET permission='revoked',version=version+1
                          WHERE tenant=? AND subject=? AND epoch=? AND permission='read-write'""",
                          (self.tenant,subject,target[2]))
            return dict(role=role,version=version+1)

    def revoke(self, subject, *, version, approve=False):
        _key(subject)
        _require(subject != self._identity.subject)
        with self._access("manage",write=True,approval=approve) as (db,caller,_):
            target = db.execute(_MEMBER,(self.tenant,subject)).fetchone()
            _current(target,version)
            _require(target[0] != "owner" and target[1] != "revoked")
            _require(caller == "owner" or target[0] == "viewer")
            db.execute("""UPDATE fs_members SET state='revoked',invite_id=NULL,version=version+1
                          WHERE tenant=? AND subject=?""",(self.tenant,subject))
            db.execute("""UPDATE fs_clients SET permission='revoked',version=version+1
                          WHERE tenant=? AND subject=? AND epoch=?""",(self.tenant,subject,target[2]))
            return dict(revoked=True,version=version+1)

    def clients(self):
        with self._access("grant") as (db,_,_):
            rows = db.execute("""SELECT client,permission,version FROM fs_clients
                       WHERE tenant=? AND subject=? AND epoch=? AND permission!='revoked'
                       ORDER BY client""",self._partition)
            return [dict(client=c,permission=p,version=v) for c,p,v in rows]

    def grant(self, client, permission="read", *, approve=False):
        _key(client)
        _require(permission in ("read","read-write"))
        with self._access("grant",write=True,approval=approve) as (db,_,rights):
            _require(permission=="read" or "put" in rights)
            key = (*self._partition,client)
            prior = db.execute(_GRANT,key).fetchone()
            if prior and prior[0] != "revoked":
                raise Conflict("Revoke the current grant before replacing it")
            db.execute("""INSERT INTO fs_clients VALUES(?,?,?,?,?,1)
                          ON CONFLICT(tenant,subject,epoch,client) DO UPDATE SET
                          permission=excluded.permission,version=version+1""",(*key,permission))
            return dict(permission=permission,version=prior[1]+1 if prior else 1)

    def revoke_client(self, client, *, version, approve=False):
        _key(client)
        with self._access("grant",write=True,approval=approve) as (db,_,_):
            key = (*self._partition,client)
            prior = db.execute(_GRANT,key).fetchone()
            _current(prior,version)
            _require(prior[0] != "revoked")
            db.execute("""UPDATE fs_clients SET permission='revoked',version=version+1
                          WHERE tenant=? AND subject=? AND epoch=? AND client=?""",key)
            return dict(revoked=True,version=version+1)

    def put(self, key, value, *, note=None, approve=False):
        _key(key)
        _text(value)
        with self._access("put",write=True,approval=approve) as (db,_,rights):
            if note is not None:
                _require("notes" in rights)
                _text(note)
            db.execute("""INSERT INTO fs_subject_records VALUES(?,?,?,?,?,?)
                          ON CONFLICT(tenant,subject,epoch,name) DO UPDATE SET
                          value=excluded.value,note=coalesce(?,fs_subject_records.note)""",
                       (*self._partition,key,value,note or "",note))
            return dict(saved=key)

    def _records(self, db):
        rows = db.execute("""SELECT name,value FROM fs_subject_records
                          WHERE tenant=? AND subject=? AND epoch=? ORDER BY name""",self._partition)
        return [dict(key=k,value=v) for k,v in rows]

    def read(self):
        with self._access() as (db,_,_):
            return self._records(db)

    def notes(self):
        with self._access("notes") as (db,_,_):
            return dict(db.execute("""SELECT name,note FROM fs_subject_records
                        WHERE tenant=? AND subject=? AND epoch=? AND note!='' ORDER BY name""",self._partition))

    def export(self, *, approve=False):
        with self._access("export",approval=approve) as (db,_,_):
            return dict(schema="flowstack/subject-1",tenant=self.tenant,
                        subject=self._identity.subject,records=self._records(db))
