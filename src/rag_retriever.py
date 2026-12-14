import json
from pathlib import Path
import chromadb

BASE_DIR = Path(__file__).resolve().parent.parent
KB_DIR = BASE_DIR / "knowledge_base"
CHROMA_PATH = BASE_DIR / "data" / "chroma_db"


class SemanticRetriever:
    def __init__(self, persist_dir: Path = CHROMA_PATH) -> None:
        persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(persist_dir))
        self.schema_collection = self.client.get_or_create_collection(
            name="olist_schema_docs"
        )
        self.examples_collection = self.client.get_or_create_collection(
            name="olist_golden_queries"
        )
        self._build_index_if_empty()

    def _build_index_if_empty(self) -> None:
        if self.schema_collection.count() == 0:
            schema_file = KB_DIR / "schema_docs.json"
            if schema_file.exists():
                docs = json.loads(schema_file.read_text(encoding="utf-8"))
                ids, texts, metadatas = [], [], []
                for idx, item in enumerate(docs):
                    cols = ", ".join(item.get("columns", []))
                    rules = " ".join(item.get("business_rules", []))
                    content = (
                        f"Table: {item.get('table_name')}\n"
                        f"Description: {item.get('description')}\n"
                        f"Columns: {cols}\n"
                        f"Business Rules: {rules}"
                    )
                    ids.append(f"schema_{idx}")
                    texts.append(content)
                    metadatas.append({"table_name": item.get("table_name", "")})
                if ids:
                    self.schema_collection.add(
                        ids=ids, documents=texts, metadatas=metadatas
                    )

        if self.examples_collection.count() == 0:
            examples_file = KB_DIR / "golden_queries.json"
            if examples_file.exists():
                examples = json.loads(examples_file.read_text(encoding="utf-8"))
                ids, texts, metadatas = [], [], []
                for idx, ex in enumerate(examples):
                    question = ex.get("question", "")
                    sql = ex.get("sql", "")
                    content = f"Question: {question}\nSQL: {sql}"
                    ids.append(f"example_{idx}")
                    texts.append(content)
                    metadatas.append({"question": question, "sql": sql})
                if ids:
                    self.examples_collection.add(
                        ids=ids, documents=texts, metadatas=metadatas
                    )

    def retrieve_context(
        self, query: str, n_schemas: int = 4, n_examples: int = 3
    ) -> dict:
        schema_results = self.schema_collection.query(
            query_texts=[query], n_results=min(n_schemas, max(1, self.schema_collection.count()))
        )
        example_results = self.examples_collection.query(
            query_texts=[query], n_results=min(n_examples, max(1, self.examples_collection.count()))
        )

        schema_docs = (
            schema_results.get("documents", [[]])[0]
            if self.schema_collection.count() > 0
            else []
        )
        example_docs = (
            example_results.get("documents", [[]])[0]
            if self.examples_collection.count() > 0
            else []
        )

        return {
            "schema_context": "\n\n---\n\n".join(schema_docs),
            "example_context": "\n\n---\n\n".join(example_docs),
        }


if __name__ == "__main__":
    retriever = SemanticRetriever()
    ctx = retriever.retrieve_context("top product categories by total sales")
    print("Schema count:", retriever.schema_collection.count())
    print("Examples count:", retriever.examples_collection.count())
    print("Sample schema match:\n", ctx["schema_context"][:300])