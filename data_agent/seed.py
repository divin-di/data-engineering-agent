"""Deterministic, synthetic warehouse metadata. No customer data or credentials."""
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE pipelines (name TEXT PRIMARY KEY, owner TEXT NOT NULL, sla_minutes INTEGER);
CREATE TABLE dependencies (upstream TEXT, downstream TEXT, PRIMARY KEY(upstream,downstream));
CREATE TABLE runs (run_id TEXT PRIMARY KEY, pipeline TEXT, scheduled_at TEXT, finished_at TEXT,
 status TEXT, error_code TEXT, rows_loaded INTEGER);
CREATE TABLE deliveries (pipeline TEXT, batch_date TEXT, expected_files INTEGER, received_files INTEGER,
 expected_rows INTEGER, received_rows INTEGER, PRIMARY KEY(pipeline,batch_date));
CREATE TABLE profiles (pipeline TEXT, batch_date TEXT, source_rows INTEGER, target_rows INTEGER,
 duplicate_keys INTEGER, null_keys INTEGER, rejected_rows INTEGER, freshness_minutes INTEGER,
 source_cents INTEGER, target_cents INTEGER, PRIMARY KEY(pipeline,batch_date));
CREATE TABLE contracts (pipeline TEXT PRIMARY KEY, max_freshness_minutes INTEGER,
 max_duplicate_keys INTEGER, max_null_keys INTEGER, max_rejected_rows INTEGER,
 row_tolerance INTEGER, cents_tolerance INTEGER);
CREATE TABLE catalog (pipeline TEXT PRIMARY KEY, dataset TEXT, grain TEXT, description TEXT);
CREATE TABLE runbooks (id TEXT PRIMARY KEY, topic TEXT, body TEXT);
CREATE VIRTUAL TABLE runbook_search USING fts5(id UNINDEXED, topic, body);
"""
NODES = [
 ("card_ingest", "payments-platform", 30), ("card_curate", "warehouse", 60),
 ("settlement_ingest", "payments-platform", 30), ("settlement_reconcile", "finance-data", 90),
 ("risk_features", "risk-data", 60), ("finance_daily", "finance-data", 120),
 ("customer_dim", "warehouse", 60), ("merchant_dim", "warehouse", 60),
 ("audit_export", "governance", 120),
]
EDGES = [
 ("card_ingest","card_curate"), ("card_curate","risk_features"),
 ("card_curate","settlement_reconcile"), ("settlement_ingest","settlement_reconcile"),
 ("settlement_reconcile","finance_daily"), ("customer_dim","risk_features"),
 ("merchant_dim","finance_daily"), ("finance_daily","audit_export"),
]
RUNBOOKS = [
 ("RB-001","missing upstream delivery blocked dependency files",
  "Compare expected and received manifests for the scheduled batch. Contact the upstream owner; once complete, replay only the affected partition using the normal idempotent workflow. Check downstream freshness."),
 ("RB-002","duplicate keys retry idempotency uniqueness",
  "Compare source and target counts and unique keys. Review retry and merge logs to distinguish source duplication from target replay. Quarantine duplicate keys and validate the corrected partition before publishing."),
 ("RB-003","freshness stale watermark late data",
  "Check the event watermark and schedule. Inspect late arrivals and upstream status; determine if the source is delayed or the checkpoint is stale. Backfill the affected interval after owner approval."),
 ("RB-004","reconciliation mismatch amounts cents control totals",
  "Reconcile source and target integer-cent control totals at batch grain. Inspect rejects and settlement adjustments. Do not publish finance aggregates until variance is resolved."),
 ("RB-005","schema drift rejected records contract",
  "Compare the incoming schema with the registered contract. Preserve rejects in quarantine. Review the schema change with the producer and rerun validation before replaying the batch."),
 ("RB-006","healthy success normal status",
  "Confirm run status, quality thresholds, and expected arrivals. Record observed healthy signals; a single snapshot does not guarantee future reliability."),
]
DAY = "2026-12-14"

def create_database(path: str | Path) -> Path:
    """Create a fresh demo database, refusing to overwrite existing data."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation; no accidental overwrite, including symlinks.
    with path.open("xb"):
        pass
    db = sqlite3.connect(path)
    try:
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO pipelines VALUES (?,?,?)", NODES)
        db.executemany("INSERT INTO dependencies VALUES (?,?)", EDGES)
        db.executemany("INSERT INTO runbooks VALUES (?,?,?)", RUNBOOKS)
        db.executemany("INSERT INTO runbook_search VALUES (?,?,?)", RUNBOOKS)
        for name, _, sla in NODES:
            db.execute("INSERT INTO contracts VALUES (?,?,?,?,?,?,?)", (name,sla,0,0,0,0,0))
            db.execute("INSERT INTO catalog VALUES (?,?,?,?)", (name,"analytics."+name,"daily batch","Synthetic operational telemetry; no individual records"))
        # Current incident snapshot: each cause is independently observable.
        current = {
            "card_ingest": ("FAILED","MISSING_FILE",0,3,2,10000,6000,0,0,0,0,0,0),
            "card_curate": ("BLOCKED","UPSTREAM_FAILED",0,1,0,10000,0,0,0,0,140,0,0),
            "settlement_ingest": ("SUCCESS","",8000,1,1,8000,8000,0,0,0,10,80000000,80000000),
            "settlement_reconcile": ("FAILED","CONTROL_TOTAL",8000,1,1,8000,8000,0,0,0,20,80000000,79997500),
            "risk_features": ("BLOCKED","UPSTREAM_FAILED",0,1,0,10000,0,0,0,0,140,0,0),
            "finance_daily": ("BLOCKED","UPSTREAM_FAILED",0,1,0,8000,0,0,0,0,160,0,0),
            "customer_dim": ("FAILED","DUPLICATES",10200,1,1,10000,10000,200,0,0,15,0,0),
            "merchant_dim": ("SUCCESS","",5000,1,1,5000,5000,0,0,0,180,0,0),
            "audit_export": ("FAILED","SCHEMA_DRIFT",4900,1,1,5000,5000,0,0,100,25,0,0),
        }
        for day in ("2026-12-13", DAY):
            for name, _, _ in NODES:
                item = current[name] if day == DAY else ("SUCCESS","",5000,1,1,5000,5000,0,0,0,10,0,0)
                status,err,rows,ef,rf,er,rr,dup,null,reject,fresh,src,tgt = item
                db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?)",
                           (day+":"+name,name,day+"T08:00:00Z",None if status=="BLOCKED" else day+"T08:15:00Z",status,err,rows))
                db.execute("INSERT INTO deliveries VALUES (?,?,?,?,?,?)",(name,day,ef,rf,er,rr))
                db.execute("INSERT INTO profiles VALUES (?,?,?,?,?,?,?,?,?,?)",
                           (name,day,rr,rows,dup,null,reject,fresh,src,tgt))
        db.commit()
    except Exception:
        db.close()
        path.unlink()
        raise
    finally:
        db.close()
    return path
