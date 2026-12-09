# Secure Knowledge Assistant

Answers employee questions from company documents, cites the document and
section behind every answer, shows each team only its own content, and says
"I don't know" when the documents don't contain the answer. It works as an
HTTP API (`POST /ask`) and as an MCP server for Claude.

## Architecture

```mermaid
flowchart TD
    A[Question + X-API-Key] --> K[Look up key -> team]
    K --> R{route}
    R -- unrelated / small talk --> F[refuse]
    R -- company question --> S[retrieve<br/>team-filtered search + rerank]
    S --> G{grade<br/>do passages answer it?}
    G -- yes --> N[answer with citations]
    G -- no, first time --> W[rewrite query once]
    W --> S
    G -- no, after rewrite --> F
    N -- no citation / insufficient --> F
    N --> E[END: answer + citations]
    F --> E2[END: "I don't know"]
```

Pipeline: documents in `data/documents/<team>/` are split by `#`/`##`
section, stored in Chroma with team, version, date and section metadata,
embedded with `all-MiniLM-L6-v2`, and reranked with a cross-encoder
(`ms-marco-MiniLM-L-6-v2`).

| Path | Purpose |
|---|---|
| `app/ingestion` | document loading and section splitting |
| `app/retrieval` | vector store, reranking, team-filtered search |
| `app/agent/graph.py` | LangGraph agent |
| `app/api/ask.py` | `POST /ask` |
| `app/mcp_server/server.py` | MCP tools |
| `app/auth/api_key.py`, `app/audit.py` | API-key auth and audit log |
| `evaluation/` | questions, runner, `REPORT.md` |

## Security rules and where they are enforced

- **Server-side access control.** The team comes only from the API key
  record (`app/auth/api_key.py`). The search filter is applied inside the
  vector database query (`app/retrieval/vector_store.py`), so restricted
  text never reaches the model. No prompt is involved in permissions.
- **Generic "not found".** A restricted document and a missing one return
  the same reply (`Not found.` for MCP, the standard refusal for `/ask`).
- **Audit log.** Every call writes time, team, tool, query and outcome to
  the `audit_logs` table. Raw API keys (only SHA-256 hashes are stored) and
  document content are never logged.
- **Prompt injection.** Prompts tell the model to treat passages as data,
  and an answer without a citation is turned into a refusal.

## Choosing the LLM

The MCP server needs no LLM key: the calling client (Claude, Cursor) writes
the answers. `POST /ask` and the answer evaluation do need one:

- Anthropic (default): set `ANTHROPIC_API_KEY` and `MODEL_NAME`.
- Any OpenAI-compatible API (OpenAI, Groq, Gemini): set `LLM_PROVIDER=openai`,
  `OPENAI_API_KEY`, `MODEL_NAME`, and `OPENAI_BASE_URL` for non-OpenAI
  providers (for example `https://api.groq.com/openai/v1`).

## Run with Docker

```bash
cp .env.example .env        # fill in the LLM settings (see above)
docker compose up --build
docker compose exec api python -m scripts.create_api_key demo-hr hr
```

The container ingests `data/documents` on start. Teams: `hr`, `finance` and
`employee` (every team also sees `employee` documents; an `employee` key sees
only those).

```bash
curl -X POST http://localhost:8000/ask \
  -H "X-API-Key: <key>" -H "Content-Type: application/json" \
  -d '{"question": "How many days of annual leave do I get?"}'
```

Response:

```json
{
  "answer": "Full-time employees receive 24 days of paid annual leave [1].",
  "citations": [{"source": "leave_policy.md", "section": "Annual Leave",
                 "version": "3.1", "date": "2025-01-15"}],
  "outcome": "answered"
}
```

## Chat page

Open <http://localhost:8000/chat>, paste an API key, and ask questions.
Answers show their sources, and refusals are highlighted. The key stays in
the browser tab only and is sent in the `X-API-Key` header.

## Run locally

```bash
python -m venv .venv && .venv\Scripts\activate   # Windows
pip install -r requirements.txt
python -m scripts.ingest
python -m scripts.create_api_key demo-hr hr
uvicorn app.main:app --reload
pytest
```

## MCP server (Claude Desktop)

Tools: `search_knowledge`, `get_document_section`, `list_sources`.

```json
{
  "mcpServers": {
    "secure-knowledge-assistant": {
      "command": "python",
      "args": ["-m", "app.mcp_server.server"],
      "cwd": "<path to this repo>",
      "env": { "SKA_API_KEY": "<key from create_api_key>" }
    }
  }
}
```

The key is read from the environment and re-checked on every call.

## Evaluation

```bash
python -m evaluation.run_eval
```

Writes `evaluation/REPORT.md`: retrieval accuracy, access leaks, and (when
`ANTHROPIC_API_KEY` is set) answer accuracy and refusal accuracy. The
question set is small and written by the project authors, so treat results
as a baseline.

## Limitations

- Sample documents are invented; replace them with real files.
- No tests run against a real Claude model or inside Docker in CI.
- When several versions of a document exist, versions are shown in
  citations but not yet preferred automatically.
- SQLite is used for keys and the audit log; use a server database for
  production.
