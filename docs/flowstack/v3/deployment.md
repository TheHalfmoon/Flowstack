# Private staging and recovery

**Release hold.** This is a configuration for a dedicated, controlled Linux host using synthetic accounts. No stack was started. Deploy the integrated revision containing the site, migration files, worker and journal commands. The infrastructure branch alone cannot serve the product. Do not enable real identities, billing, customer data, external messages or public ingress.

## Topology and assumptions

[Compose](../../../deploy/compose.yaml) builds the [application image](../../../deploy/Dockerfile) from the repository root using the existing Python requirements unchanged. The image runs as UID/GID 10001 with a read-only root. [Build exclusions](../../../deploy/Dockerfile.dockerignore) keep operator profiles, credentials and database files outside the build. Use only a clean reviewed source archive. Python, PostgreSQL, Mailpit and Caddy base images are pinned by manifest digest. Digests were checked against Docker Hub tag metadata. Python package resolution still includes version ranges and transitive dependencies. Preserve the resolved inventory, image digest and signed build provenance before relying on repeatability. Review new pins and licenses before changing images.

| Component | Boundary and failure behavior |
|---|---|
| [Caddy](../../../deploy/Caddyfile) | Only 127.0.0.1 port 8443 publishes the HTTPS site, including dashboard, account, API and MCP paths. A private development CA serves flowstack.localhost. Incoming scheme and host are set at the proxy. No automatic public certificate requests. |
| Web | Gunicorn serves Django and WhiteNoise over the internal network. Public status page success is a liveness check. Check database health separately. No application port is published. |
| [Preparation and worker](../../../deploy/stage.py) | Preparation checks schema drift, migrates, checks the erasure journal and collects static assets before service startup. Web and worker repeat the journal check. A single worker runs `python -m django tick`, waits 60 seconds after each successful run and records a heartbeat. No concurrent ticks. A failed tick stops the process, with up to three failure restarts configured. A heartbeat older than 180 seconds is unhealthy. |
| [PostgreSQL 17](../../../deploy/init.sql) | Internal persistent data volume. Only the database receives the administrative password. The app connects as a non-superuser owning its staging database. Separate migration and runtime roles before production. |
| [Mailpit](https://mailpit.axllent.org/docs/configuration/runtime-options/) | SMTP inside the private network. Test inbox at HTTP 127.0.0.1 port 8025. No relay, forwarding credentials or durable mailbox. Anyone on the host may view test reset links. Keep the host single-purpose and restrict host access. |
| External data and storage | Both container networks are internal. Live providers, external OAuth credentials and commercial payment integrations are disabled. Network policy must also deny host forwarding. Static assets are disposable and recreated. There is no bucket, object upload, cloud key or durable media store. Keep media off until tenant-scoped keys, access checks, encryption, deletion, quotas, backup and restore are proven. |

## Operator preparation

Use a current Docker Engine (28 or later) and Compose v2.24+ with BuildKit, on a controlled host. No Docker socket mount. Do not expose loopback through tunnels, port forwarding or a shared development proxy. Use a separate profile and synthetic identities. Protect Docker permissions and every directory mentioned below.

1. Set `FLOW_SECRETS_DIR` to a private absolute directory outside the checkout. Provision three **different** randomly generated printable ASCII strings, at least 50 characters each, in files `flow_secret`, `app_password` and `db_admin`. Use secret management for creation and rotation. The directory must be private, with file permissions or ACLs that allow the corresponding container UIDs to read their individual mounts. Compose file-based secrets retain host ownership. Protect backups and do not print values in logs. PostgreSQL initialization runs once. A change to the mounted password alone cannot rotate an existing database role.
2. Set `FLOW_ERASURE_DIR` to a separately protected, durable, backed-up directory outside the checkout and database volume. For an entirely **new** installation only, provision an empty regular `ledger.jsonl` file. The directory and file must belong to container UID/GID 10001 with modes 0700 and 0600 respectively. Verify user namespace mappings. Never create, truncate or replace a missing journal on an existing installation. A missing or suspect journal blocks restoration and service. Hold the system offline until operators recover the authoritative journal and verify continuity. Preserve independent append-only copies beyond the oldest usable database backup.
3. The fixed container path is `FLOW_ERASURE_LOG=/erasures/ledger.jsonl`. The bind mount refuses automatic directory creation. Ensure no two installations use it simultaneously. Verify the mount and its last independently recorded checkpoint out of band. An empty replacement cannot be detected by existence checks alone.
4. Use a reviewed integrated source revision. Run the following from the repository root **only in an authorized test environment**. Verify migration safety, command availability, image provenance and secret mounts before starting. Stop active traffic and jobs before re-running preparation.

```sh
python -B -m unittest deploy.test_stage
docker compose -f deploy/compose.yaml config --quiet
docker compose -f deploy/compose.yaml build prepare
docker compose -f deploy/compose.yaml up -d
docker compose -f deploy/compose.yaml ps -a
```

Preparation must exit zero. Check the journal command, migration state and static CSS before using the site. Review Django deployment warnings individually. No HSTS preload or subdomain policy is intended on this local test origin. Verify local TLS using the staging CA public certificate from `/data/caddy/pki/authorities/local/root.crt` in the edge container. Verify its fingerprint independently, use a dedicated test trust store and never distribute the CA key. Confirm `https://flowstack.localhost:8443/status/` with certificate validation. Confirm the English and Arabic pages, sign-up, verification in the test inbox, workspace isolation and logout. The local transport cannot prove interoperability with hosted assistants.

## Monitoring, backup and recovery

Watch health, task age, retries, suppressed delivery, deletion journal continuity, database capacity, volume space and certificate expiry. Investigate stalled work before restarting. Keep logs access controlled and redact account identifiers, message bodies, credentials and URL parameters. The preview has no managed alert delivery. On any confidentiality or restoration concern, stop edge, web and worker first. Keep an operator incident record outside the repository.

For a backup rehearsal use a POSIX host, a new restricted encrypted destination outside the source tree and a fresh file name. Set `FLOW_BACKUP` to that absolute file name. Save the revision, image inventory, migration state, backup timestamp, checksum and latest independent journal checkpoint. Check the dump catalog before an isolated restore. A catalog listing does not prove restoration.

```sh
umask 077
set -euC
docker compose -f deploy/compose.yaml exec -T db pg_dump -U postgres -d flowstack -Fc > "$FLOW_BACKUP"
docker compose -f deploy/compose.yaml exec -T db pg_restore --list < "$FLOW_BACKUP" > /dev/null
```

For recovery, stop traffic, workers and mail collection. Freeze writes. Use a separate project on an isolated recovery host, the exact backup-compatible source revision and an empty PostgreSQL volume. Restore the latest independently protected erasure journal, including all deletions made **after** the database backup. Verify continuity before proceeding. Use the original approved secrets and preserve the existing image or rebuild it under the same review. Never restore the journal from an older database snapshot or launch web and worker before reconciliation.

```sh
docker compose -p flowstack-recovery -f deploy/compose.yaml up -d --wait db
docker compose -p flowstack-recovery -f deploy/compose.yaml exec -T db pg_restore -U postgres -d flowstack --exit-on-error --single-transaction < "$FLOW_BACKUP"
docker compose -p flowstack-recovery -f deploy/compose.yaml run --rm --no-deps prepare reconcile
docker compose -p flowstack-recovery -f deploy/compose.yaml run --rm --no-deps prepare prepare
```

The third command invokes `python -m django reconcile_erasures --offline` only on explicit operator request. It is separate from routine startup. Verify erasure replay, old session rejection, suspended dispatch, tenant isolation, export completeness, balances and outstanding job leases while still offline. Check restored audit and deletion records without disclosing private content. Do not resume dispatch automatically. Reopen only after independent approval and checks of current consent. Record restoration time and data loss against separately agreed objectives. Retain the prior installation offline until the rehearsal is accepted. Roll back application images only with a compatible schema. Otherwise repeat the isolated restore and journal replay.

## Disposable recovery job

The [hosted verification workflow](../../../.github/workflows/saas.yml) creates two fresh databases inside its ephemeral service container. It inserts synthetic records into the first, streams a custom-format dump to the second, then records a later account and workspace deletion against the first. [Verification](../../../tools/verify_restore.py) replays the later journal twice in the second database, checks the retained export, revokes the restored sessions and checks recipient and monitor suspension. This is a runner-only job. Never run it on an existing service. No dump, journal or credential is uploaded as an artifact. Passing this job would leave encrypted offsite recovery, disaster timing and operator readiness open.

## Qualification still required

Compose configuration expansion and five isolated command tests do not establish deployment readiness. Run the image build, cold start, TLS and asset inspection, request limits, private mail delivery, restart, worker failure and full backup-with-post-backup-deletion rehearsal on an authorized host. Independently approve production ingress, identity, provider licenses, object storage, outbound mail, billing, backups, restore targets, telemetry and incident response before any public service. No production target or remote automation is enabled by this package.
