import os
from pathlib import Path
import streamlit as st
import requests
from retriever import load_html_documents, retrieve

BASE_DIR = Path(__file__).resolve().parent
KNOWLEDGE_DIR = Path(os.environ.get("BLEND_KNOWLEDGE_DIR", BASE_DIR / "knowledge_base"))
CHECKPOINT = BASE_DIR / "best.pt"

# FreeLLMAPI gateway configuration (env vars, never hardcoded)
FREE_LLM_BASE = os.environ.get(
    "FREE_LLM_API_BASE", "http://127.0.0.1:31415"
)
FREE_LLM_API_KEY = os.environ.get("FREE_LLM_API_KEY", "") or os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
FREE_LLM_MODEL = os.environ.get("FREE_LLM_MODEL", "nemotron-3.5-lightning-30b-a3b")
FREE_LLM_TIMEOUT = int(os.environ.get("FREE_LLM_TIMEOUT", "30"))
FREE_LLM_MAX_TOKENS = os.environ.get("FREE_LLM_MAX_TOKENS", "1024")
FREE_LLM_TEMPERATURE = float(os.environ.get("FREE_LLM_TEMPERATURE", "0.7"))

st.set_page_config(page_title="Blend 0.1", page_icon="🧠", layout="wide")
st.markdown("""
<style>
.stApp {background: #0d111b; color: #e8edf7;}
.block-container {max-width: 1050px; padding-top: 2rem;}
[data-testid="stSidebar"] {background: #111827;}
h1 {letter-spacing: -1px;}
.blend-subtitle {color:#9aa8bd; margin-top:-12px;}
.source-tag {display:inline-block; padding:4px 9px; border:1px solid #35445d;
 border-radius:20px; color:#9fc7ff; font-size:12px; margin-top:8px;}
</style>
""", unsafe_allow_html=True)

st.title("✦ Blend")
st.markdown('<p class="blend-subtitle">Local RAG Assistant · Private document search</p>', unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def get_documents(folder):
    return load_html_documents(folder)

with st.sidebar:
    st.subheader("Knowledge base")
    st.caption(f"Folder: {KNOWLEDGE_DIR}")
    st.write("Add `.html` or `.htm` files to the `knowledge_base` folder, then reload.")
    if st.button("Reload documents", use_container_width=True):
        get_documents.clear()
        st.rerun()
    docs = get_documents(str(KNOWLEDGE_DIR))
    st.metric("Indexed documents", len(docs))
    st.divider()
    st.caption("This reconstructed edition uses local keyword retrieval. It does not include your friend's original trained weights.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("source"):
            st.markdown(f'<span class="source-tag">Referenced Doc: {msg["source"]}</span>', unsafe_allow_html=True)

prompt = st.chat_input("Ask Blend about your local documentation...")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Step 1: Existing keyword retrieval (PRESERVED unchanged)
    matches = retrieve(prompt, docs, top_k=1)

    # Step 2: If no matches, display/store no-match message exactly once, skip gateway
    if not matches:
        answer = (
            "I couldn't find a matching passage in the local knowledge base. "
            "Add relevant HTML documentation to the `knowledge_base` folder and try again."
        )
        source = None
        # Append assistant response exactly once (no duplicate logic)
        st.session_state.messages.append({"role": "assistant", "content": answer, "source": source})
        with st.chat_message("assistant"):
            st.markdown(answer)
            if source:
                st.markdown(f'<span class="source-tag">Referenced Doc: {source}</span>', unsafe_allow_html=True)
        # Gateway request is entirely bypassed when no matches
    else:
        # Step 3: Build context block from retrieved passage(s)
        # Format: clearly identified context for the LLM
        context_parts = []
        for i, match in enumerate(matches, 1):
            context_parts.append(
                f"[Document: {match['source']}]\n"
                f">{ match['text']}"
            )
        context_block = "\n\n".join(context_parts)

        # Step 4: Construct conversation history from session state (excluding current prompt)
        # Include prior turns with their roles; do not send source metadata as content
        prior_turns = []
        for msg in st.session_state.messages:
            if msg["role"] in ("user", "assistant") and msg.get("content") != prompt:
                # Do not include source in message content
                prior_turns.append({"role": msg["role"], "content": msg["content"]})

        # Step 5: Construct LLM API request
        api_key = FREE_LLM_API_KEY.strip()
        headers = {
            "Authorization": f"Bearer {api_key}" if api_key else "",
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        # Build messages: prior turns + current user message with context and grounding instructions
        messages = []

        # Add prior conversation turns
        for turn in prior_turns:
            messages.append({"role": turn["role"], "content": turn["content"]})

        # Add current user message with retrieved context and grounding instructions
        current_user_content = (
            f"{context_block}\n\n"
            "INSTRUCTION: Answer the user's question using only the context above. "
            "If the answer is not supported by the available documents, explicitly state that "
            "the answer is not found in the documentation. Do not fabricate document citations.\n\n"
            f"User question: {prompt}"
        )
        messages.append({"role": "user", "content": current_user_content})

        payload = {
            "model": FREE_LLM_MODEL,
            "messages": messages,
            "max_tokens": int(FREE_LLM_MAX_TOKENS),
            "temperature": FREE_LLM_TEMPERATURE,
        }

        # Step 6: Try LLM gateway with timeout and error handling
        answer = None
        source = matches[0]["source"]

        try:
            resp = requests.post(
                f"{FREE_LLM_BASE}/v1/messages",
                headers=headers,
                json=payload,
                timeout=FREE_LLM_TIMEOUT,
            )

            # Handle non-200 responses
            if resp.status_code != 200:
                raise Exception(f"Gateway returned HTTP {resp.status_code}")

            data = resp.json()

            # Extract the first non-empty response content block where type == "text"
            # Do not assume content[0] is text; iterate through content blocks
            if data and "content" in data and isinstance(data["content"], list):
                for block in data["content"]:
                    if isinstance(block, dict) and block.get("type") == "text" and block.get("text"):
                        answer = block["text"]
                        break
                else:
                    # No text block found — treat as malformed response
                    raise Exception("Malformed response: no text block found")
            else:
                raise Exception("Malformed response: missing 'content' field")

        except requests.exceptions.Timeout:
            answer = (
                "The LLM gateway timed out (no response within "
                f"{FREE_LLM_TIMEOUT}s). Showing retrieved passage instead."
            )
            source = None
            best = matches[0]
            answer = (
                "I found a potentially relevant passage in your local documentation:\n\n"
                f"> {best['text'][:1800]}\n\n"
                "This is a retrieval-based excerpt (gateway unavailable)."
            )
            source = best["source"]

        except requests.exceptions.ConnectionError:
            answer = (
                "Could not connect to the LLM gateway at "
                f"{FREE_LLM_BASE}. Showing retrieved passage instead."
            )
            source = None
            best = matches[0]
            answer = (
                "I found a potentially relevant passage in your local documentation:\n\n"
                f"> {best['text'][:1800]}\n\n"
                "This is a retrieval-based excerpt (gateway unavailable)."
            )
            source = best["source"]

        except Exception as e:
            # Concise error category; retain retrieved-passage fallback
            error_category = {
                "timeout": "Gateway timed out",
                "connection": "Could not connect to gateway",
                "malformed": "Invalid response from gateway",
                "http": f"Gateway returned HTTP {str(e).split()[-1]}",
            }.get(type(e).__name__.lower(), "Gateway error")
            answer = (
                f"{error_category}. Showing retrieved passage instead."
            )
            source = None
            best = matches[0]
            answer = (
                "I found a potentially relevant passage in your local documentation:\n\n"
                f"> {best['text'][:1800]}\n\n"
                "This is a retrieval-based excerpt (gateway error)."
            )
            source = best["source"]

        finally:
            # Append assistant response exactly once (only here, no duplicate logic)
            # Do not display a 'thinking' block as the assistant's answer
            st.session_state.messages.append(
                {"role": "assistant", "content": answer, "source": source}
            )

        # Step 7: Display the answer (either LLM-generated or fallback retrieval)
        with st.chat_message("assistant"):
            st.markdown(answer)
            if source:
                st.markdown(
                    f'<span class="source-tag">Referenced Doc: {source}</span>',
                    unsafe_allow_html=True,
                )

        # Step 8: Conversation history already appended in finally block above

with st.sidebar:
    if st.button("Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()