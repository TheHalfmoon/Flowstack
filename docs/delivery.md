# Local consent and delivery simulation

The Python API in [distribution.py](../distribution.py) records decisions and simulates channel outcomes. It has no network client, account access, timer or publication adapter. A receipt with `simulated_success` represents a local test result only. The separate Postral workflow still transfers pending drafts only.

## Try a reviewed action

Run the following with Python 3.11 or newer from the repository root. It uses a new in-memory state and never sends a message.

```python
from distribution import apply

state = {}
payload = {"kind": "inquiry", "targets": ["Lake", "Cedar", "Birch"]}
preview = apply(state, {"action": "preview", "payload": payload})["result"]
print(preview)
# In an interactive client, show the complete preview and wait for explicit approval.
command = {"action": "confirm", "payload": payload, "id": preview["id"], "approved": True}
confirmed = apply(state, command)
state = confirmed["state"]
attempt = apply(state, {"action": "dispatch", "id": preview["id"]})
state = attempt["state"]
assert attempt["result"]["status"] == "simulated_success"
assert apply(state, command)["state"] == state
```

Each call returns `state` and `result`. The inputs remain unchanged. All results include `simulated: true`. Commands and field names are case-sensitive. Extra fields fail validation.

## Review and confirm

Use `preview` with a payload from this table. Show the exact payload and any current policy fields before approval. The ID binds the payload and policy version. A preview does not add a journal entry.

| Kind | Other required payload fields | Local behavior |
|---|---|---|
| `inquiry` | `targets` array of three distinct names | Duplicate confirmations resolve to one request. |
| `feedback` | `message` | Only the reviewed message is included. Existing notes stay separate. |
| `subscription` | `account`, `stream` | Explicit confirmation records one pending opt-in. Viewing a report never enrolls anyone. A pending request cannot enable delivery. |
| `digest` | `account`, `stream`, `week`, `channel`, `report_id` | Use Monday in YYYY-MM-DD and channel `email` or `slack`. Each account and stream can record one success per week per channel, including across revised report IDs. |
| `tiktok` | `account`, `asset`, `caption`, `scheduled_at` | Requires an enabled simulated grant and a separate disclosure choice. The timestamp is checked only when explicitly advancing the simulation. |

Use opaque local IDs with 1–96 ASCII letters, digits, hyphens or underscores for accounts, streams, assets and reports. No address or remote endpoint is needed. Messages and captions allow up to 2,000 characters. Schedule and dispatch timestamps use UTC whole seconds such as `2026-03-08T12:00:00Z`.

## Simulate controls

The following independent commands illustrate policy changes. Each requires explicit local approval.

```json
[
  {"action":"preference","account":"lake","stream":"weekly","enabled":true,"approved":true},
  {"action":"grant","account":"lake","enabled":true,"approved":true},
  {"action":"disclosure","account":"lake","value":"own_brand","approved":true}
]
```

Choose `organic`, `own_brand` or `paid_partnership` for the simulated disclosure. Set `enabled` to false to suppress one stream or revoke the simulated grant. Re-enabling a scope cannot revive work approved under a previous revision.

- `view` takes no other fields. It returns a request count and ordered action summaries without request bodies. `status` takes an ID and returns its local record.
- `cancel` takes a preview or job ID. It blocks pending work and invalidates the original preview. A subsequent preview can start a fresh review. Completed simulations retain their receipts.
- `dispatch` takes a confirmed ID. Set `fail` to true to simulate one failed attempt. Retry the same ID to avoid repeating a successful channel. For TikTok include `now` to advance the simulated clock. Early requests remain queued.
- A changed stream returns `suppressed`, a revoked grant returns `authorization_withdrawn` and a changed disclosure returns `approval_stale`. Each blocks a new attempt. A revised policy requires another preview and confirmation.

## Integration boundary

Keep the journal in a trusted, profile-specific store. Validate restored state with `validate(state)`, serialize operations, and persist the replacement state atomically against the expected workspace identity and revision. Refuse mutations without the operator's approval. Read-only calls are `view`, `status` and `preview`.

The journal retains reviewed text, local references, settings and simulated outcomes. Treat it as private. It is limited to 500 recorded changes and 256 KiB. A full journal rejects additional changes. Validation replays the local decisions for consistency. It cannot authenticate an outside source. Copying state into a different profile or discarding the journal invalidates the consent history.

Run `python -B -m unittest discover -s tests -p "test_distribution.py"` for the synthetic checks covering P010, P054–P056, P060, P067, P074 and P075. No external service, real grant, provider receipt or scheduler is qualified.
