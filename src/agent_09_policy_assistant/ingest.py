"""Load the sample SOPs into Postgres: documents, chunks and embeddings."""
import csv
import os
import sys
from pathlib import Path

import httpx
import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATABASE_URL = os.environ["DATABASE_URL"]

# Any OpenAI-compatible embeddings endpoint: Ollama in development, vLLM in production.
EMBED_BASE_URL = os.environ.get("EMBED_BASE_URL", "http://localhost:11434/v1")
EMBED_API_KEY = os.environ.get("EMBED_API_KEY", "ollama")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")
EMBED_DIM = int(os.environ.get("EMBED_DIM", "768"))  # must match db/schema.sql
# nomic-embed-text needs these prefixes. Models such as BGE-M3 need none: set both to empty.
EMBED_DOC_PREFIX = os.environ.get("EMBED_DOC_PREFIX", "search_document: ")
EMBED_QUERY_PREFIX = os.environ.get("EMBED_QUERY_PREFIX", "search_query: ")

DATA_DIR = Path(os.environ.get("DATA_DIR", str(ROOT / "data")))
SOP_DIR = DATA_DIR / "sample_sops"
REGISTER = DATA_DIR / "document_register.csv"


def split_sections(text: str) -> list[tuple[str, str]]:
    """Split a markdown file into (section_title, content) at '## ' headings.
    Everything before the first '## ' (title, metadata, banner) is skipped."""
    sections = []
    title = None
    lines = []
    for line in text.splitlines():
        if line.startswith("## "):
            if title is not None:
                sections.append((title, "\n".join(lines).strip()))
            title = line[3:].strip()
            lines = []
        elif title is not None:
            lines.append(line)
    if title is not None:
        sections.append((title, "\n".join(lines).strip()))
    return [(t, c) for t, c in sections if c]


def embed(texts: list[str]) -> list[list[float]]:
    response = httpx.post(
        f"{EMBED_BASE_URL}/embeddings",
        headers={"Authorization": f"Bearer {EMBED_API_KEY}"},
        json={"model": EMBED_MODEL, "input": texts},
        timeout=300,
    )
    response.raise_for_status()
    items = sorted(response.json()["data"], key=lambda d: d.get("index", 0))
    vectors = [d["embedding"] for d in items]
    for v in vectors:
        if len(v) != EMBED_DIM:
            raise ValueError(
                f"Expected {EMBED_DIM} dimensions, got {len(v)}. "
                "Set EMBED_DIM and the vector size in db/schema.sql to match the model."
            )
    return vectors


def vector_literal(v: list[float]) -> str:
    return "[" + ",".join(str(x) for x in v) + "]"


def main() -> None:
    try:
        httpx.get(EMBED_BASE_URL, timeout=5)
    except Exception:
        print("Cannot reach the embeddings service at", EMBED_BASE_URL)
        print("Open Ollama from the Start menu and try again.")
        sys.exit(1)

    with REGISTER.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    total_chunks = 0
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM documents")  # chunks are removed too
            for row in rows:
                text = (SOP_DIR / row["source_file"]).read_text(encoding="utf-8")
                sections = split_sections(text)
                roles = [r.strip() for r in row["allowed_roles"].split(";") if r.strip()]

                cur.execute(
                    """
                    INSERT INTO documents
                        (document_id, title, owner, version, effective_date,
                         status, allowed_roles, source_file)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        row["document_id"], row["title"], row["owner"],
                        row["version"], row["effective_date"], row["status"],
                        roles, row["source_file"],
                    ),
                )
                doc_pk = cur.fetchone()[0]

                inputs = [
                    f"{EMBED_DOC_PREFIX}{row['title']}. {t}. {c}" for t, c in sections
                ]
                vectors = embed(inputs)
                for (t, c), v in zip(sections, vectors):
                    cur.execute(
                        """
                        INSERT INTO chunks (document_pk, section_title, content, embedding)
                        VALUES (%s, %s, %s, %s::vector)
                        """,
                        (doc_pk, t, c, vector_literal(v)),
                    )
                total_chunks += len(sections)
                print(f"{row['document_id']} v{row['version']} [{row['status']}] "
                      f"-> {len(sections)} chunks")
        conn.commit()

    print(f"\nDone: {len(rows)} documents, {total_chunks} chunks stored.")


if __name__ == "__main__":
    main()