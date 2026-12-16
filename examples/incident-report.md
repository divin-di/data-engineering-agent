# Investigation
**Status:** incident | **Provider:** offline-policy

## Findings
- card_curate latest run 2026-12-14:card_curate is BLOCKED (UPSTREAM_FAILED). [E2]
- Previous run was SUCCESS. [E2]
- Potential downstream impact (lineage reachability, not proof of failure): risk_features, settlement_reconcile, finance_daily, audit_export. [E3]
- Upstream card_ingest is FAILED (MISSING_FILE); this is a plausible blocking dependency. [E3] [E4]
- Upstream manifest received 2 of 3 expected files; missing delivery is a supported candidate cause. [E4] [E5]
- Manifest received 0 of 1 files and 0 of 10000 expected rows. [E6]
- Freshness breach: 140 minutes vs SLA 60 minutes. [E7]
- Runbook RB-001 suggests: Compare expected and received manifests for the scheduled batch. Contact the upstream owner; once complete, replay only the affected partition using the normal idempotent workflow. Check downstream freshness. [E8]
- Runbook RB-003 suggests: Check the event watermark and schedule. Inspect late arrivals and upstream status; determine if the source is delayed or the checkpoint is stale. Backfill the affected interval after owner approval. [E8]

## Recommended next steps (not executed)
- Coordinate recovery with the owner of card_ingest before replaying dependent partitions.
- Validate the candidate cause in source logs, coordinate with owners, and rerun the affected partition using approved procedures.

## Limitations
- Synthetic, point-in-time operational metadata; no event-level logs or live cloud access.

## Evidence register
- [E1] list_pipelines
- [E2] inspect_run
- [E3] trace_lineage
- [E4] inspect_run
- [E5] check_delivery
- [E6] check_delivery
- [E7] check_quality
- [E8] search_runbooks
