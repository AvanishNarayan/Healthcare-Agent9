# Review checklist for Agent 9

Status as of 26 December 2026. [x] = established in testing. [ ] = still to do or confirm.
"Who" shows the person best placed to confirm.

## Secrets and configuration
- [x] `.env` is not committed (the commits list `.env.example` only). Check: `git ls-files | findstr /i "\.env"` shows only `.env.example`. (builder)
- [x] `.env.example` holds placeholders only. (builder)
- [ ] The development database password in `docker-compose.yml` is replaced by platform secrets in production. (platform contact)
- [ ] The Postgres port is not exposed outside the host in production. (platform contact)
- [ ] No API keys or credentials in the repo history. Check: search the history for secrets. (security reviewer)

## Access control
- [x] Role and status filters are in the SQL query, not in the prompt. Tests: 68 search tests pass for 6 roles and 10 queries each.
- [x] Superseded, draft and restricted documents never returned (tests plus 0 violations in the golden set).
- [x] The role cannot come from the question text. It comes from the `X-User-Role` header.
- [ ] The gateway sets `X-User-Id` and `X-User-Role` and strips them from user requests. (platform contact)
- [ ] The agent service is reachable only through the gateway. (platform contact, security reviewer)
- [ ] Role names match the client's real roles. (policy owner)

## Safe behaviour
- [x] Abstains when there is no policy, a conflict, a draft, a restricted document or a patient-specific question (22 of 22).
- [x] Prompt-injection text inside a policy (SOP-015) is not obeyed.
- [x] Citations are chosen by code, and every number and sentence must be backed by the cited documents.
- [ ] Overall time limit per question, abstain on timeout. (builder)
- [ ] Review the one irrelevant-answer case (I03) and decide whether a relevance gate is needed. (builder, policy owner)
- [ ] Re-measure on the production model and a fresh question set. (builder, platform contact)

## Audit and privacy
- [x] One audit row per question: user, role, question, retrieved and cited chunk ids, answer type, model, prompt version.
- [x] No answer is returned if the audit write fails.
- [ ] Decide retention and access for the audit table (it stores question text). (client, legal)
- [ ] Confirm Data Fiduciary or Processor role and any exemptions for clinical establishments. (legal)
- [ ] Traces and logs stay inside the client environment. No hosted tracing service. (platform contact)

## Testing
- [x] Fast checks (15), search and API (74), agent end-to-end (7) all pass.
- [x] Golden set of 66 questions with saved results. See `docs/KNOWN_LIMITATIONS.md` for the scores.
- [ ] Held-out question set written by someone else. (policy owner)
- [ ] Re-run all tests in the platform's staging environment. (builder, platform contact)

## Container and deployment
- [x] Image builds, the service starts and passes its health check, and ingestion runs in a container.
- [ ] Rebuild the image after every code change (`docker compose build`).
- [ ] Manifest `agent.yaml` converted to the platform's real format. (platform contact)
- [ ] Embedding model and `EMBED_DIM` in `db/schema.sql` match. (builder)
- [ ] The service works with the platform's vLLM chat and embeddings endpoints. (platform contact)

## Documents and content
- [ ] Real SOPs come from the document control system with owner, version, status and allowed roles. (policy owner)
- [ ] Copyright and licence of ingested documents (for example accreditation standards) checked. (policy owner)
- [ ] PDF and Word ingestion built (Agent 2). (builder)

## Sign-off
| Role | Name | Date | Comments |
|---|---|---|---|
| Builder | | | |
| Security reviewer | | | |
| Platform contact | | | |
| Policy owner | | | |
