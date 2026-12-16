"""Optional Streamlit investigation console. Run streamlit run app.py."""
import json
import tempfile
from pathlib import Path
import streamlit as st
from data_agent.agent import investigate
from data_agent.evaluate import CASES
from data_agent.seed import create_database
from data_agent.tools import ToolSession
from data_agent.warehouse import Warehouse

st.set_page_config(page_title="DataOps Investigation Agent",page_icon="🔎",layout="wide")
st.title("DataOps Investigation Agent")
st.caption("Synthetic financial data platform · read-only investigation · evidence-backed reports")

@st.cache_resource
def demo_db():
    path=Path(tempfile.mkdtemp(prefix="data-agent-"))/"telemetry.db"
    return create_database(path)

provider=st.sidebar.selectbox("Planner",["Offline policy","OpenAI Responses"])
preset=st.selectbox("Suggested investigation",[c[0] for c in CASES])
question=st.text_area("Question",value=preset,max_chars=2000,key="query_"+preset)
if st.button("Investigate",type="primary"):
    session=ToolSession(Warehouse(demo_db()))
    with st.spinner("Inspecting operational evidence…"):
        if provider=="OpenAI Responses":
            from data_agent.llm import investigate_llm
            try:
                report=investigate_llm(question,session)
            except (RuntimeError,ValueError) as exc:
                st.error(str(exc))
                st.stop()
        else:
            report=investigate(question,session)
    st.session_state["report"]=report
if "report" in st.session_state:
    report=st.session_state["report"]
    st.subheader(report.question)
    left,right=st.columns(2)
    left.metric("Investigation status",report.status.replace("_"," ").title())
    right.metric("Tool calls",len(report.trace))
    st.markdown(report.markdown())
    with st.expander("Inspect evidence and tool inputs"):
        for entry in report.trace:
            st.markdown("**"+entry["id"]+" — "+entry["tool"]+"**")
            st.json(entry)
    st.download_button("Export investigation JSON",json.dumps(report.as_dict(),indent=2),
                       file_name="investigation.json",mime="application/json")
