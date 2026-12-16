"""Typed tool registry. Every successful or rejected invocation is audited."""
from dataclasses import dataclass, field
from typing import Any
import json
import re
from .warehouse import Warehouse, QueryRejected, ALLOWED

SCHEMAS = {
    "list_pipelines": ("List available pipelines and owners", {}),
    "inspect_run": ("Inspect latest and prior run for a pipeline", {"pipeline":"string"}),
    "trace_lineage": ("Traverse dependencies upstream and downstream", {"pipeline":"string"}),
    "check_delivery": ("Compare batch manifest expectations and receipts", {"pipeline":"string"}),
    "check_quality": ("Compare latest batch quality and contract thresholds", {"pipeline":"string"}),
    "search_runbooks": ("Retrieve relevant operational guidance, not evidence of a cause", {"terms":"string"}),
    "query_sql": ("Execute bounded read-only SQL on operational metadata", {"sql":"string"}),
    "get_catalog": ("Discover warehouse tables and dataset grain", {}),
}
SQL_TABLES = {
 "pipelines":"name, owner, sla_minutes",
 "dependencies":"upstream, downstream",
 "runs":"run_id, pipeline, scheduled_at, finished_at, status, error_code, rows_loaded",
 "deliveries":"pipeline, batch_date, expected_files, received_files, expected_rows, received_rows",
 "profiles":"pipeline, batch_date, source_rows, target_rows, duplicate_keys, null_keys, rejected_rows, freshness_minutes, source_cents, target_cents",
 "contracts":"pipeline, max_freshness_minutes, max_duplicate_keys, max_null_keys, max_rejected_rows, row_tolerance, cents_tolerance",
 "catalog":"pipeline, dataset, grain, description",
}

def function_definitions():
    return [{"type":"function","name":name,"description":desc,"strict":True,
             "parameters":{"type":"object","properties":{k:{"type":v} for k,v in args.items()},
                           "required":list(args),"additionalProperties":False}}
            for name,(desc,args) in SCHEMAS.items()]

@dataclass
class ToolSession:
    warehouse: Warehouse
    max_calls: int = 12
    trace: list[dict] = field(default_factory=list)

    def call(self, name: str, args: dict) -> dict:
        if len(self.trace) >= self.max_calls:
            return {"error":"Tool budget exhausted"}
        record: dict[str, Any] = {"id":f"E{len(self.trace)+1}","tool":name}
        try:
            if name not in SCHEMAS or not isinstance(args,dict):
                raise ValueError("Unknown tool or invalid arguments")
            expected = SCHEMAS[name][1]
            if set(args) != set(expected) or any(not isinstance(v,str) for v in args.values()):
                raise ValueError("Argument schema mismatch")
            if any(len(v)>8000 for v in args.values()):
                raise ValueError("Argument too long")
            if "pipeline" in args and not re.fullmatch(r"[a-z][a-z0-9_]{0,63}",args["pipeline"]):
                raise ValueError("Invalid pipeline identifier")
            record["arguments"] = args
            result = getattr(self, "_"+name)(**args)
            if len(json.dumps(result))>24000:
                raise ValueError("Result exceeded payload budget")
            record["data"] = result
        except (ValueError, QueryRejected) as exc:
            record["error"] = str(exc)
        self.trace.append(record)
        return record

    def _list_pipelines(self):
        return self.warehouse.query("SELECT * FROM pipelines ORDER BY name")

    def _inspect_run(self,pipeline):
        return self.warehouse.query("SELECT * FROM runs WHERE pipeline=? ORDER BY scheduled_at DESC LIMIT 2",(pipeline,))

    def _check_delivery(self,pipeline):
        return self.warehouse.query("SELECT * FROM deliveries WHERE pipeline=? ORDER BY batch_date DESC LIMIT 1",(pipeline,))

    def _check_quality(self,pipeline):
        return self.warehouse.query("""SELECT p.*, c.max_freshness_minutes,c.max_duplicate_keys,
          c.max_null_keys,c.max_rejected_rows,c.row_tolerance,c.cents_tolerance
          FROM profiles p JOIN contracts c ON p.pipeline=c.pipeline
          WHERE p.pipeline=? ORDER BY batch_date DESC LIMIT 1""",(pipeline,))

    def _trace_lineage(self,pipeline):
        edges = self.warehouse.query("SELECT upstream,downstream FROM dependencies")
        def walk(start,first,second):
            seen={start}
            frontier=[start]
            result=[]
            while frontier:
                node=frontier.pop(0)
                for edge in edges:
                    if edge[first]==node and edge[second] not in seen:
                        target=edge[second]
                        seen.add(target)
                        frontier.append(target)
                        result.append({"pipeline":target,"via":node})
            return result
        return {"upstream":walk(pipeline,"downstream","upstream"),"downstream":walk(pipeline,"upstream","downstream")}

    def _search_runbooks(self,terms):
        return self.warehouse.retrieve(terms)

    def _query_sql(self,sql):
        return self.warehouse.query(sql)

    def _get_catalog(self):
        return {"tables":SQL_TABLES,"datasets":self.warehouse.query("SELECT * FROM catalog ORDER BY pipeline")}
