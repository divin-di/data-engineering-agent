# System design: incident investigation

## Business scenario

A fictional payments platform produces card transaction, settlement, risk and finance datasets. A late vendor file can block a curated dataset, which in turn delays downstream risk features and financial reporting. Analysts need timely information without an AI tool having permission to change payment records.

## Control loop

1. Accept the question and instantiate an isolated investigation session with a call budget.
2. The planner requests typed, parameterized operational tools. The offline planner inspects observations and chooses next checks; the optional LLM planner selects tools through Responses function calling.
3. The registry validates names, exact argument schemas and size limits, then returns immutable-in-context evidence identifiers.
4. A read-only metadata connection executes only allowlisted SQL or fixed internal queries. The retrieval path searches a curated runbook index.
5. The planner assembles findings, evidence IDs and proposed remediation. LLM reports with invented/rejected evidence IDs are rejected.
6. Return the report and tool-call audit trace. No remediation is performed automatically.

## Lineage example

```mermaid
flowchart TD
    CI["card_ingest — FAILED"] --> CC["card_curate — BLOCKED"]
    CC --> RF["risk_features — BLOCKED"]
    CD["customer_dim — FAILED"] --> RF
    CC --> SR["settlement_reconcile — FAILED"]
    SI["settlement_ingest — SUCCESS"] --> SR
    SR --> FD["finance_daily — BLOCKED"]
    MD["merchant_dim — SUCCESS / stale"] --> FD
    FD --> AE["audit_export — FAILED"]
```

Graph reachability is not a causal claim. Multiple pipelines can have independent failures within the same observation snapshot.

## Production extension (design only)

| Layer | Candidate implementation | Work still needed |
|---|---|---|
| Telemetry ingestion | EventBridge + Lambda or Glue into S3, Airflow/dbt artifacts | Contracts, deduplication, late arrivals and incremental replay |
| Metadata warehouse | Snowflake operational schemas | Read-only dedicated role and policy-enforced secure views |
| Metadata sources | Airflow run/task metadata, dbt manifest/run_results, Glue jobs | Normalize run IDs, dependency edges and batch identity |
| Retrieval | Approved runbooks indexed by team, access level and revision | Identity-aware retrieval, document lifecycle, source timestamps |
| Agent service | Containerized API behind SSO | Tenant scope, rate limits, secrets manager, model cost caps, redaction |
| Evaluation | Timestamped incident replay and reviewer labels | Grounding checks, adversarial examples, latency and accuracy SLOs |
| Remediation | Separate workflow requiring explicit operator approval | Idempotency key, partition scope, change ticket and audit log |

Use batch identifiers and as-of timestamps rather than a global latest snapshot in a live system. Model requests, tool calls and policy outcomes should carry correlation IDs and be exported to a secure, access-controlled audit destination. The local reference keeps its trace in memory and provides export; it does not include persistent audit storage or live orchestrator integration.
