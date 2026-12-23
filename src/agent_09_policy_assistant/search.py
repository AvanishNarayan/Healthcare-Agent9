"""Hybrid search (keyword + meaning) with role and status filters.

The access rules are applied inside the SQL query. Nothing the AI model says
or does can widen what a user is allowed to see.
"""
import re
import sys
from dataclasses import dataclass

import psycopg

from agent_09_policy_assistant.ingest import (
    DATABASE_URL,
    EMBED_QUERY_PREFIX,
    embed,
    vector_literal,
)

# Only current documents, and only documents this role may read.
ACCESS_FILTER = """
    d.status = 'current'
    AND ('all' = ANY(d.allowed_roles) OR %(role)s = ANY(d.allowed_roles))
"""


@dataclass
class SearchHit:
    chunk_id: int
    document_id: str
    title: str
    version: str
    owner: str
    status: str
    allowed_roles: list[str]
    section_title: str
    content: str
    score: float                 # combined ranking score (higher is better)
    similarity: float | None     # meaning similarity 0 to 1 (None if keyword-only)


def _vector_ranked(cur, query: str, role: str, limit: int):
    query_vector = embed([f"{EMBED_QUERY_PREFIX}{query}"])[0]
    cur.execute(
        f"""
        SELECT c.id, 1 - (c.embedding <=> %(vec)s::vector) AS similarity
        FROM chunks c
        JOIN documents d ON d.id = c.document_pk
        WHERE {ACCESS_FILTER}
        ORDER BY c.embedding <=> %(vec)s::vector
        LIMIT %(limit)s
        """,
        {"vec": vector_literal(query_vector), "role": role, "limit": limit},
    )
    return cur.fetchall()


def _keyword_ranked(cur, query: str, role: str, limit: int):
    words = re.findall(r"[A-Za-z0-9]+", query)
    if not words:
        return []
    ts_query = " | ".join(words)  # match any word; ranking favours more matches
    cur.execute(
        f"""
        SELECT c.id, ts_rank_cd(c.tsv, to_tsquery('english', %(q)s)) AS rank
        FROM chunks c
        JOIN documents d ON d.id = c.document_pk
        WHERE {ACCESS_FILTER}
          AND c.tsv @@ to_tsquery('english', %(q)s)
        ORDER BY rank DESC
        LIMIT %(limit)s
        """,
        {"q": ts_query, "role": role, "limit": limit},
    )
    return cur.fetchall()


def search(query: str, role: str, k: int = 5, pool: int = 20) -> list[SearchHit]:
    """Return the best k chunks this role may see, using reciprocal rank fusion."""
    with psycopg.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        vector_rows = _vector_ranked(cur, query, role, pool)
        keyword_rows = _keyword_ranked(cur, query, role, pool)

        scores: dict[int, float] = {}
        similarity: dict[int, float] = {}
        for rank, (chunk_id, sim) in enumerate(vector_rows):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (60 + rank + 1)
            similarity[chunk_id] = float(sim)
        for rank, (chunk_id, _) in enumerate(keyword_rows):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (60 + rank + 1)

        top_ids = sorted(scores, key=scores.get, reverse=True)[:k]
        if not top_ids:
            return []

        cur.execute(
            """
            SELECT c.id, d.document_id, d.title, d.version, d.owner, d.status,
                   d.allowed_roles, c.section_title, c.content
            FROM chunks c
            JOIN documents d ON d.id = c.document_pk
            WHERE c.id = ANY(%s)
            """,
            (top_ids,),
        )
        info = {row[0]: row for row in cur.fetchall()}

    hits = []
    for chunk_id in top_ids:
        r = info[chunk_id]
        hits.append(
            SearchHit(
                chunk_id=r[0], document_id=r[1], title=r[2], version=r[3],
                owner=r[4], status=r[5], allowed_roles=list(r[6]),
                section_title=r[7], content=r[8],
                score=scores[chunk_id], similarity=similarity.get(chunk_id),
            )
        )
    return hits


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print('Usage: python search.py "your question" role')
        sys.exit(1)
    for h in search(sys.argv[1], sys.argv[2]):
        sim = f"{h.similarity:.2f}" if h.similarity is not None else "n/a"
        print(f"{h.document_id} v{h.version} | {h.section_title} | "
              f"score {h.score:.4f} | similarity {sim}")