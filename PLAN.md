# Project Plan: projectPedia (learning build, day zero)

Status: **Draft, decisions pending** (see section 7). No code is written yet beyond the empty Angular scaffold in `frontend/`.

## 1. Executive Summary
* **Project Vision:** Let a team chat with its messy project document folder (KT notes, developer docs, escalation matrices, plans, slides, spreadsheets) in any common format, with every answer citing its source file.
* **Target Audience:** v1: the members of this learning project, using one shared folder. Later: delivery and support teams in enterprises, and AI agents (Claude, Copilot) through MCP.
* **Core Value Proposition:** Find the right answer in scattered documents in seconds, and see exactly which file it came from.

## 2. Project Scope

### In Scope (MVP / Phase 1)
* **One source folder**, set in `.env` as `SOURCE_PATH`. It can be a local folder or a mapped network drive (for example J: or a UNC path). The app reads it in place and does not copy the files to S3.
* **Rescan control in `.env`:** `SCAN_MODE` (`manual` or `scheduled`) and `SCAN_INTERVAL_MINUTES`.
* **Formats (decided, option B):** PDF (text-based), DOCX, PPTX, XLSX, CSV, TXT, MD. Scanned PDFs and images are recorded as "failed: no extractable text" until OCR is added. Email (EML, MSG) and ZIP are not in v1.
* **Ingestion rules:** skip Office lock files (`~$*`), dedupe by SHA-256, keep the file's path and modified date as metadata, record a status and failure reason per file.
* **Sensitive data:**
  * Exclude files whose names match a configured pattern list (for example `*leave*`, `*salary*`, `*health*`, `*bank*`) from the index.
  * Redact Aadhaar, PAN, SSN, bank account and IFSC numbers at ingestion, keeping only the last 4 digits.
* **Search and answers:** embed chunks, retrieve the top-k matches, and return a grounded answer with `[1]`, `[2]` citations. If nothing relevant is found, say so rather than guess.
* **Guardrails (basic):** block obvious prompt-injection questions on input; run a masking check on output as a last net.
* **Angular UI (two pages):**
  * **Documents:** list of indexed files with status, and a Rescan button.
  * **Ask:** chat box, answer, and clickable citations.
* **Access:** no login. Everyone with the app can see everything indexed. This is an accepted risk for learning (see section 4).

### Out of Scope (Future Phases)
* Login, per-person access control, and reading the source folder's own permissions (M6).
* Network-drive sync agent (only needed if the app runs in the cloud).
* Google Drive, SharePoint/OneDrive, Dropbox connectors.
* S3 as a document store.
* OCR for scanned PDFs and images. Planned later, and it should run locally (Tesseract, no cloud calls).
* Email ingestion (EML, MSG) and ZIP archives. Not planned for v1.
* HITL approval queue, persona prompts (Dev, Architect, PO, SM), GraphQL API, streaming answers.
* MCP server for Claude/Copilot (M8).
* MS Teams or Slack bot.
* Cloud deployment, CI/CD, multi-tenancy.

## 3. Milestones & Exit Gates
Dates are set when you start. Each milestone has a gate you must pass before the next one starts.

| Phase | Milestone | Learn | Exit gate | Status |
| :--- | :--- | :--- | :--- | :--- |
| **M0** | **Day zero:** decisions confirmed, git repo created, README with limitations, `.env.example`, synthetic test folder (35 mixed files, including fake Aadhaar, SSN, salary and leave files) | Requirements from messy data | Test folder exists (done, `test-corpus/`); decisions in section 7 answered (open) | In Progress |
| **M1** | **Ingestion:** parse each format, catalogue every file, dedupe, skip lock files, exclude sensitive names, redact identifiers, scan modes from `.env` | Real-world file problems, hashing, config | Catalogue report for the test folder; redaction test finds no raw identifiers in stored text | Built and tested: 38 tests pass; CLI output matches the answer key (not committed) |
| **M2** | **Storage and retrieval:** PostgreSQL + pgvector schema, chunking with metadata, embeddings, top-k search | Chunk size, vectors, nearest neighbours | Search returns the right source for 10 known questions | Gate met for top 3 (10/10 at every keyword weight). Top 1 is 7/10 at keyword weights 0 to 0.7 and 6/10 at 1.0, so the keyword blend does not fix top-1. Next step: a better embedder (Titan) or a reranker. Not committed. |
| **M3** | **Answers and API:** FastAPI endpoints (`/documents`, `/rescan`, `/ask`), grounded answers with citations, "not found" response, input and output guardrails | Grounding, citations, guardrail limits | `/ask` returns cited answers; unknown questions get "not found" | Built and tested (78 tests). PydanticAI agent with typed output and citation validator; async `/ask`. Offline stand-in model, no real LLM yet (provider still open in section 7). "Not found" floor 0.15, set from 15 questions, re-check in M5. Not committed. |
| **M4** | **Angular UI:** Documents page and Ask page | Components, services, HttpClient, a dev proxy to the API | Can rescan and ask questions from the browser, with clickable citations | Pending |
| **M5** | **Evaluation and tests:** 20 golden questions with expected sources, pytest for chunking, redaction and API | Measuring quality, separating retrieval from generation failures | Retrieval hit rate recorded; tests pass | Pending |
| **M6** | **MVP review:** write a short demo and a runbook (start, rescan, reset, troubleshoot) | Explaining results to non-engineers | Demo given; runbook written | Pending |
| **M7** | **MCP server:** `search_docs` tool, tested with MCP Inspector, then connected to Claude | The agent integration pattern | Claude answers a question from the folder and cites it | Deferred |
| **Later** | Login and per-person access, network agent, other connectors, OCR, HITL, cloud deployment | Security and operations | Decided after the MVP is reviewed | Deferred |

## 4. Risks & Mitigation
* **Risk 1: Sensitive personal data leaks through answers, citations or the MCP server.**
  * *Mitigation:* Exclude sensitive files by name, redact identifiers at ingestion, and check the test folder's fake sensitive data in answers and logs (M5). Do not put real salary, leave or identity data in the index. This is an accepted learning-project risk, documented in the README.
* **Risk 2: Everyone with the app sees all indexed content.**
  * *Mitigation:* Accepted for the learning project. Stored per-document access fields are a later addition (M6), not in MVP.
* **Risk 3: Scanned PDFs have no text, so they're missing from answers.**
  * *Mitigation:* Mark them `failed: no extractable text` in the catalogue. Add OCR later.
* **Risk 4: Without an LLM, answers are only extracted sentences, which read poorly.**
  * *Mitigation:* Measure answer quality in M5. Decide on an LLM provider (see section 7) before the MCP step.
* **Risk 5: Version confusion (`final_v2_REAL.docx`, duplicate copies).**
  * *Mitigation:* Show the modified date and path in every citation. Dedupe by hash.
* **Risk 6: Locked or very large files on a network drive.**
  * *Mitigation:* Skip lock files, log read errors and continue, and cap file size in config.
* **Risk 7: Scope creep delays the MVP.**
  * *Mitigation:* Freeze section 2 at the M0 gate. Anything new goes to "Later".

## 5. Technical Decisions (proposed)

| Area | Decision | Reason |
| :--- | :--- | :--- |
| Source | One folder from `SOURCE_PATH`, read in place | Matches how files are shared today; no S3 copy |
| Backend | Python 3.12, FastAPI, Pydantic settings | Familiar; the plan's stack |
| Database | PostgreSQL 17 with pgvector | Plan's stack; one database for vectors and metadata |
| Frontend | Angular 21, standalone components, CSS | Scaffold already created; Node 24.14 here does not support Angular's newest CLI |
| Config | `.env` plus `.env.example` | Scan mode, source path, exclusion patterns |
| Auth | None (accepted risk) | Learning project; see risks |

## 6. Day-Zero Checklist
- [ ] Confirm the open decisions in section 7.
- [ ] Create the git repo in `enterprise-rag-v2/` (backend and frontend in one repo).
- [ ] Write `README.md` with the known limitations from section 4.
- [ ] Write `.env.example` with `SOURCE_PATH`, `SCAN_MODE`, `SCAN_INTERVAL_MINUTES`, `SENSITIVE_NAME_PATTERNS`.
- [ ] Create the synthetic test folder. Keep it separate from the real folder.
- [ ] Decide how to run PostgreSQL: start Docker Desktop, or install pgvector on the local PostgreSQL 17.

## 7. Open Decisions
1. **Project name:** keep `projectPedia` as the product name, and rename the folder from `enterprise-rag-v2` to `projectPedia`?
2. **Formats for v1:** decided, option B (see section 2).
3. **Embeddings:** start with a local embedder (no cost, lower quality), or use AWS Titan V2 from the start (cost, needs credentials)?
4. **LLM:** no LLM at first (extractive answers), or Bedrock Nova Lite from M3?
5. **PostgreSQL:** start Docker Desktop, or install pgvector on the local PostgreSQL 17?
6. **Sensitive file patterns:** which names count as sensitive? The proposed list is in section 2.
7. **Real folder:** does the real folder hold sensitive files? If yes, exclude them before the first real scan, or use a copy.
