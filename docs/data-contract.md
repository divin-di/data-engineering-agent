# Data contract and sample metadata

All metadata is synthetic. No individual-level customer, account, payment card, medical, or transaction records are stored.

| Table | Grain | Key fields |
|---|---|---|
| pipelines | One registered pipeline | name, owner, SLA minutes |
| dependencies | Directed dependency edge | upstream, downstream |
| runs | One scheduled pipeline run | run_id, pipeline, scheduled_at, status, error_code, rows_loaded |
| deliveries | One pipeline and batch date | expected/received files and rows |
| profiles | One pipeline and batch date | source/target counts, duplicate/null/rejected rows, freshness_minutes, source/target cents |
| contracts | One pipeline | allowed freshness, duplicates, nulls, rejects, row and cents variance |
| catalog | One dataset | dataset name, grain, description |
| runbooks | One curated runbook | id, topic, body; FTS index separate from SQL allowlist |

Fixture size: 9 pipeline nodes, 8 directed edges, 18 runs, 18 profiles, 18 delivery records, 9 contracts and 6 runbooks. The prior batch is intentionally healthy. Run status values: SUCCESS, FAILED, BLOCKED. A SUCCESS status does not guarantee freshness, which is checked independently.

Amounts are integer cents; count and currency thresholds compare absolute variances. Freshness is a stored, synthetic age in minutes, not the elapsed age relative to today's wall clock. The demo takes the latest observation for each pipeline in a fixed snapshot; production needs explicit batch alignment and late-arriving-data rules.

Runbook text offers actions to an operator. It never proves the cause of an incident.
