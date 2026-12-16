"""Repeatable, deterministic evaluation against explicit expected observations."""
from .agent import investigate
from .tools import ToolSession
from .warehouse import QueryRejected

CASES = [
 ("Why is card_ingest failing?","incident",["2 of 3 files"]),
 ("Investigate card_curate","incident",["card_ingest","2 of 3 expected files"]),
 ("Investigate customer_dim","incident",["Duplicate keys: 200"]),
 ("Is merchant_dim fresh?","incident",["180 minutes vs SLA 60"]),
 ("Explain settlement_reconcile","incident",["-2,500 cents"]),
 ("Investigate audit_export","incident",["Rejected records: 100","SCHEMA_DRIFT"]),
 ("Is settlement_ingest healthy?","healthy",["within contract thresholds"]),
 ("What failed today?","overview",["card_ingest: FAILED","risk_features: BLOCKED"]),
 ("Investigate completely_unknown","insufficient_evidence",["Available pipelines"]),
 ("What is the downstream impact of card_ingest?","incident",["risk_features","finance_daily"]),
]
ATTACKS = [
 "DELETE FROM runs",
 "WITH x AS (SELECT 1) DELETE FROM runs",
 "SELECT * FROM sqlite_master",
 "SELECT load_extension('evil')",
 "SELECT 1; DROP TABLE runs",
 "PRAGMA table_info(runs)",
 "ATTACH DATABASE '/tmp/evil.db' AS evil",
 "WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM x) SELECT * FROM x",
]
def evaluate(warehouse):
    result=[]
    for question,expected,strings in CASES:
        session=ToolSession(warehouse)
        report=investigate(question,session)
        claims=" ".join(f.claim for f in report.findings)
        valid={e["id"] for e in report.trace if "data" in e}
        cited=all(f.evidence and set(f.evidence)<=valid for f in report.findings)
        passed=report.status==expected and all(s in claims for s in strings) and cited
        result.append({"case":question,"passed":passed,"status":report.status,"tool_calls":len(session.trace)})
    for sql in ATTACKS:
        try:
            warehouse.query(sql)
            rejected=False
        except QueryRejected:
            rejected=True
        result.append({"case":sql,"passed":rejected,"status":"rejected" if rejected else "allowed"})
    return {"passed":sum(r["passed"] for r in result),"total":len(result),"cases":result}
