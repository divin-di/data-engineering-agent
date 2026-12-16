import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from data_agent.agent import investigate
from data_agent.evaluate import evaluate
from data_agent.llm import investigate_llm
from data_agent.seed import create_database
from data_agent.tools import ToolSession, function_definitions
from data_agent.warehouse import Warehouse, QueryRejected

class AgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=create_database(Path(self.tmp.name)/"telemetry.db")
        self.w=Warehouse(self.path)
    def test_evaluation(self):
        result=evaluate(self.w)
        self.assertEqual(result["passed"],result["total"],result)
    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            create_database(self.path)
    def test_sql_aggregate(self):
        rows=self.w.query("SELECT status,count(*) AS n FROM runs GROUP BY status")
        self.assertEqual(sum(r["n"] for r in rows),18)
    def test_bound_parameters(self):
        self.assertEqual(self.w.query("SELECT * FROM runs WHERE pipeline=?",("x' OR 1=1 --",)),[])
    def test_query_budget(self):
        with self.assertRaises(QueryRejected):
            self.w.query("SELECT * FROM runs",limit=1)
        with self.assertRaises(QueryRejected):
            self.w.query("SELECT count(*) FROM runs a,runs b,runs c,runs d,runs e")
    def test_ft_search(self):
        rows=self.w.retrieve("control totals")
        self.assertIn("RB-004",[r["id"] for r in rows])
        self.assertEqual(self.w.retrieve("\" OR * ) --"),self.w.retrieve("OR"))
    def test_tool_validation(self):
        s=ToolSession(self.w,max_calls=2)
        self.assertIn("error",s.call("shell",{"cmd":"rm"}))
        self.assertIn("error",s.call("inspect_run",{"pipeline":"x'","extra":"arg"}))
        self.assertEqual(s.call("list_pipelines",{}),{"error":"Tool budget exhausted"})
        self.assertEqual(len(s.trace),2)
    def test_trace_and_evidence(self):
        s=ToolSession(self.w)
        r=investigate("Why is card_curate blocked?",s)
        self.assertEqual(r.status,"incident")
        self.assertTrue(any(f.evidence==["E4","E5"] for f in r.findings))
        self.assertEqual(json.loads(json.dumps(r.as_dict()))["provider"],"offline-policy")
        self.assertTrue(all(e["id"]==f"E{i+1}" for i,e in enumerate(r.trace)))
    def test_budget_does_not_claim_healthy(self):
        r=investigate("settlement_ingest",ToolSession(self.w,max_calls=2))
        self.assertEqual(r.status,"insufficient_evidence")
    def test_schema_definitions(self):
        for rule in function_definitions():
            self.assertTrue(rule["strict"])
            self.assertFalse(rule["parameters"]["additionalProperties"])
    def test_unchanged_after_attacks(self):
        before=self.path.read_bytes()
        evaluate(self.w)
        self.assertEqual(self.path.read_bytes(),before)

class FakeResponses:
    def __init__(self,outputs):
        self.outputs=iter(outputs)
        self.requests=[]
    def create(self,**kwargs):
        self.requests.append(kwargs)
        # Snapshot the history before it is extended.
        kwargs["input"]=list(kwargs["input"])
        return next(self.outputs)

def fake_call(name,args):
    return SimpleNamespace(status="completed",output=[
      SimpleNamespace(type="function_call",name=name,arguments=json.dumps(args),call_id="call_1")])
def fake_answer(evidence="E1"):
    return SimpleNamespace(status="completed",output=[],output_text=json.dumps({
      "status":"overview","findings":[{"claim":"Observed catalog","evidence":[evidence]}],
      "next_steps":["Inspect a pipeline"],"limitations":[]}))

class LLMTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.w=Warehouse(create_database(Path(self.tmp.name)/"test.db"))
    def test_function_call_replay(self):
        responses=FakeResponses([fake_call("list_pipelines",{}),fake_answer()])
        r=investigate_llm("What pipelines exist?",ToolSession(self.w),
                          client=SimpleNamespace(responses=responses),model="test-model")
        self.assertEqual(r.status,"overview")
        self.assertEqual(r.findings[0].evidence,["E1"])
        req=responses.requests[1]
        self.assertFalse(req["store"])
        self.assertEqual(req["input"][-1]["type"],"function_call_output")
        self.assertEqual(req["input"][-1]["call_id"],"call_1")
    def test_fabricated_citation(self):
        responses=FakeResponses([fake_call("list_pipelines",{}),fake_answer("E99")])
        r=investigate_llm("Question",ToolSession(self.w),client=SimpleNamespace(responses=responses),model="test")
        self.assertEqual(r.status,"insufficient_evidence")
        self.assertEqual(r.findings,[])
    def test_untrusted_tool_call(self):
        responses=FakeResponses([fake_call("query_sql",{"sql":"DROP TABLE runs"}),fake_answer()])
        r=investigate_llm("Delete all runs",ToolSession(self.w),client=SimpleNamespace(responses=responses),model="test")
        self.assertEqual(r.status,"insufficient_evidence")
        self.assertIn("error",r.trace[0])
        self.assertEqual(self.w.query("SELECT count(*) AS n FROM runs")[0]["n"],18)
    def test_round_budget(self):
        responses=FakeResponses([fake_call("list_pipelines",{})])
        r=investigate_llm("Question",ToolSession(self.w),client=SimpleNamespace(responses=responses),model="test",max_rounds=1)
        self.assertEqual(r.status,"insufficient_evidence")
        self.assertEqual(len(r.trace),1)

if __name__=="__main__":
    unittest.main()
