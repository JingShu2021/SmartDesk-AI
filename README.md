# SmartDesk AI — IT & HR Help Desk Agent

This project implements a conversational AI assistant called SmartDesk that provides self-service IT and HR support through a Streamlit chat interface. It uses Retrieval-Augmented Generation (RAG) to answer employee questions from an internal knowledge base. When no reliable answer is available, the assistant seamlessly creates a Jira support ticket and allows employees to check the status of their previously submitted tickets—all within the same conversation.

## Capabilities

Three prioritized capabilities:

1. **Knowledge-Base Query (RAG)** — Answer common IT/HR questions from an ingested knowledge base with cited sources and confidence gating.

2. **Ticket Creation** — When the agent cannot answer confidently, verify the employee's identity(self-reported GMAIL email) via OTP, drafts a ticket(LLM-generated summary/description/priority, revisable on request), and submits it to Jira on confirmation, returning the ticket reference.

3. **Ticket Status Check** — Verify the requesting employee by email and return the status of their existing tickets or list their open tickets. One employee can never see another's ticket details.

Supporting behaviors: graceful handling of greetings/small talk and messages that bundle multiple unrelated topics, a semantic cache for repeated/near-duplicate questions, cross-session memory scoped to the verified email, and an append-only audit log of every KB answer, ticket creation, and status lookup.

## Stack

| Layer             | Choice                                                                                                                                                                                                                                   |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Language          | Python 3.11+                                                                                                                                                                                                                             |
| UI                | Streamlit (`app.py`) — responsive by default, no custom CSS                                                                                                                                                                              |
| Orchestration     | LangGraph — router + specialized nodes graph, `interrupt()`/`Command(resume=...)` for the two human-in-the-loop checkpoints (OTP identity confirmation, ticket-creation confirmation), `SqliteSaver` for checkpointed state across turns |
| LLM + embeddings  | OpenAI, via `langchain-openai` (chat completions for routing/RAG generation/ticket drafting/reranking; `text-embedding-3-small` for retrieval)                                                                                           |
| Retrieval         | Hybrid — dense/semantic search (ChromaDB) + sparse/keyword search (SQLite FTS5/BM25), merged by Reciprocal Rank Fusion, then reranked by an LLM call over the fused candidates                                                           |
| Vector store      | ChromaDB, via `langchain-chroma` — one collection for the KB, one for the semantic answer cache                                                                                                                                          |
| Ticketing         | Jira Cloud REST API v3, via `atlassian-python-api` — scoped service-account credentials, least-privilege (Create/Browse/Edit on one project only)                                                                                        |
| Local storage     | SQLite — audit log, OTP codes, cross-session memory summaries, LangGraph checkpoints, KB keyword-search index (FTS5)                                                                                                                     |
| Validation/config | `pydantic` + `pydantic-settings`, `python-dotenv` (all config from environment)                                                                                                                                                          |
| Evaluation        | `ragas` — offline RAGAS metrics (faithfulness, relevancy, context precision/recall) against a curated Q&A test set; never run on the live request path                                                                                   |
| Testing           | `pytest` — unit + integration tests, fully mocked (no live credentials needed)                                                                                                                                                           |

## Architecture

### System Architecture

```text
┌───────────────────────────────────────────────────────────────────┐
│ Streamlit UI (app.py)                                              │
│  Chat UI — session state: employee_email, verified, messages,      │
│  thread_id                                                         │
└───────────────────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────────────────┐
│ LangGraph (src/graph/)                                             │
│  • router node          — classifies intent + category             │
│  • kb_query node         — IT/HR agent                              │
│  • identity_gate node    — OTP interrupt()                          │
│  • ticket_creation node  — confirm interrupt()                      │
│  • ticket_status node                                               │
│  • SqliteSaver           — checkpoint state                         │
└───────────────────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────────────────┐
│ Service Layer (src/)                                               │
│  • rag/       — retriever (hybrid + rerank), cache, ingest          │
│  • identity/  — verification, OTP store                             │
│  • tickets/   — jira_client, service                                │
│  • memory/    — cross-session summaries                             │
│  • audit/     — append-only log                                     │
└───────────────────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────────────────┐
│ External Services                                                  │
│  • OpenAI  — chat + embeddings + rerank                             │
│  • Jira    — scoped service account                                 │
│  • SMTP    — OTP delivery                                           │
│  • Chroma  — KB + semantic cache vectors                            │
│  • SQLite  — audit log, OTP codes, memory, checkpoints,              │
│              KB keyword index                                        │
└───────────────────────────────────────────────────────────────────┘

Connections:
  Chat UI  <-->  router                              (every turn)
  router    -->  kb_query
  router     -->  identity_gate
  kb_query    -->  identity_gate                      [low confidence]
  identity_gate -->  ticket_creation
  identity_gate  -->  ticket_status
  router  -.->  SqliteSaver                (state persists across turns)

  kb_query        -->  rag/
  identity_gate     -->  identity/
  ticket_creation     -->  tickets/
  ticket_status         -->  tickets/
  kb_query, ticket_creation        -->  memory/
  kb_query, ticket_creation, ticket_status  -->  audit/

  rag/       -->  OpenAI, Chroma, SQLite
  identity/   -->  SMTP, SQLite
  tickets/     -->  Jira
  memory/       -->  SQLite
  audit/         -->  SQLite
  SqliteSaver      -->  SQLite
```

The retrieval pipeline itself (`retrieve_chunks` in `src/rag/retriever.py`): dense semantic search (Chroma) and sparse keyword search (SQLite FTS5/BM25,
`src/rag/keyword_search.py`) run independently, get merged by Reciprocal Rank Fusion (rank position, not raw score — cosine similarity and BM25 aren't on a comparable scale), and the fused candidate pool is reranked by an LLM call (`src/rag/rerank.py`) that scores the actual query against each candidate jointly — more precise than either retrieval signal alone, since neither one actually looks at the query and a candidate together. Reranking is an enhancement, not a hard dependency: a failure there degrades to the
RRF-fused order rather than losing retrieval entirely.

### Graph Structure

The LangGraph definition (`src/graph/graph.py`) itself — five nodes plus the shared `END`
sentinel, with each conditional edge labeled by the routing function that decides it:

```text
START
  └─→ router  (classifies intent + category)
        │
        ├─→ [llm_unavailable]          → END  (NFR-006/007 fallback)
        ├─→ [spans_multiple_topics]    → END  (ask to split, no auto-classify)
        ├─→ [intent: off_topic]        → END  (LLM-generated reply, no KB citation)
        │
        ├─→ [intent: kb_query] → kb_query  (IT/HR knowledge-base agent)
        │         │
        │         ├─→ [confident]      → END
        │         └─→ [not confident]  → identity_gate
        │                                 (hand off; intent -> ticket_creation)
        │
        ├─→ [intent: ticket_creation]  → identity_gate
        └─→ [intent: ticket_status]    → identity_gate

identity_gate  (OTP email verification)
        │
        ├─→ [verified + intent: ticket_creation]
        │      → ticket_creation  (gather + confirm + submit Jira ticket) → END
        │
        ├─→ [verified + intent: ticket_status]
        │      → ticket_status    (look up / list employee's tickets)    → END
        │
        └─→ [not verified] → END  (paused on interrupt, or gave up)
```

### Data Flow

```text
Actors: Employee, Streamlit UI, router node, kb_query node,
        identity_gate node, ticket_creation node, Jira, OpenAI

 1. Employee            → UI               : types a question
 2. UI                  → router           : invoke graph (thread_id)
 3. router              → OpenAI           : classify intent + category
 4. OpenAI               → router          : {intent, category}

 ── If confident KB answer ──────────────────────────────────────────
 5. router              → kb_query         : kb_query
 6. kb_query            → OpenAI           : embed + retrieve + generate
 7. OpenAI               → kb_query        : grounded answer (confident=true)
 8. kb_query             → UI              : answer + source citation
 9. UI                    → Employee       : display answer

 ── Else: can't answer confidently ───────────────────────────────────
 5. router              → kb_query         : kb_query
 6. kb_query            → OpenAI           : embed + retrieve + generate
 7. OpenAI               → kb_query        : confident=false
 8. kb_query             → identity_gate   : hand off (same turn)
 9. identity_gate         → UI             : interrupt() — "what's your email?"
10. UI                     → Employee      : prompt for email
11. Employee            → UI               : email
12. UI                  → identity_gate    : Command(resume=email) — sends OTP
13. identity_gate         → UI             : interrupt() — "what's the code?"
14. UI                     → Employee      : prompt for OTP
15. Employee            → UI               : code
16. UI                  → identity_gate    : Command(resume=code) — verified
17. identity_gate       → ticket_creation  : proceed
18. ticket_creation       → UI             : interrupt() — confirm summary
19. UI                     → Employee      : show draft, ask to confirm
20. Employee            → UI               : "go ahead"
21. UI                  → ticket_creation  : Command(resume="go ahead")
22. ticket_creation     → Jira             : create issue (scoped service account)
23. Jira                 → ticket_creation : ticket key
24. ticket_creation       → UI             : "Created HELPDESK-123"
25. UI                     → Employee      : display ticket reference
```

## Project Layout

```text
app.py                     # Streamlit entrypoint: chat UI, session state, interrupt()/resume loop

src/
├── config.py               # Settings (pydantic-settings) — all config read from environment
├── db.py                   # SQLite connection/schema helper (audit log, OTP codes, memory)
├── llm_utils.py             # invoke_with_retry / LLMUnavailableError — shared NFR-006/007 retry logic
├── graph/
│   ├── graph.py             # LangGraph definition: router -> kb_query / identity_gate -> ticket nodes
│   ├── nodes.py              # Node implementations (router, kb_query, identity_gate, ticket_*)
│   ├── state.py               # GraphState TypedDict schema
│   └── checkpointer.py         # SqliteSaver wiring, shares the SQLite store
├── rag/
│   ├── vectorstore.py       # Chroma client/collection setup (KB store + semantic cache store)
│   ├── keyword_search.py     # SQLite FTS5/BM25 keyword search — sparse half of hybrid retrieval
│   ├── rerank.py               # LLM-based reranking of the fused hybrid candidate pool
│   ├── retriever.py             # Hybrid retrieval (dense + sparse + RRF + rerank) + confidence gate
│   ├── cache.py                   # Semantic answer cache read/write
│   └── ingest.py                    # KB ingestion/chunking/embedding CLI — indexes into Chroma + FTS5
├── identity/
│   ├── verification.py      # Email format/domain validation, OTP send/confirm
│   └── store.py               # SQLite-backed OTP issue/check/rate-limit
├── tickets/
│   ├── jira_client.py       # Jira REST v3 wrapper: create/get/list issues
│   └── service.py             # Draft generation (LLM), confirmation, submission, status lookup
├── memory/
│   └── store.py               # Cross-session memory summaries keyed by verified email
├── audit/
│   └── logger.py               # Append-only audit log writer
└── models/
    └── schemas.py               # Shared Pydantic models (audit action enum, etc.)

kb_source_docs/            # Knowledge-base source documents, ingested by src/rag/ingest.py
├── it/                      # IT articles (8 guides)
└── hr/                      # HR articles (9 guides)

tests/
├── unit/                    # Per-module unit tests
├── integration/               # End-to-end user-story flows (mocked Jira/OpenAI/SMTP)
└── eval/                      # RAGAS offline evaluation script + curated Q&A test sets

specs/001-it-hr-helpdesk/  # Full spec-kit artifacts: spec, plan, research, data model, contracts
```

## Prerequisites

- Python 3.11+
- An OpenAI API key (`OPENAI_API_KEY`) — chat completions + embeddings
- A Jira Cloud site with a dedicated service-account API token (`JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY`), scoped to one project (Create/Browse/Edit only — least-privilege)
- SMTP credentials for sending OTP codes (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_ADDRESS`) — in dev mode (`SMTP_HOST` is unset) OTPs can print to console

## Getting Started

### 1. Install

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env           # then fill in the values below
```

All configuration is read from the environment (`src/config.py`) — nothing is hardcoded. See `.env.example` for the full list with inline comments;
Summary:

| Variable                                                                    | Purpose                                                                                                 |
| --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `OPENAI_API_KEY`                                                            | Chat + embeddings (RAG generation, router classification, semantic cache)                               |
| `ORG_EMAIL_DOMAIN`                                                          | Domain employee emails must match during identity verification                                          |
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY`         | Scoped Jira service-account credentials (least-privilege — Create/Browse/Edit on one project only)      |
| `JIRA_REQUESTER_EMAIL_FIELD`                                                | Jira custom field id storing the OTP-verified requester email (employees don't have real Jira accounts) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_ADDRESS` | OTP code delivery. If `SMTP_HOST` is unset, codes print to the console instead (dev mode)               |
| `CHROMA_PERSIST_DIR`                                                        | Local path for the KB + semantic-cache vector store                                                     |
| `SQLITE_DB_PATH`                                                            | Local path for the audit log, OTP codes, memory summaries, and LangGraph checkpoints                    |

### 3. Build the knowledge base

```bash
python -m src.rag.ingest --source ./kb_source_docs/it --category IT
python -m src.rag.ingest --source ./kb_source_docs/hr --category HR
```

Re-run the relevant command whenever you add or edit files under `kb_source_docs/` — ingestion
isn't automatic. Add `--clear-existing` if you've **deleted** a source file or **significantly
shrunk** one (fewer chunks than before); otherwise the old chunks just get upserted in place and
edits are picked up fine without the flag:

```bash
python -m src.rag.ingest --source ./kb_source_docs/it --category IT --clear-existing
```

### 4. Run

**Development**:

```bash
streamlit run app.py
```

Opens a chat UI at `http://localhost:8501`, usable at both desktop and mobile widths.

**Production**: run the same command behind a process manager / container of your choice
(e.g. `streamlit run app.py --server.port 8501 --server.headless true`), with the
environment variables above supplied via your deployment platform's secret store rather
than a checked-in `.env` file.

## Tests

### Validation Scenarios

- **Knowledge-Base Query (User Story 1)**

1. Ask a question covered by the ingested KB (e.g. "How do I reset my VPN password?").
2. **Expected**: a direct answer appears with a cited source article, no ticket is created, no
   identity verification is requested.

Example:
**-> You**: How do I reset my VPN password?
**-> SmartDesk AI**: To reset your VPN password, you need to follow the steps for resetting your password if you're locked out. Go to myaccount.siliconvalleytech.co/reset, enter your company email address, choose your verification method (SMS, backup email, or MFA authenticator app), and follow the prompts to set a new password. Make sure to log in with your new password afterward, and if your device was using cached credentials, you may need to re-enter the new password there separately.

Source: Account Management & Password Reset Guide

- **Ticket Creation Fallback (User Story 2)**

1. Ask a question outside the KB's coverage (e.g. a made-up, highly specific hardware issue).
2. **Expected**: the agent states it cannot answer confidently and offers to create a ticket.
3. Provide an email when prompted; confirm the OTP code.
4. Confirm the summarized ticket details when asked.
5. **Expected**: a Jira ticket is created in the configured project, and the agent returns its key
   (e.g. `HELPDESK-123`).
6. Verify in Jira that `Requester Email` custom field matches the email used.

Example:
**-> You**: What happens if I lose a receipt for a business expense — can I still be reimbursed?
**-> SmartDesk AI**: Our knowledge base states that expense claims must be submitted with itemized receipts. If you lose a receipt, it appears that you would not be able to submit a proper expense report for reimbursement. Unfortunately, there is no information available on what to do in the case of a lost receipt, so you may need to contact the IT Service Desk for further assistance. I can create a support ticket for you instead — let's get that started. To continue, what's your work email address?
**-> You**: example@gmail.com
**-> SmartDesk AI**: I've sent a verification code to example@gmail.com. What's the code?
**-> You**: 123123
**-> SmartDesk AI**: Thanks, you're verified for this conversation.

Here's what I'll submit:

Category: HR
Summary: Inquiry about reimbursement process for lost business expense receipts
Description: An employee is seeking clarification on the reimbursement process for business expenses in the event that a receipt is lost. They would like to know if it is still possible to receive reimbursement without the original receipt.
Priority: Medium
Shall I go ahead and create this ticket?
**-> You**: Yes
**-> SmartDesk AI**: Done — I've created ticket SMARTDESK-1. You can ask me for its status any time.

- **Ticket Status Check (User Story 3)**

1. In a **new** conversation, ask "what's the status of ticket SMARTDESK-123?"
2. **Expected**: agent requests email verification again before disclosing anything.
3. After verifying with the **same** email used to create the ticket: agent returns the current
   Jira status.
4. Repeat verification with a **different** email and ask for the same ticket key.
5. **Expected**: agent responds as if the ticket does not exist — no status is disclosed.

Example:
**-> You**: What's the status of ticket SMARTDESK-1?
**-> SmartDesk AI**: SMARTDESK-1 (Inquiry about reimbursement process for lost business expense receipts): Open, last updated 2026-07-20T20:14:39.625-0700.

- **Identity Edge Cases**

1. Submit a malformed or non-organisational email → agent rejects and re-prompts.
2. Let an OTP code sit unused past 10 minutes, then submit it → agent reports it expired and offers a new code.

Example:
**-> You**: What is the process for requesting a new virtual server or cloud resource for a team project?
**-> SmartDesk AI**: The knowledge base does not provide specific information on the process for requesting a new virtual server or cloud resource for a team project. You may need to check with the IT Service Desk directly or refer to other relevant guides for that information. I can create a support ticket for you instead — let's get that started. To continue, what's your work email address?
**-> You**: example@hotmail.com
**-> SmartDesk AI**: Please use your @gmail.com organisation email.

- **Off-topic Handling**

1. Send a greeting or small talk message (e.g. "how are you doing", "hello", "thanks!") as the
   **first** message of a new conversation.
2. **Expected**: the agent replies naturally to what was actually said (e.g. genuinely answering
   "how are you doing," or acknowledging "thanks") and gently notes it's here for IT/HR questions —
   no KB source citation is shown, no ticket is created, and no identity verification is requested.
3. Send a clearly unrelated, non-IT/HR message (e.g. "what's the weather like today?").
4. **Expected**: same graceful off-topic handling as step 2 — the conversation is not interrupted or
   derailed.
5. Immediately follow up with a real IT or HR question in the same conversation.
6. **Expected**: the agent answers (or falls back to ticket creation) normally, exactly as in
   Scenario 1/2 — the earlier off-topic exchange left no side effects on routing.
7. Send a single message that bundles two distinct, unrelated questions (e.g. an IT question about
   VPN access **and** an unrelated HR question about parental leave in the same message).
8. **Expected**: the agent asks you to send them one at a time rather than silently answering only
   one or creating a single ticket under the wrong category.

Example:
**-> You**: What's the weather like today?
**-> SmartDesk AI**: I'm doing well, thank you! If you have any IT or HR questions, feel free to ask.

### Offline Validation

```bash
pytest                                  # unit + integration tests (all mocked, no live creds needed)
python -m tests.eval.run_eval           # offline RAGAS evaluation — needs a real OPENAI_API_KEY and an ingested KB
```

**Expected outcome**: a report of answer correctness, retrieval accuracy, latency, and hallucination rate against the test sets.
