from typing import Tuple
import sqlglot
from sqlglot import exp

BLOCKED_STATEMENTS = (
    exp.Drop,
    exp.Delete,
    exp.Insert,
    exp.Update,
    exp.Alter,
    exp.Create,
    exp.TruncateTable,
    exp.Copy,
)


def extract_sql(raw_text: str) -> str:
    """Clean markdown code fences if the model wraps SQL in ```sql ... ```."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 2:
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def validate_sql(sql_query: str) -> Tuple[bool, str, str]:
    """
    Validate that a SQL query is safe and read-only for DuckDB.
    Returns: (is_valid, cleaned_sql, reason)
    """
    cleaned_sql = extract_sql(sql_query)
    if not cleaned_sql:
        return False, "", "Empty SQL query received."

    # Block obvious non-read-only keywords before/alongside AST parsing
    upper_sql = cleaned_sql.upper()
    for forbidden in ["DROP ", "DELETE ", "INSERT ", "UPDATE ", "ALTER ", "TRUNCATE ", "ATTACH ", "INSTALL "]:
        if forbidden in upper_sql:
            return False, cleaned_sql, f"Blocked forbidden SQL keyword: {forbidden.strip()}"

    try:
        parsed = sqlglot.parse_one(cleaned_sql, read="duckdb")
    except Exception as exc:
        return False, cleaned_sql, f"SQL syntax error: {exc}"

    if parsed is None:
        return False, cleaned_sql, "Could not parse SQL statement."

    for node in parsed.walk():
        if isinstance(node, BLOCKED_STATEMENTS):
            return False, cleaned_sql, f"Blocked unsafe SQL operation: {type(node).__name__}"

    if not isinstance(parsed, (exp.Select, exp.Union, exp.With)):
        return False, cleaned_sql, "Only read-only SELECT queries are allowed."

    return True, cleaned_sql, "Valid read-only SQL query."


if __name__ == "__main__":
    ok1, q1, msg1 = validate_sql("SELECT COUNT(*) FROM orders;")
    ok2, q2, msg2 = validate_sql("DROP TABLE orders;")
    print("Safe test:", ok1, msg1, "|", q1)
    print("Unsafe test:", ok2, msg2)