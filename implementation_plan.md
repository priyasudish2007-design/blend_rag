# Blend Offline/Online Answer Mode — Implementation Plan

## Overview

Add an explicit offline/online branch in `app.py`'s answer-generation section. The single source of external dependency is the `requests.post()` gateway call at `app.py:517`. The plan adds a control-flow branch that:

- **Offline mode**: Skips `requests.post()` entirely, uses retrieved `context_block` as evidence, labels it clearly
- **Online mode**: Preserves existing Anthropic-compatible gateway integration
- **Fallback**: If online mode hits timeout/connection error → fall back to offline behavior
- **Empty results**: Handled correctly in both modes
- **No duplicate assistant messages**: Ensured by consolidated save/display logic

## Precise Control-Flow Boundaries

The answer-generation section runs from `app.py:389` to `app.py:628`. The key boundaries are:

| Boundary | Current Behavior | Proposed Change |
|----------|-----------------|-----------------|
| `app.py:409-410` | `answer = None`; `source = None` | Unchanged |
| `app.py:412-419` | If `not matches`: show "I couldn't find a matching passage..." | Unchanged — this is a valid pre-gateway state |
| `app.py:421-605` | If matches exist: build context + gateway call + error handling | **Split into offline branch + online branch** |
| `app.py:511-515` | `if not FREE_LLM_API_KEY.strip(): raise RuntimeError(...)` | **Change**: If no API key → go offline (set a flag) |
| `app.py:517-522` | `response = requests.post(...)` | **Offline branch**: Skip entirely; **Online branch**: Execute as-is |
| `app.py:559-605` | Four exception handlers (Timeout, ConnectionError, HTTPError, Exception) | **Consolidate**: Timeout/ConnectionError → fall back to context_block (offline behavior) |
| `app.py:611-615` | `st.session_state.messages.append({...})` | **Consolidated**: Single append after both branches complete |
| `app.py:617-628` | Display assistant response with source tag | **Unified**: Both branches produce `answer` + `source` in compatible format |

## Implementation Sequence

### Step 1 — Check online/online status (new code at `app.py:409-410` area)

After `answer = None` and `source = None` (line 409-410), add:

```python
# --------------------------------------------------
# Online/offline branch determination
# --------------------------------------------------

# Offline if no API key configured; otherwise attempt online
go_online = bool(FREE_LLM_API_KEY.strip())
```

### Step 2 — Split the `if not matches` / `else` branch

**If `not matches` (line 412-419): unchanged** — still shows "I couldn't find a matching passage..."

**If matches exist (the `else` branch at line 421)**: wrap in online/offline check. Proposed structure:

```python
else:
    source = matches[0]["source"]

    # Build document context (shared by both branches)
    context_parts = []
    for index, match in enumerate(matches, 1):
        context_parts.append(
            f"[Document {index}: {match['source']}]\n"
            f"{match['text']}"
        )
    context_block = "\n\n".join(context_parts)

    # --------------------------------------------------
    # Offline branch: use documentation as evidence
    # --------------------------------------------------
    if not go_online:
        answer = (
            "[Offline mode — retrieved documentation]\n\n"
            f"{context_block}"
        )
        # No gateway call; answer is the raw retrieved passages

    # --------------------------------------------------
    # Online branch: Anthropic-compatible gateway call
    # --------------------------------------------------
    else:
        # Existing headers construction (lines 459-463)
        headers = {
            "x-api-key": FREE_LLM_API_KEY.strip(),
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json"
        }

        # Existing messages construction (lines 465-477)
        prior_turns = []
        for msg in st.session_state.messages[:-1]:
            if msg["role"] in ("user", "assistant"):
                prior_turns.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })

        messages = list(prior_turns)
        current_user_content = (
            f"DOCUMENTATION CONTEXT:\n\n"
            f"{context_block}\n\n"
            "USER QUESTION:\n"
            f"{prompt}"
        )
        messages.append({
            "role": "user",
            "content": current_user_content
        })

        system_instruction = (
            "You are Blend, a helpful local knowledge-base assistant. ..."
        )  # lines 479-495, unchanged

        payload = {
            "model": FREE_LLM_MODEL,
            "system": system_instruction,
            "messages": messages,
            "max_tokens": FREE_LLM_MAX_TOKENS,
            "temperature": FREE_LLM_TEMPERATURE
        }

        # --------------------------------------------------
        # Online gateway call with fallback
        # --------------------------------------------------
        try:
            response = requests.post(
                f"{FREE_LLM_BASE}/v1/messages",
                headers=headers,
                json=payload,
                timeout=FREE_LLM_TIMEOUT
            )
            response.raise_for_status()

            data = response.json()

            if (
                not isinstance(data, dict)
                or not isinstance(data.get("content"), list)
            ):
                raise ValueError("Malformed response from gateway.")

            text_blocks = [
                block.get("text", "")
                for block in data["content"]
                if (
                    isinstance(block, dict)
                    and block.get("type") == "text"
                    and block.get("text")
                )
            ]

            if not text_blocks:
                raise ValueError("Gateway returned no text response.")

            answer = "\n\n".join(text_blocks).strip()
            # Source is the top-matching document
            # (already set as source = matches[0]["source"] above)

        # --------------------------------------------------
        # Fallback: gateway error → offline behavior
        # --------------------------------------------------
        except (requests.exceptions.Timeout,
                requests.exceptions.ConnectionError):
            # Fall back to documentation as answer
            answer = (
                "[Offline fallback — gateway unavailable; retrieved documentation]\n\n"
                f"{context_block}"
            )
            # source already set above; keep it for attribution

        except requests.exceptions.HTTPError as error:
            status = (
                error.response.status_code
                if error.response is not None
                else "unknown"
            )
            print(
                f"Blend gateway HTTP error: {status}"
            )
            answer = (
                f"The AI gateway returned HTTP {status}.\n\n"
                "[Retrieved documentation follows.]\n\n"
                f"{context_block}"
            )

        except Exception as error:
            print(
                f"Blend gateway error: "
                f"{type(error).__name__}: {error}"
            )
            answer = (
                "The AI gateway could not generate an answer.\n\n"
                "[Retrieved documentation follows.]\n\n"
                f"{context_block}"
            )
```

### Step 3 — Consolidate the save/display section (lines 611-628)

The current code at lines 611-628 always appends to `st.session_state.messages` and displays. Since both branches now set `answer` and `source`, this section can remain unchanged — it will receive valid values from either branch.

**However**, to guarantee no duplicate assistant messages, verify that the append only happens once. The current structure already does this correctly — the `if not matches` / `else` block is mutually exclusive, and both end with `answer` set. The append at line 611 runs once after the block.

**No change needed** to lines 611-628, assuming the above structure sets `answer` and `source` in all paths.

## How the Offline Branch Skips the Gateway Call

The offline branch is entered when `go_online` is `False` (i.e., `FREE_LLM_API_KEY` is empty or whitespace). In that case:

1. `context_block` is built from the retrieved matches (same as online)
2. `answer` is set to `"[Offline mode — retrieved documentation]\n\n" + context_block`
3. `requests.post()` is **never called**
4. `source` remains `matches[0]["source"]` for attribution
5. The save/display section (lines 611-628) appends and displays the documentation-labeled answer

The online branch (when `go_online` is `True`) executes the existing `requests.post()` call with all existing headers, payload, and exception handling. If that call succeeds, `answer` contains the model-generated text. If it fails with Timeout/ConnectionError, the fallback sets `answer` to the documentation-labeled text — effectively an automatic offline fallback.

## Empty Retrieval Results

The `if not matches` block at lines 412-419 is evaluated **before** the online/offline decision. It remains unchanged:

```python
if not matches:
    answer = (
        "I couldn't find a matching passage in the "
        "local knowledge base. Add relevant HTML "
        "documentation to the knowledge_base folder "
        "and try again."
    )
    # source stays None
```

This handles the case where no documents match the query, in both online and offline modes.

## Verified Paths

| Path | Condition | What happens |
|------|-----------|--------------|
| **A** | `not matches` | "I couldn't find a matching passage..." — unchanged |
| **B** | `matches exist` + `not go_online` (no API key) | `[Offline mode — retrieved documentation] + context_block`; no gateway call |
| **C** | `matches exist` + `go_online` + gateway succeeds | Model-generated answer from Anthropic-compatible gateway (existing behavior) |
| **D** | `matches exist` + `go_online` + Timeout/ConnectionError | `[Offline fallback — gateway unavailable; retrieved documentation] + context_block` |
| **E** | `matches exist` + `go_online` + HTTPError | Gateway error message + `context_block` (existing error handler behavior) |
| **F** | `matches exist` + `go_online` + other Exception | Gateway error message + `context_block` (existing error handler behavior) |

## Summary of Changes to `app.py` (lines to modify)

1. **After line 410** (after `source = None`): add the `go_online` determination
2. **Lines 421-605** (the `else` branch): restructure into offline-first branch + online branch with fallback
3. **Lines 511-515** (the `if not FREE_LLM_API_KEY.strip(): raise RuntimeError(...)`): **remove or replace** — no longer needed as a hard error since the offline branch handles it
4. **Lines 611-628**: potentially no change needed if `answer`/`source` are always set

**Files NOT modified**: `retriever.py`, `auth.py`, `database.py`, `model.py`, `tokenizer.py`, `requirements.txt`

## avoiding Duplicate Assistant Messages

The only place `st.session_state.messages.append({...})` runs is at line 611, which is **after** the entire `if not matches` / `else` block. Since this append executes exactly once per user prompt (regardless of which branch took), there is no risk of duplicate assistant messages.

The risk would only exist if the append were inside both branches, but the plan keeps it as a single post-block call.