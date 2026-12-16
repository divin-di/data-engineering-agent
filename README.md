# Data Engineering Agent | DataOps incident intelligence

[![Test and evaluate](https://github.com/divin-di/data-engineering-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/divin-di/data-engineering-agent/actions/workflows/ci.yml)

An evidence-grounded, tool-using AI data agent for investigating a simulated financial-services data platform. Designed around a real DataOps workflow: an on-call engineer needs to understand *what broke, why it might have broken, which data products are affected, and what to do next* without granting an agent write access.

**Runs locally without API keys.** The default deterministic planner is a reproducible baseline, not an LLM. An optional OpenAI Responses API planner uses real model-directed tool calls. The optional Streamlit console exposes the investigation and its evidence register.

## Architecture

```mermaid
flowchart LR
    Q["Engineer: natural-language question"] --> UI["CLI / Streamlit"]
    UI --> P{"Planner"}
    P --> O["Offline policy"]
    P --> L["OpenAI Responses API"]
    O --> T["Validated tool registry"]
    L --> T
    T --> W["Read-only SQL gateway"]
    T --> R["BM25 runbook retrieval"]
    W --> DB[("Synthetic metadata warehouse")]
    R --> DB
    T --> E["Evidence IDs + audit trace"]
    E --> P
    P --> A["Cited incident report"]
```

| Capability | Implementation |
|---|---|
| Pipeline incident triage | Compare current and prior runs, failure codes and manifests |
| Data quality | Contract-based uniqueness, completeness, freshness, counts and integer-cent reconciliation |
| Data lineage | Cycle-safe graph traversal; separate observed failure from potential downstream exposure |
| Retrieval-augmented generation | FTS5 / BM25 ranked runbooks, grounded tool responses for model mode |
| Text-to-SQL | Model can generate SELECTs against explicitly allowlisted metadata tables |
| Operational safety | Read-only URI, SQLite authorizer, query/row/step/time limits, strict tool schemas and call budget |
| Observability | Evidence IDs, tool arguments, results, rejected operations, JSON export |
| Testing | Unit tests, incident evaluation, SQL attack cases, mocked model tool loop, CI matrix |

## Quickstart

Requirements: Python 3.11+ with SQLite FTS5. No warehouse, cloud account, or model API charges for default mode.

```bash
git clone https://github.com/divin-di/data-engineering-agent.git
cd data-engineering-agent
python -m data_agent.cli init
python -m data_agent.cli ask "Why is card_curate blocked?"
python -m data_agent.cli ask "Explain settlement_reconcile" --json
python -m data_agent.cli eval
python -m unittest discover -s tests -v
```

The initializer refuses to overwrite a database. To run a separate demo, pass
`--db /tmp/another-telemetry.db` before the subcommand.

### Optional investigation console

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[ui]'
streamlit run app.py
```

Select a scenario, inspect evidence, and export the full report. Streamlit runs locally.

### Optional LLM tool-calling mode

```bash
pip install -e '.[llm]'
# Set OPENAI_API_KEY securely in your shell/environment.
# Set OPENAI_MODEL to a Responses-compatible model available to your account.
python -m data_agent.cli ask "Which pipelines failed and what do their manifests show?" --provider openai --json
```

For the console use `pip install -e '.[ui,llm]'` and select the OpenAI planner. API requests may incur charges and send the question plus retrieved synthetic telemetry to the provider. No credentials or customer records are included in this repository. The API client follows the [Responses function-calling guide](https://developers.openai.com/api/docs/guides/function-calling). Live provider calls require user-supplied configuration; the local tests mock the model interface.

## Incident portfolio

| Scenario | Question | Observed signal |
|---|---|---|
| Incomplete source delivery | Why did card_ingest fail? | 2 of 3 expected files |
| Cascading dependency | Why is card_curate blocked? | Failed card_ingest and missing delivery |
| Duplicate-key breach | Investigate customer_dim | 200 duplicate keys, limit 0 |
| Stale data | Is merchant_dim fresh? | 180 minutes vs 60-minute SLA |
| Finance reconciliation | Explain settlement_reconcile | -2,500 cents variance |
| Contract failure | Investigate audit_export | 100 rejected records; schema drift error |
| Healthy control | Is settlement_ingest healthy? | All checked thresholds pass |
| Unknown pipeline | Investigate completely_unknown | Insufficient evidence, no fabricated diagnosis |

These are deterministic fictional incidents on 2026-12-14 with an earlier baseline snapshot. The agent never executes reruns, backfills, emails or database mutations. See [sample report](examples/incident-report.md), [evaluation results](examples/evaluation.json), and [full evidence JSON](examples/incident-report.json).

## Results and quality gates

Local execution: **15 tests passed; 18/18 evaluation cases passed** (10 incident/metadata questions and 8 SQL denial cases). These numbers describe the included synthetic fixture and offline policy—not production accuracy or live model performance. Test the project on your own environment using the commands above.

## Repository layout

```text
data_agent/
  seed.py        synthetic warehouse, incidents and runbooks
  warehouse.py   read-only SQL authorization and FTS retrieval
  tools.py       schemas, execution, lineage traversal and evidence
  agent.py       deterministic observation-driven baseline
  llm.py         bounded Responses API function-call loop
  cli.py         commands and JSON/Markdown reports
  evaluate.py    reproducible evaluation suite
app.py           optional Streamlit investigation console
tests/           unit and mocked-model integration tests
docs/            architecture, contracts, threat model, extension roadmap
examples/        actual generated report and evaluation artifacts
.github/workflows/ci.yml
```

## Design decisions

- SQLite and deterministic data keep the demo inexpensive and reproducible before any cloud integration. A Snowflake/AWS deployment would require adapting the SQL policy to a restricted warehouse role, normalizing actual orchestration and dbt telemetry, and validating credentials, cost and data access.
- Runbooks are retrieval sources, not observed facts. The report separates candidate causes, downstream risks, and suggested operator actions.
- The LLM cannot access shell, HTTP, credential stores, arbitrary databases or write tools. Evidence IDs are validated structurally; semantic correctness of model claims still needs human review.
- This is a portfolio reference implementation, not a deployed production or compliance-certified financial system.

Read [architecture and production migration](docs/architecture.md), [data contract](docs/data-contract.md), [security and evaluation](docs/security.md), and [interview guide](docs/interview-guide.md).
