# Blend Project Audit Report

**Project:** C:\Users\rkpea\Downloads\Blend_Reconstructed_Starter\Blend_Reconstructed
**Audit Date:** 2026-12-26
**Purpose:** Read-only audit before converting to fully local AI assistant

---

## A. CURRENT ARCHITECTURE

### Streamlit Application Flow

The app (`app.py`) is a Streamlit web application running on `localhost:8501`. The architecture follows a traditional RAG (Retrieval-Augmented Generation) pattern:

1. **Authentication**: User signs in or registers (via `auth.py`). Once authenticated, the sidebar shows the user's name and email.

2. **Document Loading**: 
   - HTML files placed in the `knowledge_base` folder are loaded via `load_html_documents()` (`retriever.py`)
   - BeautifulSoup strips script/style/nav/footer/header tags
   - Code blocks (`<pre>`) and inline code (`<code>`) are preserved specially
   - Text is cleaned and split into chunks (~220 words each) respecting paragraph boundaries
   - Cached via `@st.cache_data`

3. **Retrieval**:
   - `retrieve()` (`retriever.py`) performs keyword-based search
   - Query terms are extracted (lowercased, alphanumeric, removing stop words)
   - Scoring based on word overlap frequency, with a +5 bonus if query mentions "example/code/[code example]" and the document contains it
   - Top-3 results returned

4. **Answer Generation**:
   - Retrieval results are formatted into a `context_block`
   - Conversation history from `st.session_state.messages` is included
   - A system prompt instructs the model to use documentation as reference material
   - **Critical**: The app sends a POST request to an external AI gateway at `http://127.0.0.1:31415/v1/messages`
   - The model used is `nemotron-3.5-lightning-30b-a3b` (configured via `FREE_LLM_MODEL` env var)
   - Response is displayed in chat interface with source document tag

5. **Session State**:
   - `blend_user`: authenticated user dict (set after login)
   - `messages`: list of `{"role": "user"|"assistant", "content": str, "source": str|None}`
   - Chat history is **not persisted to database** — only exists in memory for the current session

### Authentication & SQLite Storage

- `auth.py` handles user registration and login
- Passwords are hashed with PBKDF2-HMAC-SHA256 (600,000 iterations)
- User data stored in SQLite at `blend_users.db`
- `database.py` provides `get_connection()` and `initialize_database()`
- Tables: `users` (id, full_name, email, password_hash, created_at)

### Current Limitations (from README)

- The knowledge base is **shared application content**, not private user storage
- Chat history is lost on logout/login (only in session state)
- The MiniGPT model in `model.py` requires a trained checkpoint (`best.pt`) not included in the project
- The app "currently returns retrieved passages" and does not claim to reproduce trained model answers

---

## B. API DEPENDENCIES

### External AI API Calls

**File responsible:** `app.py`, lines 509-553 (the AI gateway call section)

**Exact call pattern:**
```python
response = requests.post(
    f"{FREE_LLM_BASE}/v1/messages",       # http://127.0.0.1:31415/v1/messages
    headers={
        "x-api-key": FREE_LLM_API_KEY.strip(),
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json"
    },
    json=payload,
    timeout=FREE_LLM_TIMEOUT
)
```

**Payload sent:**
```json
{
  "model": "nemotron-3.5-lightning-30b-a3b",
  "system": "<system_instruction>",
  "messages": [{"role": "user", "content": "DOCUMENTATION CONTEXT: ... USER QUESTION: ..."}],
  "max_tokens": 1024,
  "temperature": 0.7
}
```

### Local Gateway Usage

- **Base URL**: `http://127.0.0.1:31415` (configured via `FREE_LLM_BASE` env var, default)
- **Purpose**: Acts as a proxy/mediator to the actual model inference
- **Authentication**: `FREE_LLM_API_KEY` or `ANTHROPIC_AUTH_TOKEN` env var (sent as `x-api-key` header)
- **Current state**: The gateway at port 31415 is running locally, but it appears to forward to an external service or provide the Nemotron model as a service

### Files Involved in API Calls

| File | Role |
|------|------|
| `app.py` | Constructs payload, sends request, handles response/errors |
| `auth.py` | Provides `FREE_LLM_API_KEY` from env |
| `requirements.txt` | `requests` for HTTP calls |

### How to Avoid Sending Documents Outside the Computer

Currently, the entire `context_block` (retrieved passages) and the user's question are sent to the gateway. The gateway may or may not keep this data. For fully local operation, this payload must be processed by a local model runtime instead of an external service.

---

## C. LOCAL AI MIGRATION

### Replacing External Inference with Local Model Runtime

The current architecture sends the `context_block` + conversation history to `http://127.0.0.1:31415/v1/messages`. To make this fully local:

1. **Remove the HTTP gateway dependency** — replace the `requests.post()` call with local model inference
2. **Use the MiniGPT architecture** (`model.py`) or a compatible local model
3. **Process the context block** as part of the input prompt to the local model

### Ollama & llama.cpp Evaluation for This Hardware

**Hardware:** HP 255 G10, AMD Athlon Silver 7120U (2 cores), 8 GB RAM, integrated AMD Radeon graphics

| Approach | Suitability | RAM Estimate | Performance |
|----------|------------|--------------|-------------|
| **MiniGPT (local)** | Low — architecture exists but no trained checkpoint; 256 vocab, small model; would need training | ~1-2 GB | Very slow on CPU (2-core Athlon) |
| **Ollama + Llama 3.2 1B** | **Good** — fits in 8 GB RAM | ~1.5 GB | ~5-10 tokens/sec on CPU |
| **Ollama + Llama 3.2 3B** | Moderate — marginal fit | ~2 GB | ~2-5 tokens/sec on CPU |
| **Ollama + Llama 3.1 8B** | Poor — unlikely to work well | ~5 GB | ~0.5-1 token/sec on CPU; may swap |
| **llama.cpp with quantized models** | **Best option** — GGUF quantisation control | Variable | See below |

### Recommended Quantized Models (GGUF format)

For 8 GB RAM with integrated graphics, the following are realistic:

| Model | GGUF Size (quantized) | Expected Performance |
|-------|----------------------|----------------------|
| Llama 3.2 1B Instruct | 8-bit Q8_0 | ~8-12 tokens/sec CPU |
| Llama 3.2 3B Instruct | 4-bit Q4_K_M | ~3-6 tokens/sec CPU |
| Phi-3.5-mini-4k-instruct | 4-bit Q4_K_M | ~5-8 tokens/sec CPU |
| Nemotron mini (if available) | 4-bit Q4_K_M | ~3-5 tokens/sec CPU |

**Q3 or Q4 quantisation** is recommended for 8 GB RAM — balances quality and memory footprint.

### How to Avoid Sending Documents Outside the Computer

1. **Run model locally** via Ollama or llama.cpp — no network I/O for inference
2. **Keep context local** — the `context_block` never leaves the machine
3. **Use embeddings locally** — sentence-transformers or similar for retrieval (would need to add a vector store like Chroma/Qdrant)
4. **Process documents on device** — no cloud parsing, no external API calls

### Suggested Local Stack

```
Streamlit UI (app.py)
    → Retriever (retriever.py with optional embedding upgrade)
    → Local LLM via Ollama/llama.cpp (replace gateway HTTP call)
    → Tokenizer (tokenizer.py or model's native tokenization)
```

---

## D. MISSING FEATURES

| Feature | Status | Notes |
|---------|--------|-------|
| **Private document storage per account** | ❌ Not implemented | Knowledge base is shared across all users; `KNOWLEDGE_DIR` is a single path |
| **Persistent conversation history per account** | ❌ Not implemented | History only in `st.session_state`; lost on logout |
| **Document upload and deletion** | ⚠️ Partial | Only admin/ops can add HTML files via filesystem; no UI for user upload or deletion |
| **Reliable source citations** | ⚠️ Basic | Source doc name is displayed, but no granular citation tracking within answers |
| **Prevention of hidden reasoning appearing in answers** | ⚠️ Partial | System prompt says "Never reveal private internal reasoning" but gateway may still include intermediate steps |
| **Offline operation** | ❌ Not possible | Requires gateway at `127.0.0.1:31415`; if gateway is down, only fallback passages are shown |
| **User-specific workspaces** | ❌ Not implemented | No per-user document directories or isolation |
| **Document metadata/tagging** | ❌ Not implemented | All documents treated equally; no categories, tags, or ratings |

---

## E. DEVELOPMENT PLAN

### Phase 1: Reliable Local Inference (Priority 1)
**Goal:** Replace external gateway with local model runtime.

**Files to modify:**
- `app.py` — replace the `requests.post()` block (lines 459-605) with local inference
- Add `ollama` or `llama_cpp` Python dependency
- Initialize model connection (e.g., `ollama.chat()` or llama.cpp server)

**Tasks:**
1. Set up Ollama with a quantized model (Llama 3.2 1B or Phi-3.5-mini)
2. Modify the AI call section to use `ollama.chat()` instead of `requests.post()`
3. Ensure the `context_block` + prompt is formatted for the local model's API
4. Test that responses generate correctly with local context

**Risk:** Model may not handle the same prompt format as the gateway; may need prompt engineering.

---

### Phase 2: Existing Authentication Preservation (Priority 2)
**Goal:** Keep the existing auth system working without changes.

**Files:** `auth.py`, `database.py` — no changes needed; they work correctly.

**Tasks:**
1. Verify `blend_users.db` functions properly
2. Ensure login/logout flow works end-to-end
3. No code changes required — preserve as-is

---

### Phase 3: Private User Workspaces (Priority 3)
**Goal:** Each user has their own document directory.

**Files to modify:**
- `app.py` — replace `KNOWLEDGE_DIR` with per-user path (e.g., `knowledge_base/{user_id}/`)
- `retriever.py` — update `load_html_documents()` to accept a path parameter
- Database schema update to store per-user knowledge base paths

**Tasks:**
1. Add `knowledge_base_path` column to users table (or separate tracking)
2. On login, create `knowledge_base/{user_id}/` directory
3. Sidebar shows user-specific knowledge base folder
4. `Reload documents` only loads user's own docs

**Risk:** Shared codebase changes affect all users; need careful testing.

---

### Phase 4: Better Document Retrieval and Answer Quality (Priority 4)
**Goal:** Improve relevance and citation reliability.

**Files to modify:**
- `retriever.py` — upgrade from keyword overlap to embeddings
- `app.py` — add citation tracking, possibly inline referencing

**Tasks:**
1. Add a lightweight vector store (e.g., ChromaDB, FAISS, or sentence-transformers)
2. Index document chunks with embeddings
3. Retrieve by semantic similarity + keyword boost
4. Add source passage IDs to answer display
5. Possibly add "as cited in" tags

**Alternative (lower effort):** Improve keyword retriever — add bigrams, TF-IDF weighting, or query expansion.

---

### Phase 5: Persistent Chat History (Priority 5)
**Goal:** Chat history survives logout/login.

**Files to modify:**
- `database.py` — add `conversations` table
- `app.py` — save/load messages on login/logout

**Tasks:**
1. Create `conversations` table: (id, user_id, title, created_at)
2. Create `messages` table: (id, conversation_id, role, content, source)
3. On login, load user's conversation list; on select, load messages
4. On logout, save current messages to new conversation
5. Sidebar has "Conversations" selector

---

### Phase 6: Deployment and Packaging (Priority 6)
**Goal:** Package as a runnable, shareable local application.

**Tasks:**
1. Create a `setup.py` or `pyproject.toml` for pip install
2. Add a `start.bat`/`.sh` launcher script
3. Freeze requirements with exact versions
4. Test on the target hardware (Athlon Silver 7120U, 8 GB RAM)
5. Document offline setup steps (Ollama install, model download)

---

## SUMMARY OF FINDINGS

| Area | Status |
|------|--------|
| **Current architecture** | Streamlit + SQLite + keyword retrieval + external gateway LLM |
| **API dependencies** | External gateway at 127.0.0.1:31415; calls via `requests.post()` to `/v1/messages` |
| **Local migration path** | Replace gateway call with Ollama/llama.cpp; MiniGPT architecture exists but lacks checkpoint |
| **Missing features** | Private workspaces, persistent history, document upload/delete, reliable citations, offline operation |
| **Risks** | Gateway dependency; shared knowledge base; no per-user isolation; model checkpoint not included |
| **Hardware constraints** | 8 GB RAM, 2-core CPU — requires quantized models (Q4_K_M or lower) |

## RECOMMENDED ARCHITECTURE

```
┌─────────────────────────────────────────────────────────────┐
│                      STREAMLIT UI                            │
│  (app.py)                                                     │
│  • Auth (auth.py)                                             │
│  • Sidebar: user workspace, knowledge base, chat history      │
│  • Chat input/output                                          │
└───────────────────────┬───────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                     LOCAL RUNTIME                            │
│  • Ollama or llama.cpp                                        │
│  • Quantized model (Llama 3.2 1B / Phi-3.5-mini)              │
│  • No external network calls during inference                 │
└───────────────────────┬───────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                    RETRIEVAL LAYER                            │
│  • Current: keyword overlap (retriever.py)                   │
│  • Enhanced: embeddings + keyword hybrid                     │
│  • Vector store: ChromaDB or FAISS (lightweight)             │
└───────────────────────┬───────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                    KNOWLEDGE BASE                             │
│  • Per-user directories: knowledge_base/{user_id}/           │
│  • HTML files parsed by retriever                             │
│  • No shared cross-user content                               │
└─────────────────────────────────────────────────────────────┘
```

## FILES THAT WOULD NEED CHANGES

| Priority | File | Changes Needed |
|----------|------|----------------|
| 1 | `app.py` | Replace gateway HTTP call with local inference; add per-user workspace paths |
| 1 | ` Ollama/llama.cpp integration` | New dependency; model initialization |
| 3 | `retriever.py` | Add embedding-based retrieval (optional) |
| 3 | `database.py` | Add conversation history tables; user workspace tracking |
| 3 | `auth.py` | May need minor updates for user_id tracking |
| 4-6 | `knowledge_base` folder | Per-user subdirectories |

## TESTING STRATEGY

### Unit Tests
- `test_auth.py` — test `hash_password`, `verify_password`, `register_user`, `authenticate_user`
- `test_retriever.py` — test `load_html_documents` with various HTML; test `retrieve` with known queries
- `test_database.py` — test SQLite connection, table creation, user CRUD

### Integration Tests
- End-to-end: login → add doc → query → verify answer references correct source
- Offline mode: gateway unavailable → fallback to documentation-only display
- Login/logout: verify chat history persistence (Phase 5)

### Hardware Performance Tests
- Bench model inference on Athlon Silver 7120U (8 GB RAM)
- Measure tokens/sec for various quantized models
- Record RAM usage at inference time

### Acceptance Criteria
1. Local model generates valid responses using documentation context
2. User can login/register with working authentication
3. Each user sees only their own documents
4. Chat history persists across sessions
5. System runs offline (no network required after initial setup)