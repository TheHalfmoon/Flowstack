# Offline membership service

[membership.py](../membership.py) provides an in-process SQLite policy for P057, P058, P066 and the service portion of P078. The service manages its own small subject records. It does not expose an HTTP or MCP route, send invitations, access operator workspaces or authenticate a real account. A live identity provider, complete product integration and an independently tested role dialog remain open.

## Trusted host boundary

A trusted host owns a dedicated, idle SQLite connection and supplies a resolver. The resolver accepts only its own opaque connection context and returns a verified `Principal(subject)`, a verified delegated `Principal(subject, client)` or `None`. The resolver must derive the subject and any client identifier from independently verified host state. A caller-supplied actor name, client label, approval bit or credential claim cannot establish that state. The host must never expose bootstrap, connection handles, principals, scope objects or arbitrary method dispatch to ordinary HTTP or MCP callers. It must map permitted operations explicitly and require separate operator approval for mutations and exports.

The service calls the resolver every time, compares the result to the identity bound to the scope, and reads the current member and client grant in the same transaction as the operation. An unknown, expired or changed identity is denied. Plain JSON values and directly supplied Principal objects are rejected as connection contexts. Code with direct Python process control or database access has owner authority. This service cannot isolate hostile code in that process.

The following in-memory example uses a host-owned dictionary of synthetic handles. It exercises policy behavior without creating accounts or sending messages.

```python
import sqlite3
from membership import Membership, Principal

db = sqlite3.connect(":memory:")
host, member, client = object(), object(), object()
verified = {
    host: Principal("fixture-owner"),
    member: Principal("fixture-editor"),
    client: Principal("fixture-editor", "fixture-reader"),
}
service = Membership(db, verified.get)
owner = service.create(host, "workspace-a", approve=True)
invitation = owner.invite("fixture-editor", "editor", approve=True)
editor = service.bind(member, "workspace-a")
joined = editor.accept(invitation["invite_id"], approve=True)
editor.put("brief", "Weekly review · مراجعة أسبوعية", note="Internal", approve=True)
grant = editor.grant("fixture-reader", "read", approve=True)
reader = service.bind(client, "workspace-a")
assert reader.read() == editor.export(approve=True)["records"]
editor.revoke_client("fixture-reader", version=grant["version"], approve=True)
try:
    reader.read()
except PermissionError:
    pass
else:
    raise AssertionError("Revoked client retained access")
owner.revoke("fixture-editor", version=joined["version"], approve=True)
db.close()
```

## Roles and grants

|Caller|Authority|
|---|---|
|Owner|Bootstrap is host-only. The owner can invite, promote, demote or revoke other members. Ownership cannot be handed off by these methods.|
|Editor|May inspect the roster, invite viewers and promote or revoke viewers. Cannot modify an owner, a peer editor or their own role.|
|Viewer|May read their own records and notes, export their own records and issue read grants. Cannot write records or change membership.|
|Delegated client|May read the granting user's current records. A read-write grant also permits writing values while the member is an owner or editor. No notes, management, export or further delegation.|
|Pending invitee|May accept only the invitation associated with their own verified identity and workspace. The invitation ID alone gives no access.|

Use `scope.permissions()` for the current effective operations. Its role string describes the underlying member. A delegated client must use the narrower actions list. Every operation independently rechecks authorization. The trusted host should read `scope.members()` immediately before displaying a role change and pass the selected member's returned version to `scope.set_role(subject, role, version=version, approve=True)` or `scope.revoke(subject, version=version, approve=True)`. Client grants use `scope.clients()` and their own versions. A stale selection raises `membership.Conflict`. Missing authorization raises `PermissionError`.

Each transaction serializes its check and effect. The service explicitly commits or rolls back only its own work and refuses to join an existing transaction. Use one dedicated connection per worker under normal SQLite thread rules. Revocation blocks the first subsequent read or write after commit. It cannot recall a result already returned by an earlier read. Reinvitation creates a new membership generation. Previously bound scopes, records and client grants stay unavailable to the new generation. Regranting a client also requires rebinding. A downgrade to viewer retires delegated write grants.

## Data scope and limits

The primary data partition includes workspace, verified subject and membership generation. Use ASCII opaque identifiers up to 96 characters. Values and private notes may contain up to 4,096 Unicode characters, including English and Arabic. `scope.export(approve=True)` returns a JSON-ready object with schema `flowstack/subject-1`, the current tenant and subject, and the current generation's ordered key/value records. It excludes every note, member list, grant, invitation and unrelated row. There is no export-by-subject argument. Revocation retains older rows in storage. An independent retention, deletion and backup policy is needed before handling customer records. This narrow export does not establish compliance with jurisdiction-specific data rights.

## Verification

Run `python -B -m unittest discover -s tests -p test_membership.py -v`. The suite uses two connections to one named in-memory SQLite database per test. It covers scope revocation, two workspaces with matching keys, separate subjects, private notes, expired identities, regranting, role confirmation, stale dialogs and rollback after an interrupted grant update. No external identity or real client session is tested.
