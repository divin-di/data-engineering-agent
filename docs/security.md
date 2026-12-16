# Threat model and evaluation

## Security boundaries

| Threat | Control in demo | Remaining risk |
|---|---|---|
| Model generates DELETE/INSERT/DDL | Read-only connection, query-only flag, SQL authorizer and single-statement execution | Validate equivalent controls for a different warehouse |
| Schema or secret discovery | Metadata-table allowlist, restricted functions, no shell/network tools | Use column/row-level policies for real metadata |
| SQL resource exhaustion | Statement length, row cap, VM-step and wall-clock query limits, call budget | Add process isolation and external spending/time quotas |
| Malformed or hallucinated tool calls | Exact typed argument schema, registry allowlist, bounded results | Evaluate prompt-injection attacks with real models |
| Instructions embedded in retrieved documents | Instructions treat results as data; tools cannot write | LLM may still make an incorrect claim or disclose approved metadata |
| Hallucinated evidence | Check reported citations against successful tool results | Citation existence is not semantic support |
| Unbounded model loop | Round/call/deadline limits; incomplete responses fail closed | Add service request throttling, provider budget and retries |
| Accidental remediation | No write, rerun, notification or shell tool | Separate approved remediation service if needed |

No security guarantees are made for a malicious database file or compromised Python process. Use only the demo database you generate yourself. Model API keys are supplied through the environment; never commit them. Provider requests may contain questions and retrieved metadata. An API key is not required for the offline planner.

## Evaluation methodology

Ten questions define expected statuses and key phrases. All evidence references must point to successful calls. Eight SQL denial cases cover DML, CTE writes, schema access, extension loading, multi-statement input, PRAGMA, ATTACH, and recursion. Additional tests check no-overwrite creation, parameterization, query resource limits, lexical retrieval, tool schemas, model replay, fabricated citations and rejection of unauthorized SQL. Fixture bytes are compared before and after evaluation. Model integration tests use fake responses; no live model performance is claimed.

Metrics are regression checks on known scenarios. To extend, label a held-out incident set, measure correct classification, evidence entailment, failure abstention, false positives and tool-call cost, then replay incidents when changing prompts or tool definitions.
