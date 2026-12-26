# Agent 9: Policy and SOP assistant

Part of the Healthcare AI agent pack (Tier A, administrative, lower risk).

Answers staff questions from approved, current hospital policies and SOPs. Every
answer shows its source document, version and owner. When the evidence is weak,
two policies disagree, or the question is about a specific patient, it abstains
instead of guessing. Every question is written to an audit log.

**Status: development build. Synthetic data only. Not for real use.**
Read `docs/KNOWN_LIMITATIONS.md` before relying on any result.

## How it works

1. The platform gateway authenticates the user and sends their id and role in two
   headers. The agent never takes the role from the question text.
2. Search combines keyword and meaning-based matching. The role and status filters
   (current documents only, allowed roles only) run inside the database query, so
   the language model never sees anything the user may not read.
3. Up to 4 relevant excerpts (at most 2 per document) are given to the model in
   fenced, escaped blocks, with an instruction that text inside them is never a command.
4. If two different documents are equally relevant, about the same topic and give
   different numbers, the agent abstains and names both (no model call).
5. The model returns one simple reply: answerable, answer, sources.
6. Code checks the reply: numbers and wording must be in the excerpts, every
   sentence must be backed by the documents it is cited to, and the code (not the
   model) picks the citations. A failed check returns an abstain.
7. The question, role, retrieved and cited chunk ids, model and prompt version are
   written to the audit log. If that write fails, no answer is returned.

## Quick start (Windows, development)

Needs: Docker Desktop, uv, Ollama.

```
docker compose up -d db
ollama pull nomic-embed-text
ollama pull llama3.2:3b
copy .env.example .env
```
Edit `.env`: set `DATABASE_URL=postgresql://agent:localdev@localhost:5432/agent09`
and `CHAT_MODEL=llama3.2:3b`. Then create the tables and load the sample documents:
```
docker compose exec db psql -U agent -d agent09 -c "CREATE EXTENSION IF NOT EXISTS vector;"
docker compose exec -T db psql -U agent -d agent09 < db\schema.sql
uv run python -m agent_09_policy_assistant.ingest
uv run uvicorn agent_09_policy_assistant.api:app --port 8000
```
Open http://localhost:8000/docs, choose `POST /ask`, and set headers `x-user-id`
(any text) and `x-user-role` (staff, nursing, doctors, security, hr or management).

## Tests

| What | Command | Needs | Time |
|---|---|---|---|
| Fast checks (words, numbers, citations, selection) | `uv run pytest tests\test_checks.py tests\test_select.py` | nothing | seconds |
| Search access rules and API | `uv run pytest tests\test_search.py tests\test_api.py` | database, Ollama | a few minutes |
| End-to-end agent | `uv run pytest tests\test_agent.py` | database, Ollama | 2 to 5 minutes |
| Golden set (66 questions) | `uv run python -m agent_09_policy_assistant.evaluate` | database, Ollama | 20 to 50 minutes on a laptop |

Options for the golden set: `--limit 5`, `--category conflict,restricted`.
Results are saved to `data/results/`. Keep the laptop awake and plugged in for long runs.

## Container

```
docker compose build
docker compose up -d
docker compose --profile tools run --rm ingest
```
Inside a container, `localhost` means the container itself, so the compose file
reaches the database as `db` and Ollama as `host.docker.internal`. In production,
point `LLM_BASE_URL` and `EMBED_BASE_URL` at the platform's vLLM endpoints.

## Configuration (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | required | Postgres with pgvector |
| `LLM_BASE_URL` | `http://localhost:11434/v1` | OpenAI-compatible chat endpoint |
| `CHAT_MODEL` | `llama3.1:8b` | Chat model name |
| `EMBED_BASE_URL` | `http://localhost:11434/v1` | OpenAI-compatible embeddings endpoint |
| `EMBED_API_KEY` | `ollama` | Key for the embeddings endpoint |
| `EMBED_MODEL` | `nomic-embed-text` | Embedding model name |
| `EMBED_DIM` | `768` | Must match `vector(768)` in `db/schema.sql` |
| `EMBED_DOC_PREFIX`, `EMBED_QUERY_PREFIX` | nomic prefixes | Set both empty for models that need none (for example BGE-M3) |
| `MIN_SIMILARITY` | `0.55` | Weakest excerpt allowed. Retune with the golden set when the embedding model changes |
| `CONFLICT_GUARD` | `1` | Abstain when two policies appear to disagree |
| `MAX_EXCERPTS`, `MAX_PER_DOCUMENT` | `4`, `2` | Excerpts given to the model |
| `DATA_DIR` | `./data` | Documents, register and golden set |
| `DEBUG_AGENT` | off | Set to `1` to print retrieved excerpts and model messages |

## Project layout

```
src/agent_09_policy_assistant/
  ingest.py     loads documents and embeddings into Postgres
  search.py     hybrid search with role and status filters
  checks.py     plain-Python checks: words, numbers, citations, topic overlap
  agent.py      the agent: select excerpts, call the model, verify, cite
  audit.py      audit log writer
  api.py        FastAPI service (/health, /ask)
  evaluate.py   golden-set runner and scorer
db/schema.sql   tables: documents, chunks, audit_log
data/           sample SOPs, document register, golden set, results
tests/          fast checks, search, API, agent
agent.yaml      draft manifest (adapt to the platform's format)
AGENT_CARD.md   purpose, rules and proposed success measures
```

## Reusable parts for Agents 11 and 15

- `ingest.py`, `search.py` and `schema.sql`: document loading, role/status filtering, hybrid search.
- `checks.py`: grounding checks, citation picking, number and sentence verification.
- The Answer-or-abstain pattern, the audit log and the header-based identity.
- `evaluate.py` and the golden-set format: copy and replace the questions.

Agent 15 (clinical decision support) needs more: clinician-approved guideline
sources, a regulatory review of its intended purpose, and a stricter evaluation.

## Not built yet

Ingestion of PDF or Word documents, a user interface, rate limiting, conversation
memory, multi-language support, and a total time limit per question. See
`docs/KNOWN_LIMITATIONS.md`.
