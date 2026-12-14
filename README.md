# Automated Text-to-SQL Self-Service BI Assistant

An interactive business intelligence assistant that translates natural-language questions into read-only DuckDB SQL queries over the **Olist Brazilian E-Commerce Dataset**. It combines **RAG (ChromaDB)** for schema and example query retrieval, **Google Gemini** (`gemini-3.5-flash-lite`) for SQL generation and result summaries, **`sqlglot`** for AST-level read-only security guardrails, and **Plotly + Streamlit** for visualizations.

## Key Features
- **Semantic Schema & Example RAG:** Retrieves relevant table metadata, business rules, and golden SQL queries from ChromaDB (`src/rag_retriever.py`).
- **Read-Only SQL Guardrails:** Parses and validates generated SQL with `sqlglot` to block mutating or DDL operations (`DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, `CREATE`, `TRUNCATE`, `COPY`) before execution (`src/sql_guardrails.py`).
- **Automated Charting & Summaries:** Generates Plotly charts automatically based on query result structure (`src/chart_generator.py`) and produces concise business takeaways.
- **Benchmark Evaluation:** Includes an automated test suite (`evaluation/benchmark_eval.py`) covering analytics queries and security guardrail checks.

## Tech Stack
- **Language & App:** Python, Streamlit
- **Database & Analytics:** DuckDB, Pandas
- **Vector Store & LLM:** ChromaDB, Google Gemini (`google-genai`, `gemini-3.5-flash-lite`)
- **SQL Parsing & Visualization:** `sqlglot`, Plotly

## Project Structure
```text
text-to-sql/
├── app.py                        # Streamlit BI web application
├── knowledge_base/
│   ├── schema_docs.json          # Table schemas and business rules
│   └── golden_queries.json       # Reference question-SQL pairs
├── src/
│   ├── db_setup.py               # Loads CSVs into DuckDB & creates semantic views
│   ├── rag_retriever.py          # ChromaDB indexing and context retrieval
│   ├── sql_guardrails.py         # Read-only SQL validation with sqlglot
│   └── chart_generator.py        # Automatic Plotly chart builder
├── evaluation/
│   └── benchmark_eval.py         # End-to-end query and guardrail benchmark suite
└── data/                         # Local DuckDB database & ChromaDB persistence