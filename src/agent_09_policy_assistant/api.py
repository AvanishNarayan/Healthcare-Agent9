"""HTTP interface for Agent 9."""
import psycopg
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from agent_09_policy_assistant.agent import AgentResult, ask
from agent_09_policy_assistant.audit import write_audit
from agent_09_policy_assistant.ingest import DATABASE_URL

ROLES = {"staff", "nursing", "doctors", "security", "hr", "management"}

app = FastAPI(title="Agent 9: Policy and SOP assistant", version="0.1.0")


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class AskResponse(BaseModel):
    audit_id: int
    result: AgentResult


@app.get("/health")
def health() -> dict:
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
            conn.execute("SELECT 1")
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ok", "database": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask_endpoint(
    body: AskRequest,
    x_user_id: str | None = Header(default=None),
    x_user_role: str | None = Header(default=None),
) -> AskResponse:
    """User identity and role come from headers set by the platform's login
    gateway, never from the request body. Do not expose this service directly."""
    if not x_user_id or not x_user_role:
        raise HTTPException(status_code=401, detail="missing user headers")
    if x_user_role not in ROLES:
        raise HTTPException(status_code=403, detail="unknown role")

    result = ask(body.question, x_user_role)
    audit_id = write_audit(x_user_id, x_user_role, body.question, result)
    return AskResponse(audit_id=audit_id, result=result)