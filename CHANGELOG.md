# Changelog

This file records **operational and system-level changes** to the Cardinal
Lakerunner CloudFormation stacks — what an operator updating an existing install
needs to know: new or changed parameters, changed defaults, new manual steps,
image bumps, IAM and security-group changes, and resource replacements. It is
not an exhaustive code log; see the git history and linked PRs for that.

Versions are the published Git tags / S3 prefixes (`v0.0.NNN`). To bring an
install up to date, read every entry from the version you are on up to your
target version and apply the noted upgrade actions. Earliest recorded version is
v0.0.114.

## v1.7.35

**Image bumps: lakerunner v1.98.11 → v1.99.0, maestro v1.130.0 → v1.130.1.** No
new or changed parameters, no upgrade action. No schema migrations in either
image.

- lakerunner: LogQL queries are parsed by an in-house parser instead of the
  Loki one.
- lakerunner: remote-write histograms with out-of-range bucket indexes are
  bounded instead of consuming unbounded memory.
- lakerunner: webhook notifications may target an allowlisted host that
  resolves to an internal address.
- lakerunner: downloaded segments are checked against their object size.
- maestro: deleting a bucket warns about the organizations mapped to it and
  removes those mappings in the same transaction.
- maestro: dependency security fixes.

## v1.7.34

**New service: `backfill-manager`.** No new or changed parameters, no upgrade
action, no image change. No new IAM or security-group rules: the service uses
the existing process-tier role and security group.

- The process tier gains one always-on Fargate task (1 vCPU, 4 GiB),
  `backfill-manager`, with its own log group `/cardinal/backfill-manager`. It
  runs the log count rule history backfills that Maestro's backfill UI
  (v1.7.32) requests. Until now those requests stayed queued.
- Like the other process-tier services, it is scaled to zero while a schema
  migration runs and restored afterwards.

## v1.7.33

**Image bump: lakerunner v1.98.9 → v1.98.11.** No new or changed parameters, no
upgrade action. No schema migrations; maestro is unchanged (v1.130.0).

- lakerunner: a query worker reserves local disk before downloading a segment,
  and refuses or cancels the download when there is not enough room instead of
  filling the disk. Downloads shared between queries and segments being read
  are protected from eviction under disk pressure.
- lakerunner: log ingest builds the additional search index (sidecar) for new
  log segments by default. An organization that has explicitly turned it off
  stays off.
- lakerunner: dependency and static-analysis security fixes.

## v1.7.32

**Image bumps: lakerunner v1.98.8 → v1.98.9, maestro v1.129.12 → v1.130.0.** No
new or changed parameters, no upgrade action. No schema migrations in either
image.

- lakerunner: counter metrics keep their history across UTC midnight.
- lakerunner: raw and metric queries keep separate time bounds.
- lakerunner: query workers evict cached segments that are not in use, and
  report cache misses as metrics.
- lakerunner: a raw log query waits for its workers to register before
  reporting a failure.
- lakerunner: built with Go 1.27.5 and `golang.org/x/net` 0.64.0 for security
  fixes.
- maestro: a Logs Explore query can be turned into a prefilled materialization
  rule, and organization members can create materializations.
- maestro: adds a UI for backfilling the history of a log count rule. **These
  stacks still do not run the `backfill-manager` process that executes the
  requests**, so a history request stays queued.
- maestro: editing a Metrics or Logs rule keeps its scope, selectors, filters
  and source.

## v1.7.31

**Image bump: lakerunner v1.98.6 → v1.98.8, and query workers get 100 GiB of
ephemeral storage.** One new optional parameter, `QueryWorkerEphemeralStorage`;
no upgrade action. Maestro is unchanged (v1.129.12). Lakerunner applies additive
schema migrations to `lrdb` and `configdb` (new tables, columns and triggers,
and a replaced segment-expiry function; no segment rows are rewritten). With the
default `MIGRATION_SCALE_DOWN=auto`, ingest pauses while they run and queries
keep serving.

- query-worker tasks now have 100 GiB of Fargate ephemeral storage, up from the
  20 GiB default, for the local segment cache. AWS bills the 80 GiB above the
  included 20 GiB per running task. Set `QUERY_WORKER_EPHEMERAL_STORAGE`
  (21-200 GiB) on the services driver to change it; an update without it gets
  100 the first time and keeps the stack's value after that. Other services keep
  the 20 GiB default.
- lakerunner: raw log and span queries return only rows inside the requested
  time window. Rows up to 10 seconds outside it could be returned before, and
  counted against the query limit.
- lakerunner: metric and trace ingest retries when the expression catalog
  cannot be read, instead of treating the organization as having no
  materialization rules.
- lakerunner: adds an admin API for backfilling the history of a log count
  rule. **These stacks do not run the `backfill-manager` process that executes
  the requests**, and the pinned maestro has no UI for them, so a request
  submitted directly to the admin API stays queued.

## v1.7.30

**Image bump: lakerunner v1.98.5 → v1.98.6.** No new or changed parameters, no
upgrade action. No schema migrations; maestro is unchanged (v1.129.12).

- lakerunner: a query worker whose local segment cache is full now range-reads
  log segments directly from object storage instead of failing the query.
- lakerunner: aggregate and tag reads recover when the worker's disk fills
  instead of erroring.

## v1.7.29

**Image bumps: lakerunner v1.98.4 → v1.98.5, maestro v1.129.10 → v1.129.12.**
No new or changed parameters, no upgrade action. Both apply additive schema
migrations on startup: lakerunner adds catalog tables and two row triggers on
`log_seg` (no segment rows are read or rewritten); maestro adds service-key
columns and a role check.

- lakerunner: a log query that cannot read part of its data now ends
  with an error (`INCOMPLETE_RESULT`, stream status `incomplete`) instead of an
  empty or partial result reported as `ok`.
- lakerunner: a query worker downloads each cold segment once. Concurrent
  requests for the same segment could replace the file under a running query,
  which failed with `LKIDX verified bundle identity mismatch`.
- lakerunner: repeated log-aggregate queries over settled time windows are
  served from a result cache that survives compaction.
- maestro: any query stream that does not end `ok` is treated as failed.
  Dashboard panels show an incomplete-result state with a retry instead of
  partial data.
- maestro: **behavior change** — only organization owners can create or manage
  org API keys; members no longer can. Keys belonging to a disabled or removed
  user are revoked automatically.
- maestro: dashboard fixes (concurrent edits no longer overwrite each other,
  unsaved-edit prompt, double-click no longer creates duplicates, heatmap
  panels keep their type when edited).

## v1.7.28

**Image bump: maestro v1.129.8 → v1.129.10.** No new or changed parameters, no
upgrade action. Maestro applies one small additive schema migration of its own
on startup (a nullable progress column on storyboard milestones); lakerunner is
unchanged, so lakerunner migrations do not re-run.

- maestro: storyboards open on an Overview of every milestone, and each
  milestone shows its progress (In progress / Decided / Unverified) apart from
  whether the evidence supports it. The Illustrate action is removed. Existing
  `?scene=N` links still open the same milestone.
- maestro: Explore → Logs service and level filters no longer get stuck.

## v1.7.27

**Image bump: maestro v1.129.7 → v1.129.8.** No new or changed parameters, no
upgrade action. Maestro applies one small additive schema migration of its own
on startup (a nullable "created by" column on organization API keys); lakerunner
is unchanged, so lakerunner migrations do not re-run.

- maestro: organization members, not only owners, can now open Settings → API
  Keys and create API keys. Members can revoke the keys they created; owners
  can still revoke any key. Viewers have no access. Keys created before this
  version can only be revoked by an owner.

## v1.7.26

**Image bump: maestro v1.129.6 → v1.129.7.** No new or changed parameters, no
new migrations, no upgrade action.

- maestro: Settings → API Keys now labels the organization's keys "API Keys"
  ("Create API Key") instead of "Ingest API Keys". Same keys, no behaviour
  change: one key both sends data to Lakerunner and queries it.

## v1.7.25

**Image bump: maestro v1.129.2 → v1.129.6.** No new or changed parameters, no
upgrade action. Maestro applies two small additive schema migrations of its own
on startup (webhook delivery-attempt log, SLO publisher state); lakerunner is
unchanged, so lakerunner migrations do not re-run.

- maestro: Explore → Logs columns can be resized and reordered by dragging
  their headers (layout saved per browser; Columns → Reset restores it).
- maestro: Last 1, 5 and 10 minutes time-range presets.
- maestro: log rows open expanded by default, with a Collapse all / Expand all
  toggle; a click still opens or closes a single row.
- maestro: saved queries show live results as variables are edited.
- maestro: alert webhook deliveries record each attempt with its HTTP status,
  and the webhook timeout is configurable per notification group.

## v1.7.24

**Image bumps: lakerunner v1.98.1 → v1.98.4, maestro v1.128.4 → v1.129.2.**
No new or changed parameters, no new migrations, no upgrade action.

- lakerunner now serves Logs search-box queries (`|~ "(?i)text"`) from the
  token index by default instead of a regex scan of every log body
  (`QUERY_LOG_DEFAULT_TOKEN_SEARCH` now defaults on).
- maestro: Logs Explore message search is case-insensitive again (and indexed
  with this lakerunner); service suggestion rows show the real `service_name`;
  storyboard UI updates.

## v1.7.23

**Image bump: maestro v1.128.0 → v1.128.4.** This maestro reads the issuer's
OIDC discovery document (`<OidcIssuerUrl>/.well-known/openid-configuration`)
and takes the signing keys from its `jwks_uri` unless `OidcJwksUrl` is set.
It also logs OIDC compatibility checks at startup (`OIDC check <code>: …`
lines in the Maestro log stream), and the `JWT issuer mismatch` warning now
shows the token's `iss` next to the expected one.

**New parameters (external IdP):**

- `OidcExpectedIssuer` (default empty = `OidcIssuerUrl`): the `iss` Maestro
  requires. Set it when the discovery document at `OidcIssuerUrl` names a
  different issuer, e.g. a custom URL fronting Amazon Cognito. Symptom
  without it: sign-in succeeds, then every API call 401s and the Maestro log
  shows `JWT issuer mismatch`.
- `OidcDebug` (default `false`): log a summary of each distinct sign-in token
  (issuer, audience, algorithm, claim names; never email or name values).

`OidcJwksUrl` is now optional for any IdP that publishes discovery; existing
values keep working. No resource replacements.

Note: the v1.128.4 image is not cosign-signed (the release workflow's signing
step failed); it is otherwise the normally built and smoke-tested release.

## v1.7.22

**Image bump: maestro v1.127.3 → v1.128.0.** First maestro that reads
`OIDC_BEARER_TOKEN` (the `OidcBearerToken` parameter added in v1.7.21); on
v1.127.3 the parameter was silently ignored, so Cognito installs always sent
the access token. Cognito operators: set `OidcBearerToken=id` and make
`OidcIssuerUrl` the user-pool URL
(`https://cognito-idp.<region>.amazonaws.com/<pool-id>`), which is what Cognito
puts in `iss` regardless of any custom hosted-UI domain.

## v1.7.21

**Image bumps: lakerunner v1.92.0 → v1.98.1, maestro v1.99.10 → v1.127.3.**

**Resource replacement: one process service per worker role.** lakerunner
v1.94+ runs each `process-<signal>` worker as exactly one role, named by
`LAKERUNNER_PROCESS_ROLE`, and refuses to start without it (there is no
combined mode). `services-process` therefore replaces the three
`process-{logs,metrics,traces}` ECS services with eight, mirroring the helm
chart (lakerunner chart 4.0+):

| signal  | services |
|---------|----------|
| logs    | `process-logs-ingest`, `process-logs-compact` |
| metrics | `process-metrics-partition`, `process-metrics-materialize`, `process-metrics-compact`, `process-metrics-rollup` |
| traces  | `process-traces-ingest`, `process-traces-compact` |

Each role service gets its own task definition, CloudWatch log group
(`/cardinal/process-<signal>-<role>`, the old `/cardinal/process-<signal>`
groups are deleted) and CPU autoscaler. The existing `Process{Logs,Metrics,
Traces}{Memory,MinReplicas,Replicas}` parameters are unchanged in name and
default but now apply to **every role service of that signal**, so the
steady-state task count rises from 3 to 8 at the default floor of 1, and the
autoscaler ceiling is per role. `process-metrics-materialize` is capped at 16
tasks, the seeded metric partition layout, and carries
`LAKERUNNER_METRIC_PARTITIONS=16` so the binary refuses a layout that no longer
matches. The `ProcessLogsServiceName` / `ProcessMetricsServiceName` /
`ProcessTracesServiceName` outputs are replaced by one
`Process<Signal><Role>ServiceName` output per service.

Upgrade action: update the services stack. The migration service runs the
lakerunner v1.98.1 schema migrations first; the old process services are
deleted and the new ones created in the same update (expect a short ingest
pause while the new tasks start; SQS buffers the notifications). Check the
account's Fargate vCPU quota covers the larger task count. Nothing else to set.

Notable upstream changes carried by these images:

- lakerunner v1.93–v1.98: pre-ingest metric partitioning for every org (the
  `metric.partitioned_ingest` setting is gone; counter_increase materialization
  is credited by the partition owners); process workers split by role (above);
  a durable native query daemon per query-worker pod with resident registry and
  block-index state; series-sharded range folds and a closed-wave partial cache
  for metric queries; an opt-in `series_blocks` SSE query format with gzip
  streams (maestro v1.127 requests it); a large PromQL conformance pass (native
  and delta histograms, subqueries, vector matching, `*_over_time` folds,
  remote-write names kept verbatim); logs `line_format` field references and
  nested attribute values ingested as JSON text; alert evaluation closes
  incidents of disabled or deleted rules; Go 1.27.3.
- maestro v1.100–v1.127: Investigation Storyboards (live per-session
  investigations, supervision with verdicts and relayed owner decisions,
  tags, visibility and sharing, public links, Story generation, sessions
  panel, phone layouts); log field extraction from any JSON-valued field;
  redesigned invitation and alert emails; license-expiry banner for org owners;
  `MAESTRO_RELIABILITY_ENABLED` defaults back to off; Bedrock Converse omits
  temperature for Claude 5 / Opus 4.7+; the `:latest` maestro image tag is no
  longer published (this stack pins by digest and is unaffected).

## v1.7.20

**New parameters: Maestro login through a customer-supplied OIDC IdP.** Setting
`OidcIssuerUrl` points Maestro at the customer's IdP (Okta, Entra ID, Keycloak,
...) instead of the bundled DEX. The parameters mirror the maestro helm chart's
`OIDC_*` / `MCP_OAUTH_*` settings, and the services driver sets each from the env
var of the same name: `OIDC_ISSUER_URL`, `OIDC_CLIENT_ID`, `OIDC_AUDIENCE`,
`OIDC_JWKS_URL`, `OIDC_SUPERADMIN_GROUP`, `OIDC_EMAIL_CLAIM`,
`OIDC_EMAIL_VERIFIED_CLAIM`, `OIDC_DISPLAY_NAME_CLAIMS`, `OIDC_GROUPS_CLAIM`,
`OIDC_EXTERNAL_ID_CLAIM`, `OIDC_TRUST_UNVERIFIED_EMAILS`, `MCP_OAUTH_ENABLED`,
`MCP_OAUTH_ISSUER`, `MCP_OAUTH_AUDIENCE`, `MCP_OAUTH_AS_METADATA_PROXY`,
`MCP_OAUTH_SELF_SIGNUP`. See
[`docs/operations/maestro-sso.md`](docs/operations/maestro-sso.md).

With `OidcIssuerUrl` set, the stack removes the dex container, its target group,
`/dex` listener rule and log group, and Maestro keeps TLS verification on
(`NODE_TLS_REJECT_UNAUTHORIZED=0` is now set only with DEX).
`DEX_ADMIN_PASSWORD_HASH` is required only when DEX is in use; a stack Rule
enforces it, and another refuses `McpOauthEnabled=true` without an external
issuer.

No upgrade action. With the defaults (DEX), updating the services stack rolls
the maestro task to pick up the new, all-default env vars.

## v1.7.19

**Changed default.** process-logs now sets `LAKERUNNER_SCALING_PIPELINE_DEPTH=2`
(lakerunner's log-worker default is 1). Each task works two items at once so
S3 and database I/O overlaps processing; native index builds stay serialized
(`LAKERUNNER_SCALING_WORKER_SLOTS` remains 1). Previously a backlogged task
idled at roughly 40% CPU, below the 50% autoscaling target, so it never scaled
out. Expect higher per-task CPU and somewhat higher memory and scratch-disk use.

No upgrade action. Updating the services stack rolls process-logs.

## v1.7.18

**New parameters.** `ProcessLogsMinReplicas`, `ProcessMetricsMinReplicas` and
`ProcessTracesMinReplicas` (default 1, the previous hardcoded value) set the
CPU autoscaler's floor for each process-* service, which is also created at that
count. The services driver passes them from `PROCESS_LOGS_MIN_REPLICAS`,
`PROCESS_METRICS_MIN_REPLICAS` and `PROCESS_TRACES_MIN_REPLICAS`; unset keeps
the current value. Each must not exceed its `Process*Replicas` cap (default 10).

Changing a minimum also sets that service's desired count to it, so a service
the autoscaler had scaled above the new minimum briefly drops to it and is
re-scaled on CPU.

No upgrade action.

## v1.7.17

**Image bump.** Default `MaestroImage` v1.97.16 → v1.99.10 (digest-pinned).

Maestro v1.99.10 extends Investigation Storyboards: acts (a storyboard is
updated by appending an act), shareable public links with per-org and
per-storyboard controls, link-preview cards, folders, and semantic + full-text
search in `storyboard__find`. It adds saved queries in Logs Explore,
text-box dashboard variables, dashboard short links (`/l/<code>`), and a
rich Slack alert card with the UI's chart. Fixes `histogram_*` queries over
histogram metrics, Test alert returning 500, and deleted alert rules lingering
as `deletion_pending`; picks up dependency security fixes.

mcp-gateway applies seventeen new additive migrations to the `maestro`
database at startup (storyboard shares, acts, folders, search index, saved
queries, short links). The search index uses `vector`, which the db-init
container already creates. No new parameters. New environment variables are
all optional with safe defaults; `MAESTRO_TRUSTED_PROXY_HOPS` is left unset,
which keeps the previous `trust proxy` behaviour.

Upgrade action: redeploy the services stack. Only the maestro task
definition changes; the migrator does not rerun.

## v1.7.16

**Fix: the services driver now waits for the stopped writers to actually
exit before running the migration.** With `MIGRATION_SCALE_DOWN`, the driver
scales the process and control services to zero, but previously it only
waited for their running task count to reach zero. The control task sits
behind the admin-api target group, so it stays up for the target group's
300-second deregistration delay after leaving RUNNING. Its containers
(admin-api, sweeper, monitoring, alert-evaluator) kept working lrdb through
the whole migration. The driver now polls until every task of each stopped
service has exited.

Expect ingest to pause about five minutes longer on an update that reruns
the migrator. New driver env: `MIGRATION_DRAIN_TIMEOUT` (seconds, default
900) and `MIGRATION_DRAIN_POLL` (default 10). If the tasks have not exited
within the timeout, the driver restores the services and does not execute
the change set.

Upgrade action: none for the stacks; use the v1.7.16 drivers for future
deploys. No template changes.

## v1.7.15

**Changed default: `LakerunnerMigrateForceDirty` is now `true`** (driver env
`MIGRATION_FORCE_DIRTY`, default `true`). A `lrdb` or `configdb` left dirty
by a failed migration is recovered on the next deploy instead of needing a
manual fix. The driver now always passes the value, so an existing install
switches to `true` on its next deploy even if it previously ran with `false`.

That first deploy changes the migrator command, so the migrator runs once more
(a no-op on a clean database) and, under `MIGRATION_SCALE_DOWN=auto`, the
writers are scaled to zero for the couple of minutes it takes.

Upgrade action: redeploy the services stack. If you override `LAKERUNNER_IMAGE`
with a lakerunner older than v1.92.0, set `MIGRATION_FORCE_DIRTY=false`: an
older migrator rejects `--force-dirty` and the update rolls back.

## v1.7.14

**Image bump.** Default `LakerunnerImage` v1.91.0 → v1.92.0 (digest-pinned).

**Writers stop around migrations.** When an update touches the migration
child (an image bump, for example), `deploy-lakerunner-services.sh` scales the
`process-*`, `pubsub-sqs`, and control services to zero before executing the
change set, so the migrator never runs against live workers. It restores their
task counts and autoscaling afterwards, whether the update succeeds, fails, or
the driver is interrupted. Ingest pauses for the migration; queries keep
serving. `MIGRATION_SCALE_DOWN=auto|always|never` (default `auto`) controls
this. The identity running the driver now also needs `ecs:DescribeServices`,
`ecs:UpdateService`, and `application-autoscaling:DescribeScalableTargets` /
`RegisterScalableTarget`.

**New parameter `LakerunnerMigrateForceDirty`** (default `false`; driver env
`MIGRATION_FORCE_DIRTY=true|false`). When `true`, the migrator runs
`lakerunner migrate --force-dirty`: a `lrdb` or `configdb` left dirty by a
failed migration is rewound to the previous version and the failed migration
re-runs. Each migration file is a single transaction, so a failed one left no
partial schema. It is a no-op on a clean database. It needs a
`LakerunnerImage` of v1.92.0 or later; an older image override rejects the
flag. The `maestro` database is separate (`McpMigrateRecoverFromDirty`).

Lakerunner v1.92.0 edits two lrdb migrations from v1.88.0 in place
(`1788315695_metric_rollup_epoch_manifest`, `1788412040_drop_metric_rollup_epoch`)
to take their table locks up front with a lock timeout and retry. They could
deadlock against running workers and leave the database dirty. Installs that
already applied them are unaffected. An install stuck dirty at either
version recovers by deploying with `MIGRATION_FORCE_DIRTY=true`. Query changes: `service_name=~".+"` tag
discovery is answered from object metadata.

**Committed drivers carry the release version.** `scripts/deploy-*.sh` in the
repo now default `STACK_VERSION` to the newest version in this changelog
instead of `dev`, so the drivers at a release tag are that release's drivers.

Upgrade action: redeploy the services stack. No new migrations run on a
clean database.

## v1.7.13

**Image bump.** Default `LakerunnerImage` v1.90.1 → v1.91.0 and
`MaestroImage` v1.96.2 → v1.97.16 (both digest-pinned).

Lakerunner v1.91.0 is a query release: PromQL conformance fixes (unary minus,
`__name__` handling under name-dropping functions, duplicate-labelset
rejection), rate/increase/delta over exact histograms, a counter staleness
fix, and faster grouped counts answered from C2 postings and partition stats.
No lakerunner schema migrations.

Maestro v1.97.16 adds Investigation Storyboards (authoring tools, receipts,
and the `/storyboards` viewer), a heatmap panel kind, and device-flow
dashboards/alerts/telemetry scopes for `/cardinal:connect`. Security fixes:
the MCP gateway no longer echoes the Lakerunner API key and redacts
credentials in receipts, and `execute_sql` is now enforced read-only at the
database (for Postgres, a read-only transaction) rather than only
lexically. mcp-gateway applies four new migrations to the `maestro` database
at startup (receipts and storyboards tables). No new extensions, parameters,
or environment variables.

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.12

**Image bump.** Default `MaestroImage` v1.95.32 → v1.96.2 (digest-pinned).

Maestro v1.96.2 adds a per-service log freshness dashboard, a shared hover
crosshair with axis labels, click-to-pin and drag-to-zoom on dashboard
charts, and carries the unit and Y-axis label through Add to Dashboard from
Explore. It also fixes API-key dashboard writes, stops Logs Explore from
refreshing while a query is running, and picks up dependency security fixes
(including grpc v1.83.2 in the MCP gateway). No new parameters, environment
variables, or database migrations.

Upgrade action: redeploy the services stack. Only the maestro task
definition changes; the migrator does not rerun.

## v1.7.11

**Image bump.** Default `LakerunnerImage` v1.90.0 → v1.90.1 (digest-pinned).

Lakerunner v1.90.1 turns histogram-valued query results on by default and
fixes a scan bound for rows written under a re-typed metric name
(cardinalhq/lakerunner#1727).

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.10

**Image bump.** Default `LakerunnerImage` v1.88.3 → v1.90.0 (digest-pinned).

**Changed default.** The `process-logs` task now sets
`LAKERUNNER_FEATURES_LOG_EMBEDDED_C2_INDEX=true`, enabling the embedded C2
log index by default. This mirrors the helm chart default flip that landed
with lakerunner v1.90.0. Newly written log segments carry the embedded
index; segments written before the upgrade are unchanged and remain
queryable.

Lakerunner v1.90.0 folds the C2 ranged-read, hydration, and concurrency
flags into the code path (they are now unconditional), serves the Prometheus
and Loki HTTP APIs as façades over the native endpoints, and carries a run
of PromQL native-histogram and reset-handling fixes.

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

**Known upgrade issue (from v1.7.9 or earlier).** The lakerunner v1.90.0
migration drops `bootstrapped` from `metric_series_catalog_state` and
`log_rid_catalog_state`, a column the previous image still reads. Between the
migrator finishing and the process tier rolling (about 2–3 minutes), every
ingest attempt by the old `process-{logs,metrics,traces}` tasks fails with
`column "bootstrapped" does not exist`, and those inputs are **quarantined**
rather than retried, so that window of telemetry is missing from queries.
Nothing is deleted: the raw objects stay in the raw bucket and the
quarantined rows are kept for 7 days before the sweeper purges them. Fresh
installs are unaffected.

Recovery, after the services stack reaches `UPDATE_COMPLETE`: in the
`lakerunner` database (credentials in `cardinal-db-master`; reachable from a
one-off task in a private subnet with `ControlSecurityGroupId`), return the
quarantined ingest inputs to the queue. Set the lower bound to just before
the upgrade started:

```sql
WITH revived AS (
  UPDATE input_table
  SET claim_state = 'new', attempt_count = 0, claimed_by = NULL,
      claim_token = NULL, claimed_at = NULL, lease_expires_at = NULL
  WHERE claim_state = 'quarantined' AND action = 'ingest'
    AND received_at >= '<upgrade start, UTC>'
  RETURNING organization_id, instance_num, signal, action, frequency_ms,
            timebox, materialized, level, file_size, received_at
)
INSERT INTO fetch_lane_summary (organization_id, instance_num, signal, action,
  frequency_ms, timebox, materialized, unclaimed_count, unclaimed_bytes,
  oldest_received_at, last_touched_at, level)
SELECT organization_id, instance_num, signal, action, frequency_ms, timebox,
       materialized, count(*), sum(file_size), min(received_at), now(), level
FROM revived
GROUP BY organization_id, instance_num, signal, action, frequency_ms, timebox,
         materialized, level
ON CONFLICT (organization_id, instance_num, signal, action, frequency_ms,
             timebox, materialized, level)
DO UPDATE SET
  unclaimed_count = fetch_lane_summary.unclaimed_count + EXCLUDED.unclaimed_count,
  unclaimed_bytes = fetch_lane_summary.unclaimed_bytes + EXCLUDED.unclaimed_bytes,
  oldest_received_at = LEAST(fetch_lane_summary.oldest_received_at, EXCLUDED.oldest_received_at),
  last_touched_at = now();
```

The new tasks pick the inputs up within a minute and the gap fills in.
Validated in the test account on a v1.7.9 → v1.7.11 upgrade.

## v1.7.9

**Image bumps.** Default `LakerunnerImage` v1.87.2 → v1.88.3 and
`MaestroImage` v1.95.11 → v1.95.32 (both digest-pinned).

Lakerunner v1.88.x is a log-index and metrics-rollup release: bounded log
index build memory, reuse of ingest postings and index runs for log
compaction, paced log-index reconciliation backlog, and corrected METRICv2
rollup ownership with the rollup epoch machinery removed so live rollups no
longer block. Maestro v1.95.32 brings Logs Explore fixes (sort/empty-result
table stability, severity UNKNOWN badge, `|=` message clauses and "message
matches"), anomaly-severity sorting on Metrics Explore, Kubernetes event and
object-change history in the infra map, and new BIND 9 and Headscale
dashboard packs.

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.8

**Image bumps.** Default `LakerunnerImage` v1.87.1 → v1.87.2 and
`MaestroImage` v1.95.10 → v1.95.11 (both digest-pinned).

Lakerunner v1.87.2 fixes segment pruning for fingerprint-scoped log
aggregates grouped by unindexed fields (cardinalhq/lakerunner#1447). Maestro
v1.95.11 includes the latest Logs Explore, Traces, and reliability authoring
fixes, including bounded high-cardinality tag values and native-histogram
percentile tiles.

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.7

**Image bump.** Default `LakerunnerImage` v1.87.0 → v1.87.1
(digest-pinned). This patch reuses log-index partition caches during index
generation (cardinalhq/lakerunner#1444).

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.6

**Image bumps.** Default `LakerunnerImage` v1.81.0 → v1.87.0 and
`MaestroImage` v1.94.1 → v1.95.10 (both digest-pinned).

Worth flagging on the lakerunner bump (six upstream releases, v1.82–v1.87):
metric ingest is now metric-v2 only — the Format=1 lkrn path is removed
(cardinalhq/lakerunner#1428) — with exact cumulative counters and histograms
on by default (#1417, #1362); the linked log-index accelerator is enabled end
to end (#1432, #1437); and the worklane quarantines repeatedly-failing inputs
instead of retrying them forever (#1320). No stack-side parameter or sizing
change is required.

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.5

**Image bumps.** Default `LakerunnerImage` v1.79.2 → v1.81.0 and
`MaestroImage` v1.93.3 → v1.94.1 (both digest-pinned).

Worth flagging on the lakerunner bump: DuckDB and direct parquet segment
reading are gone (cardinalhq/lakerunner#1296, #1301, #1303) and the
lkrn-native query engine is now the only query path (#1298). Query workers no
longer carry the DuckDB runtime; no stack-side parameter or sizing change is
required, but it is a large change under the query tier. Also included:
structured-log filter execution in LogQL (#1297) and several alerting fixes —
fingerprint incident lifecycle (#1300), exception rules firing on any step
at/above `min_count` rather than every step (#1302), and notifier fallback for
rules with no bound webhook actions (#1295).

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.4

**Image bumps.** Default `LakerunnerImage` v1.79.1 → v1.79.2 and
`MaestroImage` v1.93.1 → v1.93.3 (both digest-pinned).

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.3

**Image bumps.** Default `LakerunnerImage` v1.79.0 → v1.79.1 and
`MaestroImage` v1.93.0 → v1.93.1 (both digest-pinned).

Behavior change worth flagging on the lakerunner bump: per-`(rule, group_key)`
suppression window is now applied to every alert rule
(cardinalhq/lakerunner#1290 → spec `kb/specs/alerting/suppression-window.md`).
While a group_key keeps firing, its incident stays open and silent; once the
group has been quiet for the whole window, the incident auto-resolves and a
fresh firing after that opens a new one. Static-threshold and anomaly
incidents therefore resolve after the full quiet window rather than the
first ok tick — effective default resolve latency is 300s. Existing rules
back-filled to the 300s default at migration; currently-open incidents are
seeded to the migration timestamp so they do not burst-resolve on the first
tick post-cutover.

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.2

**Image bumps.** Default `LakerunnerImage` v1.76.2 → v1.79.0 and
`MaestroImage` v1.87.8 → v1.93.0 (both digest-pinned).

Upgrade action: redeploy the services stack. The `LakerunnerImage` change
reruns the migrator before the service tiers update, as designed.

## v1.7.1

**ECS tasks now inherit the service's tags.** Every ECS service sets
`PropagateTags: SERVICE`, so the tasks it launches carry the same five tags.
Fargate cost allocation bills against *task* tags, not service tags, and
CloudFormation cannot tag a task directly — so before this the largest
recurring line item in an install was untagged, and a deployer role that gates
on resource tags saw untagged tasks.

Upgrade action: redeploy the services and satellite-services stacks. Note that
ECS applies tags only to tasks it launches *after* the change — verified: the
stack update alters the service in place and leaves the running tasks alone,
still untagged. To tag them without waiting for the next image bump, force a
deployment per service once the stack settles:

```sh
aws ecs update-service --cluster <cluster> --service <name> --force-new-deployment
```

Do this inside the same window as any other tag work, since it is the task
launch — not the stack update — that applies the tags.

Two resource types remain untaggable and are not covered: security-group
**rules** (`AWS::EC2::SecurityGroupIngress` has no `Tags` property; the
security groups themselves are tagged) and Application Auto Scaling
**scalable targets / scaling policies** (likewise no `Tags` property). Both
are CloudFormation limitations, not omissions.

## v1.7.0

**Consistent resource tagging.** Every Cardinal-created resource now carries
the same five tags — `Name`, `Project=cardinal`,
`Application=cardinal-lakerunner`, `Component`, `ManagedBy` — from a single
helper (`naming.cardinal_tags`). Previously the nested children emitted no
`Application` tag (so ~40% of an install's resources were invisible to an
`Application` filter), and each root stack carried its own copy of the tag
builder.

The deploy drivers now also pass `Project` / `Application` / `ManagedBy` as
**stack** tags on every change set. CloudFormation propagates those to
resource types the templates cannot tag directly — ALB listeners and listener
rules, Cloud Map namespaces and services, the IAM server certificate — which
previously carried only `aws:cloudformation:*` tags.

Upgrade action: redeploy each stack to apply the tags. Tag-only changes; no
resource is replaced. Note that stack tags are re-applied from the driver on
every deploy, so tags added by hand to a Cardinal stack will be dropped.

**New stack: `cardinal-satellite-cwmetrics`.** Streams an account's CloudWatch
metrics into the satellite's existing raw bucket under `cwmetrics-raw/`, via a
CloudWatch metric stream and a Firehose delivery stream. It is a producer-only
add-on, not a second satellite: it creates no bucket, no queue and no
cross-account role, so the metrics arrive over the existing ingest queue and
the existing `cardinal-satellite-access` role. Deploy with
`scripts/deploy-satellite-cwmetrics.sh` after `satellite-infra-base`; it takes
`SATELLITE_INFRA_BASE_STACK` and `ORGANIZATION_ID` (use the same org UUID as
this account's satellite-services stack). Metric-stream output format is plain
CloudWatch JSON and is deliberately not a parameter — `opentelemetry1.0` is a
double conversion that emits OTLP summary form. No upgrade action for installs
that do not want CloudWatch metrics.

**`satellite-infra-base`: S3 notifications are now prefix-filtered.** The raw
bucket previously notified the ingest queue for every created object; it now
notifies only for `otel-raw/` and `cwmetrics-raw/`. This keeps Firehose's
failed-record output (`cwmetrics-errors/`) out of the ingest path. Upgrade
action: none for standard installs — the shipped collector config writes under
`otel-raw/`. If you run a hand-edited collector config that writes to a
different prefix, its objects will stop being ingested until that prefix is
added to `INGEST_PREFIXES` in the generator.

**`satellite-infra-base`: ingest queue gained a dead-letter queue.** A new
`RawIngestDlq` (14-day retention) plus redrive at `maxReceiveCount: 5`, and the
main queue's visibility timeout is now 90s (was the 30s default) so an
in-flight message is not redelivered mid-processing and charged a redrive
attempt. Without a DLQ, a message that can never be processed is redelivered
for the full retention period, and once it outlives Lakerunner's 1h ingest
dedup window it re-ingests the same object and writes duplicate segments. Both
changes are in-place updates; no resource is replaced and no data is affected.
New output: `RawDlqArn`. Upgrade action: redeploy the satellite-infra-base
stack, then check the DLQ depth occasionally — a non-zero depth means objects
are failing to ingest.

**Image bump:** lakerunner `v1.75.0` → `v1.76.2`, maestro `v1.87.3` → `v1.87.8`,
otel-collector `v1.8.0` → `v1.10.0`.
Upgrade action: redeploy the root stack. The lakerunner bump retriggers the DB
migrator (reruns once, idempotent) before the service tiers update.

**Maestro task changes required by maestro v1.87.8.** Two settings the new
image needs, both applied automatically by the stack:

- `db-init` now creates the `vector`, `pgcrypto` and `citext` extensions in the
  `maestro` database. mcp-gateway's startup preflight requires them to exist;
  its migrations no longer create them, so without this the maestro service
  never starts and the deployment circuit breaker fails the stack.
- The bundled mcp-gateway runs with `MCP_ALLOW_NO_AUTH=true`. It now fails
  closed on a missing API key; its port has no target group and no
  security-group ingress, so it is reachable only over loopback within the
  maestro task.

Upgrade action: none beyond redeploying — the extensions are created on the
next maestro task start. The DB master credentials already have the privileges
required (RDS `rds_superuser`).

**Self-telemetry now reaches the install's own collector.** The service tiers
receive the collector endpoint in `LAKERUNNER_SELF_TELEMETRY_ENDPOINT` instead
of `OTEL_EXPORTER_OTLP_ENDPOINT`. A license that carries its own telemetry
endpoint overrides the latter, so on such a license the install's collector
previously received nothing. With the self var, a licensed install ships to
both (license endpoint primary, collector secondary) and an install whose
license carries no endpoint ships to the collector alone — no duplication in
either case. Upgrade action: redeploy the services stack; no parameter
changes.

## v1.6.6

**Image bump:** lakerunner `v1.69.1` → `v1.75.0`, maestro `v1.74.0` → `v1.87.3`,
dex `v0.4.0` → `v0.5.0`.
Upgrade action: redeploy the root stack. The lakerunner bump retriggers the DB
migrator (reruns once, idempotent) before the service tiers update.

## v1.6.5

**Image bump:** lakerunner `v1.69.0` → `v1.69.1`. Upgrade action: redeploy the
root stack. The lakerunner bump retriggers the DB migrator (reruns once,
idempotent) before the service tiers update.

## v1.6.4

**Image bump:** lakerunner `v1.68.0` → `v1.69.0`, maestro `v1.73.1` → `v1.74.0`.
Upgrade action: redeploy the root stack. The lakerunner bump retriggers the DB
migrator (reruns once, idempotent) before the service tiers update.

## v1.6.3

**Image bump:** lakerunner `v1.67.1` → `v1.68.0`, maestro `v1.72.1` → `v1.73.1`.
Upgrade action: redeploy the root stack. The lakerunner bump retriggers the DB
migrator (reruns once, idempotent) before the service tiers update.

## v1.6.2

**Image bump:** lakerunner `v1.67.0` → `v1.67.1`. Upgrade action: redeploy the
root stack. The lakerunner bump retriggers the DB migrator (reruns once,
idempotent) before the service tiers update.

## v1.6.1

**Image bump:** lakerunner `v1.65.0` → `v1.67.0`, maestro `v1.71.0` → `v1.72.1`.
Upgrade action: redeploy the root stack. The lakerunner bump retriggers the DB
migrator (reruns once, idempotent) before the service tiers update.

## v1.6.0

**Back out satellite mapping; restore single bootstrap bucket + ingest queue.**

- **Removed:** `SATELLITE_CONFIG` / `SATELLITE_CONFIG_FILE` / `CENTRAL_COLLECTOR_NAME` /
  `SATELLITES_PARAM_NAME` driver env vars and the corresponding SSM compose+write step.
  The driver no longer synthesizes `/cardinal/satellites` or writes any SSM parameter.
- **Removed stack parameter:** `SatellitesParamName` (from root and maestro child).
- **Restored stack parameters:** `QueueUrl` and `QueueRoleArn` (root + services-process child);
  `QueueUrl` is sourced from `RawQueueUrl` and `QueueRoleArn` from `LakerunnerAccessRoleArn`
  on the satellite-infra-base stack, same as prior to v1.5.0.
- **Restored:** `MAESTRO_BOOTSTRAP_BUCKET_NAME/REGION/CLOUD_PROVIDER/COLLECTOR_NAME` env vars
  on the maestro container (and the `BucketName` parameter it reads from); Maestro provisions
  the single output bucket storage line via these on first start.
- **Restored:** `SQS_QUEUE_URL`, `SQS_REGION`, `SQS_ROLE_ARN` env vars on the `pubsub-sqs`
  container (from `QueueUrl`/`QueueRoleArn` parameters).
- **IAM:** `ResolveCardinalSsm` statement removed from the `ExecutionRole`
  (generated by `lakerunner-infra-base`); the SSM grant is no longer needed.
  Redeploy infra-base to drop the statement from the role. Operators who maintain
  a custom execution role may remove the `/cardinal/*` SSM grant.
- **Numbered-queue + autoregister remain gone** (as of v1.5.0): `QueueUrl<n>`,
  `QueueRegion<n>`, `QueueRoleArn<n>`, `PubsubAutoRegister`, and
  `PubsubAutoRegisterWritesToInstance` are NOT restored.
- **Image bump:** lakerunner `v1.63.1` -> `v1.65.0`, maestro `v1.68.0` -> `v1.71.0`.
  These images drop the satellite/JSON-sync bucket model; per-org bucket mapping is
  now managed in the Maestro superadmin UI. otel/dex/db_init unchanged.
- **Upgrade action:** remove `SATELLITE_CONFIG*` env vars from deploy invocations.
  The `/cardinal/satellites` SSM parameter (if written by a v1.5.x deploy) may be
  deleted manually — it is no longer read by any component.
  Redeploy infra-base so the `ExecutionRole` loses the now-unnecessary SSM grant.

## v1.5.1

**Image bump — unblocks v1.5.0 satellite mapping.**

- **Images:** lakerunner `v1.61.2` → `v1.63.1`, maestro `v1.66.5` → `v1.68.0`.
  These are the qualifying versions referenced by v1.5.0: `pubsub-sqs` reads SQS
  queues from configdb (not env), and Maestro consumes `MAESTRO_SATELLITE_CONFIG`.
  v1.5.1 is the first release safe to deploy with satellite mapping.
- **Upgrade action:** redeploy the services stack to pick up the new image pins
  (this retriggers DB migrations from the lakerunner image, as always). No
  parameter changes beyond those already documented for v1.5.0.

## v1.5.0

**Satellite collector mapping via `SATELLITE_CONFIG` → SSM → Maestro.**

- **New:** satellite collector configuration is now delivered to Maestro as
  `MAESTRO_SATELLITE_CONFIG` via SSM parameter `/cardinal/satellites`. The
  deploy driver (`deploy-lakerunner-services.sh`) auto-synthesizes the central
  `normal` collector (collector name `lakerunner`, from the install's bucket /
  queue / region) and merges it with any operator-supplied read-only or satellite
  collectors from `SATELLITE_CONFIG` / `SATELLITE_CONFIG_FILE`. The merged JSON
  is written to SSM before the stack deploys. Maestro's provisioning worker
  reconciles the JSON into lakerunner's configdb on startup and on subsequent
  reconcile cycles.
- **Removed stack parameters:** `QueueUrl`, `QueueRoleArn`, `QueueUrl<n>`,
  `QueueRegion<n>`, `QueueRoleArn<n>` (numbered satellite queues) and
  `PubsubAutoRegister`, `PubsubAutoRegisterWritesToInstance` (autoregister).
  The `pubsub-sqs` container no longer receives any SQS env vars; it reads
  queues from configdb on the new lakerunner image.
- **New driver env vars:** `SATELLITE_CONFIG` (inline JSON), `SATELLITE_CONFIG_FILE`
  (path), `CENTRAL_COLLECTOR_NAME` (default `lakerunner`),
  `SATELLITES_PARAM_NAME` (default `/cardinal/satellites`).
- **New stack parameter:** `SatellitesParamName` (default `/cardinal/satellites`),
  forwarded to the Maestro child.
- **IAM:** the shared `ExecutionRole` (generated by `lakerunner_infra_base.py`,
  threaded into every task definition including maestro) now grants
  `ssm:GetParameters` / `ssm:GetParameter` on
  `arn:${Partition}:ssm:${Region}:${Account}:parameter/cardinal/*` (the install's
  own SSM namespace) via a new `ResolveCardinalSsm` statement. This grant is
  required: without it ECS cannot resolve the `MAESTRO_SATELLITE_CONFIG` SSM
  Secret and maestro fails to start (`ResourceInitializationError` /
  `AccessDeniedException`). The generated role now includes it — redeploy the
  infra-base stack so the role updates before deploying the services stack. A
  `SATELLITES_PARAM_NAME` override is covered as long as it stays under
  `/cardinal/`. Operators who supply their own execution role MUST add this grant
  themselves.
- **Image dependency:** this release requires a lakerunner image in which
  `pubsub-sqs` reads SQS queues from configdb (not from env), and a Maestro image
  that consumes `MAESTRO_SATELLITE_CONFIG`. The bundled image pins in
  `cardinal-defaults.yaml` will be bumped to the qualifying versions in a
  follow-on release, gated on the upstream PRs merging. Do not deploy v1.5.0
  against the current image pins; wait for the image-bump release.
- **Brief ingestion gap on first deploy:** after the stack updates, `pubsub-sqs`
  polls no queues until Maestro's startup reconcile writes `sqs_queue_url` into
  configdb (typically within minutes). Ingestion resumes automatically.

**Upgrade actions (existing installs):**

1. **Move numbered-queue satellites into `SATELLITE_CONFIG`.** Any queues
   previously passed as `QUEUE_URL_1` / `QUEUE_REGION_1` / `QUEUE_ROLE_ARN_1`
   (and higher-numbered variants) must be moved into the `SATELLITE_CONFIG` JSON
   as `read-only` or `satellite` collectors with `bucket`, `sqsurl`, `region`,
   and optionally `role` fields. Until you do this, those satellites will not be
   polled. The central (install org) collector is auto-synthesized; do not
   redeclare it.
2. **Central collector name.** The default `CENTRAL_COLLECTOR_NAME=lakerunner`
   matches the legacy value written by older Maestro versions, so the first
   reconcile converts the existing unmanaged `organization_buckets` row to
   `external_json_config` in place (no duplicate `normal`, no manual migration).
   If your install used a different collector name, set
   `CENTRAL_COLLECTOR_NAME=<that name>` before deploying, or the reconcile will
   attempt to insert a second `normal` collector and be rejected.
3. **Lingering autoregister rows.** Any autoregister-created unmanaged satellite
   rows in configdb remain but have no `sqs_queue_url` and are never polled.
   They may be deleted manually; they do not cause errors.
4. **Remove `PUBSUB_AUTOREGISTER` / `QUEUE_URL_<n>` from your deploy
   invocation** before running the new driver version. The driver will exit with
   an error if those env vars are present and no longer recognized.

## v1.4.4

- **Spot is now disabled by default for the lakerunner side.** New build-time
  knob `lakerunner_capacity` in `cardinal-defaults.yaml`, default `ondemand`:
  the four autoscaled workers (process-logs, process-metrics, process-traces,
  query-worker) now run pure on-demand FARGATE instead of the previous Base=1
  on-demand + FARGATE_SPOT scale-out. This removes exposure to FARGATE_SPOT
  capacity shortages on the lakerunner tier. Set `lakerunner_capacity: fallback`
  to opt back into Spot scale-out. Deploy-critical singletons and the collector
  were already on-demand and are unaffected.
- Upgrade action: deploy v1.4.4. Expect a higher steady-state Fargate bill on the
  process and query-worker tiers (on-demand vs spot); set `lakerunner_capacity:
  fallback` before building if you want the prior Spot behavior.

## v1.4.3

- **Process-tier CPU autoscaling target lowered 90% → 50%.** The three process
  services (process-logs, process-metrics, process-traces) now scale out when
  average CPU crosses 50% instead of 90%, so they leave the 1-replica floor and
  scale toward `max_replicas` (10) under sustained ingest load much sooner. At
  90% a steady-but-not-saturated workload could stall at one replica and fall
  behind, delaying when data becomes queryable.
- Upgrade action: deploy v1.4.3; no manual steps.

## v1.4.2

- **Lakerunner bumped to v1.61.2.** Pod startup now tolerates a database schema
  that is *ahead* of the binary: a task whose image is older than the applied
  migrations starts and waits rather than failing, and migrations remain
  one-way (forward only). This makes a CloudFormation stack rollback safe across
  a migration — if an upgrade applies migrations and then fails, the rolled-back
  (older) tasks no longer crash on the newer schema. Bumping `LakerunnerImage`
  redeploys the migrator (reruns migrations as a no-op) before the service tier
  updates, as usual.
- Upgrade action: deploy v1.4.2; no manual steps.

## v1.4.1

- **Process workers now set a compaction target file size.** New env vars on the
  three process services: `LAKERUNNER_PROCESSING_LOGS_COMPACT_TARGET_FILE_SIZE`,
  `LAKERUNNER_PROCESSING_METRICS_COMPACT_TARGET_FILE_SIZE`, and
  `LAKERUNNER_PROCESSING_TRACES_COMPACT_TARGET_FILE_SIZE`, each set to `2097152`
  (2 MiB). Changes compaction output sizing only; no parameter, IAM, or resource
  changes.
- **`process-metrics` memory bumped to 4096 MiB** (from 2048), matching
  `process-logs`. The task definition rolls to the larger size on redeploy;
  ensure the cluster has Fargate capacity for the increase.
- Upgrade action: deploy v1.4.1; no manual steps.

## v1.4.0

- **lakerunner image bumped to `v1.61.1`** (from `v1.60.0`). The single
  `LakerunnerImage` drives every lakerunner task and the DB migrator, so the
  update redeploys `MigratorService` (reruns the idempotent migrator) before the
  service tiers roll. No parameter, IAM, or resource changes.
- **maestro image bumped to `v1.66.5`** (from `v1.66.0`). Default `MaestroImage`
  bump (digest-pinned multi-arch manifest); the Maestro service rolls to the new
  task definition on redeploy. No parameter, IAM, or resource changes.
- Upgrade action: deploy v1.4.0; no manual steps.

## v1.3.0

- **lakerunner image bumped to `v1.60.0`** (from `v1.57.1`). The single
  `LakerunnerImage` drives every lakerunner task and the DB migrator, so the
  update redeploys `MigratorService` (reruns the idempotent migrator) before the
  service tiers roll. As of this release the `process-{logs,metrics,traces}`
  workers no longer use DuckDB in-process — the heavy lifting moved to the `lkrn
  pack` subprocess. This stack never set the old DuckDB tuning env vars
  (`LAKERUNNER_DUCKDB_MEMORY_LIMIT`, `LAKERUNNER_DUCKDB_TEMP_DIRECTORY`,
  `MALLOC_ARENA_MAX`) and relies on binary defaults, so there is no parameter,
  env, or resource change. No IAM changes.
- **maestro image bumped to `v1.66.0`** (from `v1.62.10`). Default `MaestroImage`
  bump (digest-pinned multi-arch manifest); the Maestro service rolls to the new
  task definition on redeploy. No parameter, IAM, or resource changes.
- Upgrade action: deploy v1.3.0; no manual steps.

## v1.2.2

- **lakerunner image bumped to `v1.57.1`** (from `v1.54.0`). The single
  `LakerunnerImage` drives every lakerunner task and the DB migrator, so the
  update redeploys `MigratorService` (reruns the idempotent migrator) before the
  service tiers roll. No parameter or IAM changes. Upgrade action: deploy v1.2.2;
  no manual steps.

## v1.2.1

- **maestro image bumped to `v1.62.10`** (from `v1.62.4`). Default `MaestroImage`
  bump (digest-pinned multi-arch manifest). On redeploy the Maestro service rolls
  to the new task definition; no parameter, IAM, or resource changes. Upgrade
  action: deploy v1.2.1; no manual steps.

## v1.2.0

- **lakerunner image bumped to `v1.54.0`** (from `v1.51.5`). The single
  `LakerunnerImage` drives every lakerunner task and the DB migrator, so the
  update redeploys `MigratorService` (reruns the idempotent migrator) before the
  service tiers roll. No parameter or IAM changes. Upgrade action: deploy v1.2.0;
  no manual steps.

## v1.1.9

- **process-{logs,metrics,traces} now autoscale on CPU via native ECS
  Application Auto Scaling.** Each service gets a scalable target (min 1, max
  `Process*Replicas`) and a target-tracking policy on
  `ECSServiceAverageCPUUtilization` at 90% -- mirroring the Kubernetes HPA. The
  monitoring container no longer scales them (its `LAKERUNNER_AUTOSCALER_*` env
  is removed), and the control task role no longer carries
  `ecs:UpdateService` / `ecs:DescribeServices`. No customer-facing parameter
  changes; the `Process*Replicas` parameters keep their meaning (the autoscaler
  ceiling).
- **Deployer IAM:** the deploy principal now needs `application-autoscaling:*`
  (register/deregister scalable target, put/delete scaling policy, describe) and
  `cloudwatch` alarm actions (`PutMetricAlarm` / `DeleteAlarms` /
  `DescribeAlarms`) for the target-tracking alarms. First registration also
  creates the `AWSServiceRoleForApplicationAutoScaling_ECSService` service-linked
  role automatically; if your account lacks it, grant
  `iam:CreateServiceLinkedRole` for `ecs.application-autoscaling.amazonaws.com`.
  Upgrade action: extend your deployer policy before updating.

## v1.1.8

- **`deploy-lakerunner-services.sh` gains `PROCESS_LOGS_MEMORY` /
  `PROCESS_METRICS_MEMORY` / `PROCESS_TRACES_MEMORY`.** Optional env vars that
  set the Fargate task memory (MiB) for the process-{logs,metrics,traces}
  services. Each must be a valid Fargate CPU/memory combo (at 1 vCPU:
  2048-8192). Passed to the stack only when set, so an existing install's value
  carries forward on update unless you override it -- note this means a bumped
  template default (e.g. the v1.1.7 process-logs 4096) does NOT reach an existing
  install through a plain upgrade; set the matching env var on the services
  driver to apply a new size in place. No upgrade action if you are happy with
  your current sizing.

## v1.1.7

- **process-logs memory default `2048` -> `4096` MiB.** `ProcessLogsMemory`
  default doubled (still 1 vCPU; 4096 MiB is a valid Fargate combo). On redeploy
  the process-logs task definition revises and the service rolls; each
  process-logs task now reserves 4 GiB. If you pin `ProcessLogsMemory` via a
  parameter, it is unchanged. Note the autoscaler ceiling is unchanged
  (`ProcessLogsReplicas`, default 10), so peak reservation rises accordingly.
- **Image bumps: lakerunner `v1.51.3` -> `v1.51.5`, maestro `v1.60.3` ->
  `v1.62.4`.** Default `LakerunnerImage` and `MaestroImage` bumps (digest-pinned
  multi-arch manifests). On redeploy the DB migrator reruns (idempotent) before
  the service-tier stacks update. No new parameters or resource replacements;
  upgrade action is none if you use the defaults. If you pin the images via
  parameters, set them to the new versions explicitly.

## v1.1.6

- **Image bump: lakerunner `v1.51.1` -> `v1.51.3`.** Default `LakerunnerImage`
  bump (digest-pinned multi-arch manifest); this is the version that honors
  `LAKERUNNER_LOG_TRACKED_FIELDS` (below). On redeploy the DB migrator reruns
  (idempotent) before the service-tier stacks update. No new parameters or
  resource replacements; upgrade action is none if you use the defaults. If you
  pin `LakerunnerImage` via a parameter, set it to the new version explicitly.
- **process-logs now sets `LAKERUNNER_LOG_TRACKED_FIELDS`.** The process-logs
  task hardcodes the tracked-field set
  `service_name,environment_type,installation,proc_name,partition_id` — the log
  fields whose distinct values are rolled up into the fast tag-value lookup
  table at ingest, overriding lakerunner's compiled-in default
  (`k8s_cluster_name,k8s_namespace_name,service_name`). Requires a lakerunner
  image that honors this env var. No new parameters; on redeploy the
  process-logs task definition revises and the service rolls. Temporary until
  tracked fields get a Maestro UI; per-org admin-API config still overrides it.

## v1.1.5

- **Image bumps: lakerunner `v1.41.6` -> `v1.51.1`, maestro `v1.53.1` ->
  `v1.60.3`.** Default `LakerunnerImage` and `MaestroImage` bumps (digest-pinned
  multi-arch manifests). On redeploy the DB migrator reruns (idempotent) before
  the service-tier stacks update. No new parameters or resource replacements;
  upgrade action is none if you use the defaults. If you pin `LakerunnerImage` /
  `MaestroImage` via parameters, set them to the new versions explicitly.
- **Default `QueryWorkerReplicas` lowered from `8` to `4`.** On redeploy the
  lakerunner-query-worker service scales down to 4 tasks. If you rely on the
  previous count, set `QueryWorkerReplicas=8` explicitly.

## v1.1.4

- **Deploy drivers now reject non-ASCII input with a precise error.** Every
  operator-supplied value — environment variables / flags and the contents of
  input files (license token, DEX extra users JSON, certificate PEMs, policy
  JSON) — is validated before any AWS call. A value containing smart quotes,
  no-break spaces, or other non-ASCII or control characters now fails fast
  (exit 2) with a message naming the parameter, the offending character (e.g.
  `left double curly quote (U+201C)`), its line and byte position, and the
  plain-ASCII replacement to use. Previously such characters — typically
  introduced by pasting from a word processor, browser, or chat tool —
  flowed into the stack parameters and surfaced much later as confusing
  JSON or template errors. No template changes, no upgrade action; if a
  redeploy now fails the new check, the flagged value was already corrupt —
  fix it as the message says.

Script changes:

- `deploy-lakerunner-infra-base.sh`, `deploy-lakerunner-infra-rds.sh`,
  `deploy-lakerunner-services.sh`, `deploy-satellite-infra-base.sh`,
  `deploy-satellite-services.sh` (shared engine), `deploy-lakerunner.sh`

## v1.1.3

- **New optional parameter `PublicDnsName`** (default empty) on the
  lakerunner-services stack. Sets the DNS name the install is reached at
  (e.g. `lakerunner.example.com`) — typically a CNAME the operator points at
  the ALB (the stack's `AlbDnsName` output). When set, the Maestro/Dex OIDC
  issuer and redirect URLs and the `QueryApiUrl` output are derived from it
  instead of the raw `*.elb.amazonaws.com` name, so browser logins work
  through the vanity name; the supplied certificate
  (`CERTIFICATE_ARN`/`CERTIFICATE_BODY`) must match it. The deploy driver
  accepts it as `PUBLIC_DNS_NAME`. Leave it unset for the existing
  ALB-DNS-name behavior — no upgrade action, no resource replacement. Setting
  it on an existing install redeploys the Maestro service (new issuer env
  vars) and invalidates sessions issued under the old hostname.

Template changes:

- `cardinal-lakerunner-services.yaml`
- `cardinal-lakerunner/maestro.yaml` (parameter description only)

Script changes:

- `deploy-lakerunner-services.sh`

## v1.1.2

- **New optional parameter `NameSuffix`** (default empty) on the
  satellite-infra-base and satellite-services stacks, so multiple satellite
  stacks (e.g. one collector for prod and one for dev) can coexist in a single
  AWS account. When set, it is appended to the stacks' fixed physical names:
  the `cardinal-satellite-access` IAM role (account-global, the previous hard
  collision), the default raw bucket name
  `cardinal-otel-raw-<account>-<region>`, and the `/cardinal/otel-grpc` log
  group. Max 16 chars (lowercase alphanumeric and hyphens) to keep the default
  bucket name within S3's 63-char limit. The suffixed role still matches the
  central install's existing `cardinal-satellite-access*` assume-role grant,
  so no change is needed on the lakerunner side. The deploy drivers accept it
  as `NAME_SUFFIX`. Leave it unset on existing stacks: all names resolve to
  exactly their previous values — no upgrade action, no resource replacement.

## v1.1.1

- **Deploy-driver fix: inline `DEX_EXTRA_USERS` works and accepts multi-line
  JSON.** In v1.1.0 the driver's newline guard rejected every inline
  `DEX_EXTRA_USERS` value with a "contains a newline" error; the only working
  path was `DEX_EXTRA_USERS_FILE`. The guard is gone — the driver now flattens
  the JSON (newlines are insignificant whitespace) before passing it as the
  `DexExtraUsers` stack param, so multi-line values pasted into an env var or
  Jenkins param work. Driver-only change; no template changes, no upgrade
  action, no resource replacement.

## v1.1.0

- **New optional parameter `DexExtraUsers`** (NoEcho, default empty) on the
  lakerunner-services stack. Adds bundled-DEX login accounts beyond the admin:
  a JSON array of `{"email":...,"hash":"$2y$..."}` objects (optional
  `username`/`userID`). The deploy driver accepts it as `DEX_EXTRA_USERS`
  (inline, single-line JSON) or `DEX_EXTRA_USERS_FILE` (path to a JSON file).
  Leave it empty for the existing admin-only behavior — no upgrade action.
  Make any of the extra users a superadmin by also adding their email to
  `OIDC_SUPERADMIN_EMAILS`; otherwise an admin invites them to an org in the
  Maestro UI after their first login. Requires the bundled DEX image that
  supports `DEX_EXTRA_USERS` (shipped with this release's `DexImage` default);
  an empty value works on any prior image. No resource replacement.

## v1.0.1

- **lakerunner `v1.40.4` -> `v1.41.6`.** Default `LakerunnerImage` bump. On
  redeploy the DB migrator reruns (idempotent) before the service-tier stacks
  update. No new parameters or resource replacements.

## v1.0.0

First 1.0 release. No new parameters or resource replacements vs `v0.0.136`;
this tags the consolidated, production-ready state. Operator-facing changes
accumulated since `v0.0.136`:

- **Docs consolidated to two paths.** Production installs follow
  `docs/operations/production-deploy.md`; dev/test environments follow
  `docs/operations/dev-environment.md`. The legacy monolithic-model runbooks
  were retired (the per-stack model is the only supported one).
- **Releases now attach version-baked deploy drivers.** Each release attaches
  `deploy-*.sh` with `STACK_VERSION` baked in (matching the S3
  `lakerunner/<version>/scripts/` copies); the committed `scripts/*.sh` remain
  `dev`. Production should use the release-pinned drivers — see
  `scripts/README.md`.
- **Per-stack teardown driver added.** `dev-scripts/teardown-cardinal.sh`
  deletes the five `cardinal-*` stacks in reverse order and wipes the retained
  fixed-name survivors, leaving the VPC and ECS cluster intact (gated behind
  `CONFIRM=DELETE`).

No upgrade action beyond the usual redeploy.

## v0.0.136

- **maestro `v1.53.0` -> `v1.53.1`.** Picks up the fix for the fresh-install
  provisioning cold-start race (conductor #998): the Lakerunner provisioning
  worker now retries transient admin-api failures for ~29 min (capped backoff)
  instead of giving up after ~31s, so on a fresh install the org reliably lands
  in configdb without a manual maestro restart. **Upgrade action:** redeploy
  `lakerunner-services`.

## v0.0.135

- **cleanup task aws-cli image pinned + plumbed through defaults.** The
  `cardinal-cleanup` teardown task used a hardcoded
  `public.ecr.aws/aws-cli/aws-cli:latest`. It is now sourced from
  `cardinal-defaults.yaml` (`images.aws_cli`), pinned by digest
  (`2.34.63@sha256:c95a…`), and exposed as an `AwsCliImage` parameter on the
  cleanup stack (like the other image overrides). `dev-scripts/sweep-stranded-
  resources.sh` default and a new `cleanup-images.txt` manifest track the same
  pin. No upgrade action — affects only teardown, never a running install. Every
  image the project references is now a digest-pinned `public.ecr.aws` image.

## v0.0.134

- **Deploy driver now always sets `DbInitImage` from the baked, pinned default**
  (like `LakerunnerImage`/`MaestroImage`/`DexImage`), composed from
  `IMAGE_REGISTRY` + the locked `db_init` suffix. Previously `DbInitImage` was
  only passed when `DB_INIT_IMAGE` was set, so on a stack **update** it carried
  `UsePreviousValue` — meaning the v0.0.133 db-init image change (and any future
  bump) did **not** take effect on a plain redeploy. **Upgrade action:** redeploy
  `lakerunner-services` with the v0.0.134 driver; db-init moves to the pinned
  `postgres:18-alpine` automatically (no `DB_INIT_IMAGE` needed). `DB_INIT_IMAGE`
  remains a full-URI escape hatch. This stack is always on `public.ecr.aws`, so
  db-init follows `IMAGE_REGISTRY` like the other images.

## v0.0.133

- **db-init image: `ghcr.io/cardinalhq/initcontainer-grafana:latest` ->
  `public.ecr.aws/docker/library/postgres:18-alpine` (digest-pinned).** The
  maestro `db-init` container only ever used the image to run a one-line
  `psql ... CREATE DATABASE maestro`; it overrode the entrypoint and used none
  of the grafana tooling. Switch it to the official Postgres image (Docker
  Official Images, AWS-mirrored on public ECR; psql 18 matches the RDS major
  version), which is leaner, from a trusted publisher, digest-pinned (no more
  mutable `:latest`), and removes the only `ghcr.io` pull. **Upgrade action:**
  redeploy `lakerunner-services`. The `DbInitImage` default changes; if you
  pinned `DB_INIT_IMAGE` in a saved config, update it. No DB/data change
  (db-init is idempotent: `CREATE DATABASE ... || true`).

## v0.0.132

- **Image bumps: maestro `v1.50.0` -> `v1.53.0`, dex-customization `v0.2.0` ->
  `v0.3.0`.** Redeploy `lakerunner-services` to pick them up. The maestro task
  redeploys (brief blip on the singleton maestro/dex service); no data-bearing
  resource is replaced.
- **`dex-init` sidecar removed; `DexInitImage` parameter removed.** dex
  v0.3.0 renders its own `/etc/dex/config.yaml` at startup (gomplate over a
  baked template, from the same `DexClientId` / `DexAdminEmail` /
  `DexAdminPasswordHash` inputs as before), so the busybox `dex-init` init
  container is gone. The maestro task drops from six containers to five, and
  the `busybox` image is no longer pulled. **Upgrade action:** redeploy
  `lakerunner-services`. If you set the `DexInitImage` stack parameter or the
  `DEX_INIT_IMAGE` deploy-driver env var in a saved config, remove it — both
  no longer exist. No change to the DEX admin login or OIDC behavior.
- **dex container now runs with a writable root filesystem (was read-only),
  still as nonroot.** dex v0.3.0's entrypoint writes the rendered config to
  `/tmp`; on Fargate a read-only rootfs would require a writable `/tmp` volume,
  but empty Fargate volumes mount `0755 root:root` and the nonroot dex user
  can't write them. Rather than run dex as root or add an init container, the
  dex container leaves `ReadOnlyRootFilesystem` unset and uses the image's
  `1777` `/tmp` on the task's ephemeral storage. No upgrade action.

## v0.0.131

- **otel collector: added the `service_graph` connector** to
  `cardinal-otel-config.yaml` (generates service-graph metrics from spans).
  **Upgrade action:** redeploy `satellite-services` so the collector picks up
  the new config. No parameter or resource changes.

## v0.0.130

- **Internet-facing collector ALB is now actually reachable (ingest pipeline
  fix).** When `satellite-services` is deployed with `AlbScheme=internet-facing`,
  the collector ALB security group now adds a `0.0.0.0/0` ingress on the OTLP
  port (4318), mirroring the app ALB in `lakerunner-infra-base`. Previously the
  collector ALB only ever allowed `IngestSourceCidr` (default `10.0.0.0/8`)
  regardless of scheme, so an internet-facing collector sat in public subnets
  but its SG rejected everything outside RFC1918. This silently broke ingest on
  internet-facing installs: the lakerunner tier's self-telemetry (and any
  in-VPC sender) egresses via the VPC NAT gateway and arrives with a public
  source IP, so OTLP POSTs were dropped, nothing reached the raw bucket/queue,
  and the UI stayed empty even though every ECS service was healthy. **Upgrade
  action:** redeploy `satellite-services`; if it is internet-facing, the ALB SG
  gains a `0.0.0.0/0` rule on 4318 (it now accepts unauthenticated OTLP from any
  host — restrict at the network edge if that is a concern, or keep the ALB
  internal). Internal ALBs are unchanged (`IngestSourceCidr` only). No resource
  replacement.

## v0.0.129

- **Maestro UI now boots (dex theme fix).** The bundled DEX image moves to
  `dex-customization:v0.2.0`, which embeds the Cardinal login theme in the
  binary; the dex-init config drops the now-removed `frontend.dir:
  /srv/dex-cardinal/web` (a stale `frontend.dir` makes v0.2.0 fail to boot:
  `failed to load web static: open robots.txt: no such file or directory`).
  This is what made the Maestro service trip its deployment circuit breaker on
  fresh installs. **Upgrade action:** redeploy `lakerunner-services`; the dex
  container is replaced (new image + new config). No parameter changes.
- **`lakerunner-services` driver auto-generates its self-signed cert on a
  rolled-back recreate, not just when the stack is absent.** When no
  `CERTIFICATE_ARN`/PEM is supplied, the driver decides whether to generate a
  cert by stack status, mirroring the engine's recreate states: it generates
  when the stack is absent, `REVIEW_IN_PROGRESS`, or `ROLLBACK_COMPLETE` (all of
  which the engine creates fresh), and keeps the existing cert on a true
  in-place update (no ALB listener churn). Previously a bare existence check
  skipped generation for a `ROLLBACK_COMPLETE` stack the engine then recreated,
  leaving `CertificateArn` empty and failing the ALB HTTPS listeners with
  `Certificate ARN '' is not valid` — wedging any re-run after a failed first
  deploy. **Upgrade action:** none — driver-only behavior; no template or
  parameter changes.

## v0.0.128

- **Execution roles can take customer-supplied extra permissions.** The
  execution role in `lakerunner-infra-base` and the collector execution role in
  `satellite-services` gain an `ExecutionRoleExtraPolicyArns` parameter (CSV of
  managed-policy ARNs) appended to `ManagedPolicyArns` alongside
  `AmazonECSTaskExecutionRolePolicy`. Use this for air-gapped ECR pull-through
  first-pull (`ecr:BatchImportUpstreamImage` + repo auto-create), cross-account
  ECR, or KMS-encrypted repos (standard private-ECR pulls are already covered by
  the base policy).
- **Two driver inputs feed it** on `deploy-lakerunner-infra-base.sh` and
  `deploy-satellite-services.sh`: `EXECUTION_ROLE_POLICY_ARNS` (ready-made
  managed-policy ARNs) and `EXECUTION_ROLE_POLICY_JSON` / `_FILE` (a pasted IAM
  policy the driver flattens and turns into a customer-managed policy named
  `<STACK_NAME>-exec-extra`, then attaches by ARN — CFN can't inline a string
  policy without Lambda). The JSON path needs `jq` and IAM write permissions for
  the deployer. See `docs/air-gapped-images.md`.
- **Upgrade action:** none — both inputs are optional and default to today's
  behavior (base policy only). No resource replacement.

## v0.0.127

- **The locked-image + registry-prefix model now covers all stacks.** Following
  the satellite work in v0.0.126, `deploy-lakerunner-services.sh` no longer takes
  per-image `LAKERUNNER_IMAGE` / `MAESTRO_IMAGE` / `DEX_IMAGE` / `OTEL_IMAGE`
  overrides. The lakerunner, maestro, and dex images (our public ECR) are now
  baked (repo path + pinned digest) into the driver; set `IMAGE_REGISTRY` to
  your registry/pull-through-cache root to redirect all three with one knob
  (default `public.ecr.aws`). **Upgrade action:** anyone setting those per-image
  vars switches to `IMAGE_REGISTRY`.
- **External/utility images stay as explicit overrides.** busybox (dex-init) and
  the ghcr `initcontainer-grafana` (db-init) are not on our public ECR and are
  not governed by `IMAGE_REGISTRY`; mirror them via `DEX_INIT_IMAGE` /
  `DB_INIT_IMAGE` as before.
- **`VERSION` is now optional (`STACK_VERSION`) on every deploy driver**
  (`infra-base`, `infra-rds`, `services`, `satellite-infra-base`,
  `satellite-services`). Each published driver defaults to the version baked
  into it at publish time, so it deploys its own matching templates. `VERSION`
  remains a legacy alias. **Upgrade action:** none required.
- **lakerunner, maestro, dex are digest-pinned** in `cardinal-defaults.yaml`
  (multi-arch index digests), flowing into the template defaults. A new
  `lakerunner-images.txt` (in `generated-templates/`) lists the full
  mirror/scan surface for the application stack. No resource replacement.

## v0.0.126

- **Satellite collector image is now locked in the deploy driver; operators
  supply only a registry prefix.** `deploy-satellite-services.sh` no longer
  takes a full `OTEL_IMAGE` URI (the v0.0.125 input). Instead set `IMAGE_REGISTRY`
  to your registry/pull-through-cache root (default `public.ecr.aws`); the
  collector repo path and pinned tag/digest are baked into the published driver
  and only the prefix is operator-supplied. Example:
  `IMAGE_REGISTRY=<acct>.dkr.ecr.<region>.amazonaws.com/aws-public`. See
  `docs/air-gapped-images.md` (includes the first-pull IAM note for ECR
  pull-through). **Upgrade action:** anyone who set `OTEL_IMAGE` (only available
  in v0.0.125) must switch to `IMAGE_REGISTRY`.
- **`VERSION` is now optional, renamed `STACK_VERSION`.** The published driver
  defaults to the version baked into it at publish time, so it deploys its own
  matching templates. Set `STACK_VERSION` to target a different published
  version. `VERSION` is still accepted as a legacy alias, so existing automation
  keeps working. **Upgrade action:** none required.
- **otel collector image is digest-pinned.** `cardinal-defaults.yaml` now pins
  `cardinalhq-otel-collector:v1.8.0@sha256:9906…` (multi-arch index digest),
  which flows into the template default and `satellite-images.txt`. No resource
  replacement.

## v0.0.125

- **Air-gapped image mirroring for the satellite collector.** A generated
  `satellite-images.txt` (in `generated-templates/`) lists the upstream
  image(s) the `cardinal-satellite-services` stack runs, so they can be
  mirrored and scanned. To deploy from a private mirror, set `OTEL_IMAGE` to
  the full mirrored image URI when running `deploy-satellite-services.sh`; the
  script passes it as the literal `OtelImage` parameter. Unset preserves the
  template's public default. See `docs/air-gapped-images.md`. No upgrade action
  unless mirroring; no resource replacement.

## v0.0.124

- **Lakerunner now installs admin-key-only; Maestro is the sole owner of org
  content.** CloudFormation no longer seeds the organization, its storage line,
  or its ingest key into `configdb`. Three writers were removed: the
  `lakerunner-infra-base` `StorageProfilesParam` / `ApiKeysParam` SSM parameters
  (and the migrator import that consumed them), and the `migration` child's
  `ensure-storage-profile` sidecar. The org, its storage line (the central
  bucket, `otel-raw/`), and its ingest key are now provisioned at runtime by
  Maestro through Lakerunner's `/api/v1/provision` admin API. Admin-api auth is
  unchanged — it already seeds its first key from `cardinal-admin-key` via
  `ADMIN_INITIAL_API_KEY`.
  - **Parameters removed:** `lakerunner-infra-base` drops `OrganizationId`,
    `InitialIngestApiKey`, `StorageProfilesParamName`, `ApiKeysParamName` (and
    its `StorageProfilesParamName` / `ApiKeysParamName` outputs). The
    `migration` child drops `StorageProfilesParamName`, `ApiKeysParamName`,
    `OrgId`, `IngestBucketName`. `lakerunner-services` no longer threads the
    `*ParamName` outputs. `OrganizationId` now lives **only** on
    `lakerunner-services` (it feeds Maestro's `MAESTRO_BOOTSTRAP_ORG_ID`).
  - **Driver change:** `deploy-lakerunner-infra-base.sh` no longer requires
    `ORGANIZATION_ID` and no longer accepts `INITIAL_INGEST_API_KEY`,
    `API_KEYS_PARAM_NAME`, or `STORAGE_PROFILES_PARAM_NAME`.
    `deploy-lakerunner-services.sh` still requires `ORGANIZATION_ID`.
  - **Upgrade action:** none for existing installs — `configdb` is already
    populated and the migrator only seeds empty tables, so this is
    non-destructive to running stacks (it changes the fresh-install contract).
    On the infra-base driver, stop passing `ORGANIZATION_ID` /
    `INITIAL_INGEST_API_KEY` / `*_PARAM_NAME`. Operators who relied on a
    deterministic ingest key now create it in the Maestro UI rather than via
    `InitialIngestApiKey`.
- **Traces route to the cooked bucket; satellite raw-bucket grant narrowed.**
  Default `LakerunnerImage` bumped to `v1.40.4` (was `v1.40.0`): v1.40.4 fixes the
  trace ingest worklane to honor the read/write storage-profile split, so cooked
  traces redirect to the cooked bucket via `writes_to_instance_num` (like logs and
  metrics) instead of being written back to the satellite source bucket. The
  migrator shares this image, so the bump retriggers migrations on update.
  Accordingly the `cardinal-satellite-access` role (in `satellite-infra-base`) no
  longer grants `s3:PutObject` on the raw bucket — its statement Sid changes from
  `RawBucketReadWriteDelete` to `RawBucketReadDelete` (`s3:DeleteObject` stays for
  the poller's `delete_sources` cleanup). This also removes the prior risk of
  cooked trace segments aging out under the raw bucket's lifecycle expiry.
  - **Upgrade action:** redeploy `satellite-infra-base` (each satellite
    account/region) and `lakerunner-services`. The narrowed grant requires
    lakerunner **>= v1.40.4**; if you override `LakerunnerImage` below v1.40.4,
    trace ingest fails with `AccessDenied` on `s3:PutObject` against the raw
    bucket — stay on v1.40.4+.

## v0.0.123

- **`OrganizationId` is now a required, operator-chosen parameter (no default).**
  The canonical `12340000-...` default is removed from `lakerunner-infra-base`,
  `lakerunner-services`, and the nested `maestro`/`migration` children; each now
  requires a UUID (validated by `AllowedPattern`). This makes the bootstrap org
  predictable by choice so it can match a satellite deployed before the central
  install. (#188)
  - The org-onboarding flow: pick a UUID up front; deploy the satellite with it
    (`ORGANIZATION_ID` on `satellite-services`); install lakerunner with the
    **same** UUID. More orgs can be added later via the DB / Maestro.
  - **Upgrade action (required):** set `ORGANIZATION_ID` on the
    `deploy-lakerunner-infra-base.sh` (Job 1) and `deploy-lakerunner-services.sh`
    (Job 5) drivers — both now require it. Existing installs that used the
    canonical org must pass `ORGANIZATION_ID=12340000-0000-4000-8000-000000000000`
    explicitly to keep the same value (a different value would re-seed the
    config-source storage profile for a different org).
  - The org stays on **both** infra-base (seeds the authoritative config-source
    `storage_profiles` + `api_keys` SSM) and services (migration sidecar +
    Maestro). Use the same UUID in both.

## v0.0.122

- **`deploy-satellite-services.sh` now echoes the inputs it can see.** Before
  validating, the driver prints every required and optional input visible to the
  process (value, or `<unset>`) to stderr, so a `missing required: ...` failure
  is easy to diagnose. The usual cause is a value set as a plain shell variable
  but not exported, so the driver — a separate process — never receives it and
  it shows as `<unset>`. No behavior or parameter change.
  - Upgrade action: none.

## v0.0.121

- **`PubsubAutoRegister` now defaults to `true`.** New `lakerunner-services`
  deploys auto-register unseen satellite raw-bucket orgs and route their cooked
  output to `PubsubAutoRegisterWritesToInstance` (default `1`) without an extra
  flag. (#186)
  - Upgrade action: none to keep it on. To preserve the old off-by-default
    behavior, pass `PUBSUB_AUTOREGISTER=false` (driver) / set
    `PubsubAutoRegister=false`. Existing stacks keep whatever value they were
    deployed with until you re-apply.
- **pubsub-sqs can now consume multiple satellite SQS queues.** Beyond the
  primary (group-0) `QueueUrl`/`QueueRoleArn`, `lakerunner-services` adds
  numbered queue groups 1..10: `QueueUrl<n>` / `QueueRegion<n>` / `QueueRoleArn<n>`
  params, emitted as `SQS_QUEUE_URL_<n>` / `SQS_REGION_<n>` / `SQS_ROLE_ARN_<n>`
  on the pubsub-sqs container only when set. Each group carries its own region
  and assume-role, so the central poller reaches satellite queues in other
  accounts/regions. Driver env: `QUEUE_URL_<n>` / `QUEUE_REGION_<n>` /
  `QUEUE_ROLE_ARN_<n>` (`QUEUE_REGION_<n>` defaults to `REGION`).
  - Upgrade action: none. Set the numbered env vars to add satellites; the
    ceiling is 10 (bump `MAX_ADDITIONAL_QUEUES` to raise it).

## v0.0.120

- **Satellite installs are fully decoupled from the central account.** A
  satellite (`satellite-infra-base` + `satellite-services`, deployed as a
  same-account/region pair) may now live in the **same or a different AWS
  account** than the central lakerunner install — no satellite driver reads the
  central `lakerunner-infra-base` stack (a cross-account `describe-stacks` that
  could never have worked). (#185)
  - **Collector no longer uses a license.** `satellite-services` drops the
    `LicenseSecretArn` parameter, the collector exec-role
    `secretsmanager:GetSecretValue`, and the `LICENSE_DATA` container secret —
    the otel-collector image needs no license.
  - **Central principal is supplied directly.** `deploy-satellite-infra-base.sh`
    now takes `LAKERUNNER_PRINCIPAL` (the central `ProcessRoleArn`, read once out
    of band) instead of mapping it from the `lakerunner-infra-base` stack, and no
    longer requires `INFRA_BASE_STACK`.
  - `deploy-satellite-services.sh` no longer requires `INFRA_BASE_STACK` (it only
    needed it for the license); it still pulls `RawBucketName` from the
    satellite's own paired `satellite-infra-base` in the same account.
  - Upgrade action: when redeploying a satellite, set `LAKERUNNER_PRINCIPAL` on
    the infra-base driver and drop `INFRA_BASE_STACK` from both satellite drivers.
    The collector's own task/exec roles are unchanged (always self-contained). No
    data-bearing resource is replaced.

## v0.0.119

- **Satellite self-telemetry traces now process (IAM widening).** The
  `cardinal-satellite-access` role gains `s3:PutObject` on the satellite raw
  bucket (Sid `RawBucketReadDelete` -> `RawBucketReadWriteDelete`) in
  `satellite-infra-base`. Previously satellite trace processing failed with
  `s3:PutObject AccessDenied` while logs and metrics succeeded — the lakerunner
  trace worklane writes cooked segments back to the raw bucket instead of
  following the cooked-bucket redirect that logs/metrics use. (#183)
  - Upgrade action: update the `satellite-infra-base` stack to apply the widened
    role. Only relevant if you run the satellite / self-telemetry path.
  - Caveat: until the lakerunner code splits read vs. write for the trace
    worklane, cooked trace parquet lands in the raw bucket (subject to its
    lifecycle). The grant is removable once that lands.

## v0.0.118

- **Internal cleanup, no template change.** Removed dead per-service
  `cpu`/`memory_mib`/`replicas` fields and a dead `monitoring.ingress` block from
  the merged control tier in `cardinal-defaults.yaml`. The generated
  `services-control` template is byte-identical to v0.0.117. No upgrade action.
  (#182)

## v0.0.117

- **Container image bump.** Default images updated: `lakerunner`
  v1.33.0 -> **v1.40.0**, `maestro` v1.46.4 -> **v1.50.0**. `otel` (v1.8.0) and
  `dex` (v0.1.0) unchanged. (#181)
  - The `lakerunner` image is shared by the service tasks and the DB migrator, so
    updating reruns the migrator (the `MigrationStack`) before the service-tier
    stacks update; the service tiers only deploy after migrations succeed, and a
    failed migration rolls the update back.
  - Upgrade action: none if you use the defaults. If you pin `LakerunnerImage` /
    `MaestroImage` via parameters, set them to the new versions explicitly.

## v0.0.116

- **Security groups no longer specify inline egress (SCP compatibility).** All
  security groups (application ALB and task SGs, RDS, satellite ALB/task, and the
  lrdev VPC-endpoint SG) drop their inline all-allow `SecurityGroupEgress` and
  keep AWS's auto-created default all-allow egress instead. Network behavior is
  identical. (#180)
  - Why it matters: with an inline egress rule, CloudFormation calls
    `ec2:RevokeSecurityGroupEgress` during SG creation to swap the default rule —
    even when the rule is byte-for-byte the default. Accounts whose SCP denies
    that revoke (e.g. Control Tower "deny VPC-destructive" guardrails) previously
    hit `CREATE_FAILED` on `infra-base`. This unblocks them.
  - Upgrade action: none for existing installs; relevant to new installs in
    SCP-restricted accounts.
- **New teardown tool (dev only).** `dev-scripts/sweep-stranded-resources.sh`
  deletes resources left in `DELETE_FAILED` / `DELETE_SKIPPED` after a failed
  stack delete, via a one-shot privileged Fargate task (requires a
  caller-supplied superadmin task role). Not published to customers. (#179)

## v0.0.115

- **S3 bucket Public Access Block is now opt-in (default off).** New parameter
  **`ConfigureBucketPublicAccessBlock`** (default `false`) on
  `lakerunner-infra-base` (cooked bucket) and `satellite-infra-base` (raw
  bucket). By default the `PublicAccessBlockConfiguration` property is omitted
  entirely; set the parameter to `true` to restore the explicit block. Driver
  passthrough: `CONFIGURE_BUCKET_PUBLIC_ACCESS_BLOCK`. (#178)
  - Why it matters: setting the block requires `s3:PutBucketPublicAccessBlock`,
    which some deployer roles lack — those deploys previously failed. Buckets stay
    non-public via AWS account/bucket default BPA; neither bucket carries any
    public policy or ACL.
  - Upgrade action: none required. If your org mandates an explicit per-bucket
    block and your deployer role holds the permission, set
    `ConfigureBucketPublicAccessBlock=true`.

## v0.0.114

- **Database engine reverted from Aurora back to a single RDS instance.**
  `cardinal-lakerunner-infra-rds` is once again an `AWS::RDS::DBInstance`
  (PostgreSQL, `db.r7g.large`, gp3, `DBAllocatedStorage` parameter), reverting
  the Aurora PostgreSQL cluster that shipped in v0.0.113. (#175)
  - **CRITICAL upgrade action — only if you deployed v0.0.113 (Aurora):**
    updating from v0.0.113 to v0.0.114 or later changes the database from an
    Aurora `DBCluster` to an RDS `DBInstance`. These are different resource types,
    so CloudFormation **removes the Aurora cluster and creates a new, empty RDS
    instance** — data does not migrate automatically. The Aurora cluster
    snapshots on removal per its deletion policy, but the new instance starts
    empty. Plan a data migration (snapshot/restore or dump/load) before updating.
  - Installs on v0.0.112 or earlier (already RDS) are unaffected — for them this
    is a no-op.
- **Deploy drivers accept license and cert material as direct strings (files now
  optional).** The chained per-stack drivers take secrets inline; the `_FILE`
  path variants remain as fallbacks (additive, non-breaking). (#177)
  - `infra-base`: `LICENSE_DATA` (the `z64:...` token as a string, primary) or
    `LICENSE_DATA_FILE` (path fallback) — one is required.
  - `services` (cert): `CERTIFICATE_BODY` / `CERTIFICATE_PRIVATE_KEY` /
    `CERTIFICATE_CHAIN` as PEM strings, with `CERTIFICATE_*_FILE` path fallbacks
    (the string wins when both are set). The create-only self-signed fallback is
    unchanged.
- **Script layout: `scripts/` is now customer-facing drivers only.** Lifecycle
  and dev tooling moved to `dev-scripts/` — including `cleanup-lakerunner.sh` and
  `teardown-lakerunner.sh` (the former `deploy-scripts/` was renamed to
  `dev-scripts/`). (#176)
  - Upgrade action: if you referenced `scripts/cleanup-lakerunner.sh` or
    `scripts/teardown-lakerunner.sh`, repoint to `dev-scripts/`.
