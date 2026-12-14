import os
from pathlib import Path
import duckdb
from dotenv import load_dotenv
from google import genai
from google.genai import types
import pandas as pd
import streamlit as st

from src.chart_generator import build_auto_chart
from src.rag_retriever import SemanticRetriever
from src.sql_guardrails import validate_sql

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "olist_ecommerce.duckdb"
DEFAULT_MODEL = "gemini-3.5-flash-lite"

st.set_page_config(
    page_title="Olist Text-to-SQL BI Assistant",
    page_icon="📊",
    layout="wide",
)


@st.cache_resource
def get_retriever() -> SemanticRetriever:
    return SemanticRetriever()


def get_gemini_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if api_key:
        return genai.Client(api_key=api_key)
    return genai.Client()


def generate_sql_from_question(
    client: genai.Client,
    question: str,
    schema_context: str,
    example_context: str,
    model_name: str = DEFAULT_MODEL,
) -> str:
    system_instruction = (
        "You are an expert DuckDB SQL data analyst for the Olist Brazilian E-Commerce dataset. "
        "Return ONLY a single, valid, read-only DuckDB SELECT query. "
        "Do not include explanations or markdown fences unless necessary, and never write INSERT, UPDATE, DELETE, DROP, ALTER, or CREATE."
    )
    prompt = f"""
Relevant Schema & Business Rules:
{schema_context}

Similar Example Queries:
{example_context}

User Question:
{question}

SQL Query:
""".strip()

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.1,
        ),
    )
    return response.text or ""


def generate_answer_summary(
    client: genai.Client,
    question: str,
    sql_query: str,
    df: pd.DataFrame,
    model_name: str = DEFAULT_MODEL,
) -> str:
    preview_csv = df.head(20).to_csv(index=False)
    prompt = f"""
User Question: {question}
SQL Executed: {sql_query}
Row Count: {len(df)}

Query Results (up to 20 rows):
{preview_csv}

Provide a clear, concise 2-4 sentence business summary of the key findings based strictly on the results above.
""".strip()

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2),
    )
    return (response.text or "").strip()


def run_duckdb_query(sql_query: str) -> pd.DataFrame:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found at {DB_PATH}. Run `python src/db_setup.py` first."
        )
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return con.execute(sql_query).df()
    finally:
        con.close()


# --- UI Layout ---
st.title("📊 Automated Text-to-SQL Self-Service BI Assistant")
st.caption("Olist E-Commerce Dataset • RAG + Gemini + sqlglot Guardrails + DuckDB + Plotly")

with st.sidebar:
    st.header("Settings & Sample Questions")
    model_name = st.text_input("Gemini Model", value=DEFAULT_MODEL)

    sample_questions = [
        "What are the top 10 product categories by total sales value?",
        "Show monthly total sales trends over time.",
        "Which states generate the highest total sales?",
        "What is the breakdown of orders by payment type?",
        "What is the month-over-month percentage change in total sales?",
    ]
    st.markdown("**Try a sample question:**")
    for idx, sq in enumerate(sample_questions):
        if st.button(sq, key=f"sample_{idx}", use_container_width=True):
            st.session_state["question_input"] = sq

if "question_input" not in st.session_state:
    st.session_state["question_input"] = sample_questions[0]

user_question = st.text_input(
    "Ask a business question about Olist sales, orders, customers, payments, or reviews:",
    key="question_input",
)

run_clicked = st.button("Run Analysis", type="primary")

if run_clicked and user_question.strip():
    try:
        with st.spinner("Retrieving schema context and generating SQL..."):
            retriever = get_retriever()
            ctx = retriever.retrieve_context(user_question.strip())
            client = get_gemini_client()
            raw_sql = generate_sql_from_question(
                client=client,
                question=user_question.strip(),
                schema_context=ctx["schema_context"],
                example_context=ctx["example_context"],
                model_name=model_name.strip() or DEFAULT_MODEL,
            )

        is_valid, clean_sql, guard_reason = validate_sql(raw_sql)

        with st.expander("Generated SQL & Guardrail Check", expanded=True):
            if is_valid:
                st.success(f"Guardrail passed: {guard_reason}")
            else:
                st.error(f"Guardrail blocked query: {guard_reason}")
            st.code(clean_sql or raw_sql, language="sql")

        if not is_valid:
            st.stop()

        with st.spinner("Executing query on DuckDB..."):
            df = run_duckdb_query(clean_sql)

        st.subheader("Key Takeaway")
        with st.spinner("Summarizing findings..."):
            summary = generate_answer_summary(
                client=client,
                question=user_question.strip(),
                sql_query=clean_sql,
                df=df,
                model_name=model_name.strip() or DEFAULT_MODEL,
            )
        st.write(summary)

        chart = build_auto_chart(df, question=user_question.strip())
        if chart is not None:
            st.subheader("Visualization")
            st.plotly_chart(chart, use_container_width=True)

        st.subheader(f"Query Results ({len(df):,} rows)")
        st.dataframe(df, use_container_width=True)

    except Exception as exc:
        st.error(f"Something went wrong: {exc}")