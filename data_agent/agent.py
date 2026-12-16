"""Evidence-grounded policy agent. Offline planner makes decisions from live tool results."""
from dataclasses import dataclass, asdict
from .tools import ToolSession

@dataclass
class Finding:
    claim: str
    evidence: list[str]

@dataclass
class Report:
    question: str
    provider: str
    status: str
    findings: list[Finding]
    next_steps: list[str]
    limitations: list[str]
    trace: list[dict]
    def as_dict(self):
        return asdict(self)
    def markdown(self):
        lines=["# Investigation",f"**Status:** {self.status} | **Provider:** {self.provider}",
               "", "## Findings"]
        for f in self.findings:
            lines.append("- "+f.claim+" "+ " ".join("["+e+"]" for e in f.evidence))
        lines+=["","## Recommended next steps (not executed)"]+["- "+s for s in self.next_steps]
        lines+=["","## Limitations"]+["- "+s for s in self.limitations]
        lines+=["","## Evidence register"]+[
          "- ["+e["id"]+"] "+e["tool"]+(" (rejected)" if "error" in e else "")
          for e in self.trace]
        return "\n".join(lines)

def investigate(question: str, session: ToolSession) -> Report:
    if not question.strip() or len(question)>2000:
        raise ValueError("Question must contain 1–2000 characters")
    findings=[]
    next_steps=[]
    limits=["Synthetic, point-in-time operational metadata; no event-level logs or live cloud access."]
    def call(name,**args):
        return session.call(name,args)
    def add(claim,*records):
        ids=[r["id"] for r in records if "data" in r]
        if ids:
            findings.append(Finding(claim,ids))
    def data(record, default=None):
        return record.get("data",default)
    def finish(status):
        return Report(question,"offline-policy",status,findings,next_steps,limits,session.trace)
    q=question.lower()
    catalog=call("list_pipelines")
    known=[p["name"] for p in data(catalog,[])]
    candidates=[p for p in known if p in q or p.replace("_"," ") in q]
    if not candidates:
        if any(k in q for k in ("failed","blocked","incident","overview","health","status")):
            runs=call("query_sql",sql="SELECT pipeline,status,error_code FROM runs WHERE scheduled_at=(SELECT max(scheduled_at) FROM runs) ORDER BY pipeline")
            rows=data(runs,[])
            for r in rows:
                add(f"{r['pipeline']}: {r['status']} ({r['error_code'] or 'no error code'}).",runs)
            next_steps.append("Choose a named pipeline for root-cause investigation.")
            return finish("overview" if rows else "insufficient_evidence")
        add("Available pipelines: "+", ".join(known)+".",catalog)
        limits.append("No known pipeline was named; offline mode does not generate arbitrary SQL from prose.")
        next_steps.append("Specify an exact pipeline name or use the optional LLM provider.")
        return finish("insufficient_evidence")
    if len(candidates)>1:
        add("Multiple pipelines requested: "+", ".join(candidates)+".",catalog)
        next_steps.append("Investigate one pipeline at a time or use the LLM provider.")
        return finish("insufficient_evidence")
    target=candidates[0]
    run=call("inspect_run",pipeline=target)
    records=data(run,[])
    if not records:
        limits.append("No matching run was available.")
        return finish("insufficient_evidence")
    latest=records[0]
    add(f"{target} latest run {latest['run_id']} is {latest['status']} ({latest['error_code'] or 'no error code'}).",run)
    if len(records)>1:
        add(f"Previous run was {records[1]['status']}.",run)
    lineage=call("trace_lineage",pipeline=target)
    graph=data(lineage,{})
    downstream=[n["pipeline"] for n in graph.get("downstream",[])]
    if downstream:
        add("Potential downstream impact (lineage reachability, not proof of failure): "+", ".join(downstream)+".",lineage)
    if "lineage" in q or "downstream" in q or "impact" in q:
        upstream=[n["pipeline"] for n in graph.get("upstream",[])]
        if upstream:
            add("Upstream dependencies: "+", ".join(upstream)+".",lineage)
    diagnosis=False
    terms=[]
    if latest["status"]=="BLOCKED":
        for item in graph.get("upstream",[])[:4]:
            upstream=call("inspect_run",pipeline=item["pipeline"])
            ur=data(upstream,[])
            if ur and ur[0]["status"] in ("FAILED","BLOCKED"):
                add(f"Upstream {item['pipeline']} is {ur[0]['status']} ({ur[0]['error_code']}); this is a plausible blocking dependency.",lineage,upstream)
                if ur[0]["error_code"]=="MISSING_FILE":
                    manifest=call("check_delivery",pipeline=item["pipeline"])
                    deliver=data(manifest,[])
                    if deliver and deliver[0]["received_files"]<deliver[0]["expected_files"]:
                        d=deliver[0]
                        add(f"Upstream manifest received {d['received_files']} of {d['expected_files']} expected files; missing delivery is a supported candidate cause.",upstream,manifest)
                        diagnosis=True
                        terms.append("missing upstream delivery")
                next_steps.append("Coordinate recovery with the owner of "+item["pipeline"]+" before replaying dependent partitions.")
        terms.append("blocked dependency")
    delivery=call("check_delivery",pipeline=target)
    ds=data(delivery,[])
    if ds and ds[0]["received_files"]<ds[0]["expected_files"]:
        d=ds[0]
        add(f"Manifest received {d['received_files']} of {d['expected_files']} files and {d['received_rows']} of {d['expected_rows']} expected rows.",delivery)
        diagnosis=True
        terms.append("missing delivery")
    quality=call("check_quality",pipeline=target)
    qs=data(quality,[])
    if qs:
        p=qs[0]
        tests=[
            (p["duplicate_keys"]>p["max_duplicate_keys"],f"Duplicate keys: {p['duplicate_keys']} vs limit {p['max_duplicate_keys']}.","duplicate keys retry"),
            (p["null_keys"]>p["max_null_keys"],f"Null keys: {p['null_keys']} vs limit {p['max_null_keys']}.","contract null"),
            (p["rejected_rows"]>p["max_rejected_rows"],f"Rejected records: {p['rejected_rows']} vs limit {p['max_rejected_rows']}.","schema drift rejected"),
            (p["freshness_minutes"]>p["max_freshness_minutes"],f"Freshness breach: {p['freshness_minutes']} minutes vs SLA {p['max_freshness_minutes']} minutes.","freshness stale watermark"),
            (abs(p["source_rows"]-p["target_rows"])>p["row_tolerance"],f"Row count variance: source {p['source_rows']}, target {p['target_rows']}.","reconciliation mismatch"),
            (abs(p["source_cents"]-p["target_cents"])>p["cents_tolerance"],f"Control total variance: target minus source = {p['target_cents']-p['source_cents']:,} cents.","reconciliation mismatch amounts cents"),
        ]
        for failed,claim,term in tests:
            if failed:
                add(claim,quality)
                diagnosis=True
                terms.append(term)
        if not any(t[0] for t in tests):
            add("All available quality checks are within contract thresholds.",quality)
    if latest["error_code"]=="SCHEMA_DRIFT":
        limits.append("Run error code indicates schema drift; column-level schema differences were not supplied.")
        terms.append("schema drift")
    elif latest["error_code"]=="DUPLICATES":
        limits.append("Duplicate keys are observed; the exact retry or merge mechanism is not yet established.")
    if terms:
        rb=call("search_runbooks",terms=" ".join(terms))
        for row in data(rb,[]):
            add(f"Runbook {row['id']} suggests: {row['body']}",rb)
    if diagnosis or latest["status"]!="SUCCESS":
        next_steps.append("Validate the candidate cause in source logs, coordinate with owners, and rerun the affected partition using approved procedures.")
        return finish("incident" if diagnosis else "needs_investigation")
    if not qs or not ds:
        limits.append("Quality or delivery evidence was incomplete.")
        return finish("insufficient_evidence")
    add("No incident was detected in the inspected run, delivery and contract checks.",run,delivery,quality)
    next_steps.append("Continue monitoring; this does not guarantee future reliability.")
    return finish("healthy")
