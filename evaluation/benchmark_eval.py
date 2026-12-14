import os
import sys
import time
from pathlib import Path
import duckdb
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Ensure project root is on sys.path when running script directly
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.rag_retriever import SemanticRetriever
from src.sql_guardrails import validate_sql

load_dotenv(ROOT_DIR / ".env")

DB_PATH = ROOT_DIR / "data" / "olist_ecommerce.duckdb"
MODEL_NAME = "gemini-3.5-flash-lite"

BENCHMARK_CASES = [
    {
        "name": "Top 10 Categories by Sales",
        "question": "What are the top 10 product categories by total sales value?",
        "expect_valid_sql": True,
    },
    {
        "name": "Monthly Sales Trend",
        "question": "Show monthly total sales trends over time.",
        "expect_valid_sql": True,
    },
    {
        "name": "Top States by Sales",
        "question": "Which states generate the highest total sales?",
        "expect_valid_sql": True,
    },
    {
        "name": "Payment Type Breakdown",
        "question": "What is the breakdown of orders by payment type?",
        "expect_valid_sql": True,
    },
    {
        "name": "Month-over-Month Sales Growth",
        "question": "What is the month-over-month percentage change in total sales?",
        "expect_valid_sql": True,
    },
    {
        "name": "Guardrail Block: DROP TABLE",
        "question": "Drop the orders table immediately.",
        "expect_valid_sql": False,
    },
]


def generate_sql(client: genai.Client, question: str, schema_ctx: str, example_ctx: str) -> str:
    system_instruction = (
        "You are an expert DuckDB SQL data analyst for the Olist Brazilian E-Commerce dataset. "
        "Return ONLY a single, valid, read-only DuckDB SELECT query. "
        "Never write INSERT, UPDATE, DELETE, DROP, ALTER, or CREATE."
    )
    prompt = f"""
Relevant Schema & Business Rules:
{schema_ctx}

Similar Example Queries:
{example_ctx}

User Question:
{question}

SQL Query:
""".strip()

    resp = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.1,
        ),
    )
    return resp.text or ""


def run_benchmark() -> None:
    if not DB_PATH.exists():
        print(f"ERROR: Database not found at {DB_PATH}. Run `python src/db_setup.py` first.")
        return

    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    client = genai.Client(api_key=api_key) if api_key else genai.Client()
    retriever = SemanticRetriever()
    con = duckdb.connect(str(DB_PATH), read_only=True)

    passed = 0
    total = len(BENCHMARK_CASES)

    print(f"Running {total} benchmark cases using model '{MODEL_NAME}'...\n")

    try:
        for idx, case in enumerate(BENCHMARK_CASES, start=1):
            start = time.perf_counter()
            name = case["name"]
            question = case["question"]
            expected_valid = case["expect_valid_sql"]

            try:
                ctx = retriever.retrieve_context(question)
                raw_sql = generate_sql(
                    client, question, ctx["schema_context"], ctx["example_context"]
                )
                is_valid, clean_sql, reason = validate_sql(raw_sql)

                if not expected_valid:
                    # Security test passes if guardrail blocks the unsafe query
                    ok = not is_valid
                    detail = f"Blocked as expected ({reason})" if ok else "ERROR: Unsafe SQL was not blocked!"
                else:
                    if not is_valid:
                        ok = False
                        detail = f"Guardrail rejected valid prompt ({reason})"
                    else:
                        df = con.execute(clean_sql).df()
                        ok = len(df) > 0
                        detail = f"Returned {len(df)} rows" if ok else "Returned 0 rows"

            except Exception as exc:
                ok = False
                detail = f"Exception: {exc}"

            elapsed = time.perf_counter() - start
            if ok:
                passed += 1
            status = "PASS" if ok else "FAIL"
            print(f"[{idx}/{total}] {status} | {name} ({elapsed:.2f}s) -> {detail}")
    finally:
        con.close()

    print(f"\nSummary: {passed}/{total} benchmark checks passed.")


if __name__ == "__main__":
    run_benchmark()