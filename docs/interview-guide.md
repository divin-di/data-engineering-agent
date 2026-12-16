# Interview walkthrough

**Problem:** Data engineers spend time correlating orchestration state, data freshness, lineage and control totals across systems. This project unifies those checks behind a controlled agent interface.

**Demo:** Run the blocked card_curate question. Show the upstream failure, missing-file manifest, downstream risk, and the runbook. Open the JSON evidence register. Then demonstrate that even a successful merchant_dim job breaches freshness, and that a destructive SQL statement is rejected.

**Explain the architecture:** separate the planner from the execution boundary. The same tools and evidence contract serve a deterministic baseline and a model-directed function-call loop. Retrieval provides relevant runbook guidance without treating it as incident telemetry.

**Explain tradeoffs:** an LLM can answer broader questions but has nondeterministic reasoning and cost. A policy baseline gives reproducible scenarios. SQLite reduces setup while preserving security design principles; a production Snowflake adapter needs independently enforced role/warehouse controls.

**Discuss limits honestly:** the included evaluation is synthetic, and the model loop was tested with mocked responses rather than a paid API. Report citations are checked for existence, not semantic correctness. Batch alignment, role-based access, persistent audit logs and operational remediation need further integration.

**Resume bullet (portfolio project):** Developed an evidence-grounded DataOps agent that investigates pipeline failures, traces dependencies, validates data-quality contracts and reconciles finance control totals using Python, SQLite, tool calling and BM25 retrieval; implemented guarded SQL execution and passed 18 deterministic incident/security evaluation scenarios.
