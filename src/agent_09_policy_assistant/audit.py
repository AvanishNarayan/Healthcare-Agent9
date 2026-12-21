"""Audit log: one database row for every question asked."""
import psycopg

from agent_09_policy_assistant.agent import AgentResult
from agent_09_policy_assistant.ingest import DATABASE_URL


def write_audit(user_id: str, role: str, question: str, result: AgentResult) -> int:
    """Record who asked what, what was retrieved and what came back.
    Returns the audit row id. Raises if the row cannot be written."""
    with psycopg.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO audit_log
                (user_id, user_role, question, retrieved_chunk_ids,
                 answer_type, cited_chunk_ids, model_name, prompt_version)
            VALUES (%s, %s, %s, %s::int[], %s, %s::int[], %s, %s)
            RETURNING id
            """,
            (
                user_id, role, question, result.retrieved_chunk_ids,
                result.answer_type, [c.chunk_id for c in result.citations],
                result.model_name, result.prompt_version,
            ),
        )
        return cur.fetchone()[0]