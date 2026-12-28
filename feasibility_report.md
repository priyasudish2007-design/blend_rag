# Blend Local LLM Feasibility Assessment

## Hardware & Software Snapshot

| Component | Specification |
|-----------|--------------|
| **CPU** | AMD Athlon Silver 7120U with Radeon Graphics |
| **Cores/Threads** | 2 cores, 2 logical processors |
| **Base Clock** | 2.4 GHz |
| **RAM** | 8 GB total (~7.6 GB usable) |
| **Free RAM (idle)** | ~2.18 GB (2185432 kB) |
| **OS** | Windows 11 64-bit |
| **Python** | 3.12.10 |
| **Installed Packages** | torch 2.16.0, streamlit 1.69.0, beautifulsoup4 4.15.0, requests 2.34.2 |
| **ML Packages** | torch only; no ctransformers, no gguf, no ollama |
| **GPU** | Integrated AMD Radeon (no CUDA, no NVENC) |

## A. GO / NO-GO Recommendation

**NO-GO for immediate implementation.** 

While running a local LLM is technically possible on this hardware, the constraints make it infeasible to add as a functional mode in the current Blend application without:

1. **Installing new software** (ctransformers, gguf runners, ollama) — prohibited
2. **Downloading model weights** — prohibited (and Q4_Qwen2.5 0.5B alone is ~0.9 GB)
3. **Allocating sufficient RAM** — only ~2.18 GB free, and the model + Python + Streamlit + context cache would exceed this while keeping Chrome/VS Code/Claude Code usable
4. **Achieving usable CPU performance** — 2-core Athlon at 2.4 GHz will be extremely slow for token generation

**However**, this is a **conditional GO** if the development plan includes:
- Hardware upgrade path (more RAM, better CPU)
- Or a longer-term migration where local inference is phased in after infrastructure is in place

## B. Best Local Model Candidate

| Model | Parameter Count | GGUF Q4 Size | Estimated RAM Need |
|-------|----------------|--------------|-------------------|
| **Qwen2.5 0.5B Instruct** | 500M | ~0.9 GB (Q4_K_M) | ~1.5-1.8 GB with runtime |
| **Llama 3.2 1B Instruct** | 1B | ~1.8 GB (Q4_K_M) | ~2.5-3.0 GB with runtime |
| **Phi-3.5-mini-instruct** | 3.8B | ~2.0 GB (Q4_K_M) | ~3.5-4.0 GB with runtime |
| **Gemma 2B It** | 2B | ~1.3 GB (Q4_K_M) | ~2.0-2.5 GB with runtime |

**Best candidate: Qwen2.5 0.5B Instruct (GGUF Q4)**

**Why:**
- Smallest footprint of useful instruction-tuned models
- Q4 quantisation balances quality vs. speed on limited RAM
- 0.5B parameters = ~0.9 GB at Q4; fits in the ~2.18 GB free with room for overhead
- Qwen2.5 architecture is modern and competent for instruction following

**Why not others:**
- Llama 3.2 1B: ~1.8 GB at Q4 — pushes against the 2.18 GB limit when adding Python/Streamlit overhead; faster token gen only if hardware supports AVX-512 (Athlon Silver may not)
- Phi-3.5-mini: 3.8B is too large — ~2 GB at Q4 plus runtime = >3.5 GB, exceeding available headroom
- Gemma 2B: ~1.3 GB at Q4, doable but Qwen2.5 0.5B typically better quality at same size

## C. Realistic RAM Requirements

| Component | Estimated RAM |
|-----------|--------------|
| **Model weights (Qwen2.5 0.5B Q4)** | ~0.9 GB |
| **KV cache (1 context window)** | ~0.3-0.5 GB (depends on context size; first token is cheap, subsequent tokens accumulate) |
| **Python runtime + torch** | ~0.8-1.0 GB |
| **Streamlit app** | ~0.2-0.3 GB |
| **OS + background** | ~1.0-1.5 GB (idle Windows 11) |
| **Free user-available headroom** | **~2.18 GB — (0.9 + 0.5 + 1.0 + 0.3 + 1.5) ≈ -1.02 GB** |

**Critical finding:** Even the smallest viable model (Qwen2.5 0.5B Q4) + minimum runtime overhead exceeds the available 2.18 GB headroom while keeping Chrome, VS Code, and Claude Code usable. The KV cache for even a modest context (e.g., 512 tokens) adds ~0.2-0.5 GB dynamically during generation.

**If context is limited to 128 tokens:** KV cache ~0.1 GB → total ~1.4 GB, leaving ~0.78 GB free — tight but potentially workable.

**If model is quantized to Q3 instead of Q4:** Weights ~0.7 GB, saving ~0.2 GB, but quality drops slightly.

## D. Recommended Inference Runtime

Since I cannot install software, I can only assess based on architecture:

| Runtime | Mechanism | Pros | Cons for This Hardware |
|---------|-----------|------|----------------------|
| **Ollama** | Python + C wrapper + model runner | Easy `ollama run` CLI; manages GPU/CPU; auto-quantisation | Would need to install; integrated Python process may consume more RAM; CPU-only on Athlon may be slow |
| **llama.cpp** | C++ binary with Python bindings (`ctransformers`) | Lowest overhead; highly optimised CPU inference via AVX2/NEON; can offload to Radeon GPU (if supported) | Would need to install ctransformers or build from source; Radeon offload on integrated graphics on Athlon is unproven and may compete with display output |
| **Microsoft Olive / PyTorch-native** | `torch.generate()` directly | No extra process; uses already-installed torch 2.16.0 | Very slow on 2-core CPU; no quantisation support without complex setup; model weights not loaded |
| **Jan.ai** | Electron-based desktop app | UI included; supports GGUF | Would need to install; Electron adds significant RAM overhead |

**Best runtime choice (if installing were allowed):** `llama.cpp` via `ctransformers` Python package — lowest overhead, highly optimised CPU kernels, supports GGUF format directly. Can potentially use Radeon integrated graphics via ROCm if the Athlon Silver supports it (unlikely on this model — need to verify).

**Without installation:** The existing `torch` 2.16.0 can load and run the MiniGPT architecture from `model.py`, but:
- No trained weights exist (`best.pt` not included in project)
- Full-precision 2.16B+ model would exceed RAM even if weights were available
- No quantisation support
- Token generation on 2-core Athlon would be extremely slow (possibly <1 token/sec)

## E. Can It Work While Chrome, VS Code and Claude Code Remain Open?

**Unlikely to work well.** The math:

- Free RAM: ~2.18 GB
- Qwen2.5 0.5B Q4 model: ~0.9 GB
- Python runtime + torch: ~0.9 GB (with models loaded)
- Streamlit: ~0.3 GB
- Leaked/KV cache during generation: +0.2-0.5 GB
- **Subtotal model+runtime: ~2.1 GB**
- **Remaining for Chrome/VS Code/Claude Code: ~0.08 GB (80 MB)**

**Result:** Essentially no headroom. Closing one of the three apps would be necessary. If only Blend + one of the three is needed, it could work but with context switching overhead.

**If Q3 quantisation (smaller model, ~0.7 GB) + reduced context (128 tokens, smaller KV cache):** ~1.3 GB total, leaving ~0.88 GB — usable with one of the three apps, but not all three.

## F. Safe Minimal Testing Sequence (no risk to existing app)

Since I cannot install software or download models, the following is a **conceptual test sequence** that could be run on a developer machine with the necessary infrastructure:

**Prerequisites (not to be installed here):**
1. `ctransformers` + `gguf` model of Qwen2.5 0.5B Q4
2. Or `ollama` with same model

**Test steps (conceptual):**

1. **Verify Python + torch works**: `python -c "import torch; print(torch.__version__)"` — already verified; torch 2.16.0 is installed.

2. **Load MiniGPT architecture (existing code, no weights)**:
   ```python
   from model import MiniGPT
   model = MiniGPT(vocab_size=256, block_size=256, n_embd=256, n_head=8, n_layer=4)
   # This will run but produce random output — no weights loaded
   ```
   - **Risk**: None — model has random weights; just confirms torch runs the architecture.
   - **RAM check**: Monitor `free -h` before/after; should not change significantly since no model weights are loaded.

3. **Test ctransformers availability (on developer machine)**:
   ```python
   from ctransformers import LLM
   # llm = LLM(model="path/to/qwen2.5-0.5b-q4_k_m.gguf", 
   #          model_type="qwen", 
   #          gpu_layers=-1)  # CPU-only if no GPU offload
   # output = llm("Hello, how are you?", max_new_tokens=32)
   ```
   - **RAM check**: Measure free RAM before and after model load.
   - **Performance check**: Time the generation; record tokens/sec.

4. **Integrated test with Blend retrieval**:
   - Load HTML docs from `knowledge_base` via `retriever.load_html_documents()`
   - Retrieve top-3 passages for a test query
   - Construct `context_block` + prompt
   - Feed to local LLM; verify answer contains documented facts + reasonable language
   - Display in Streamlit chat UI (replace gateway call with local LLM call)

5. **Fallback verification**: If the local LLM fails or times out, the existing fallback to `"[Offline mode — retrieved documentation]\n\n{context_block}"` should activate (as planned in the implementation plan).

**No steps should be run on the production machine** until the development team has: (a) decided on a model, (b) installed the runtime, (c) downloaded weights to a dedicated directory, and (d) verified the test sequence works in isolation.

## G. Fallback Architecture if Local Inference Is Not Viable

If local LLM proves unworkable on this hardware (the most likely outcome without upgrades), the fallback preserves all existing functionality:

### Fallback Architecture: "Retrieval-Augmented Documentation Mode"

| Aspect | Current Behavior | Fallback Behavior |
|--------|-----------------|-------------------|
| **Model source** | External gateway at 127.0.0.1:31415 | Retrieved documentation only |
| **Answer quality** | LLM-generated (when gateway up) | Directly from HTML docs |
| **AI involvement** | Anthropic-compatible model | Zero — keyword-matched passages |
| **Online requirement** | Gateway must be running | None — fully offline |
| **API key requirement** | `FREE_LLM_API_KEY` env var | None needed |
| **Response format** | Model-generated text | `[Document X: filename] + passage text` |

**Implementation (already partially in code):**

The `app.py` code already has four exception handlers (lines 559-605) that fall back to showing `context_block` when the gateway times out, can't connect, returns HTTP errors, or throws other exceptions. This is effectively the fallback — it's already wired in.

**Enhancements to make it the default:**

1. **Remove the `RuntimeError` guard** (Change A from the implementation plan) so the app doesn't crash when no API key is configured; instead, it goes straight to documentation mode.

2. **Add the `go_online` flag** so the offline branch is explicit rather than error-driven.

3. **Label answers clearly**: `[Offline mode — retrieved documentation]` or `[Offline fallback — gateway unavailable; retrieved documentation]` so users know they're reading source material, not AI-generated answers.

4. **Preserve source attribution**: The `source` variable (`matches[0]["source"]`) is already displayed via the `.source-tag` CSS class in the chat UI.

**Why this fallback is viable:**

- The retrieval pipeline (`retrieve()` in `retriever.py`) is pure Python, keyword-based, and works completely offline
- The `context_block` construction is verified and working
- The Streamlit UI for displaying answers with source tags is already built
- No new dependencies, no model downloads, no installation required
- Existing users and authentication flow are completely preserved
- Answers are factually grounded in the uploaded documentation (no hallucination)

**Limitation:** Answers will be limited to what's in the documentation, and the model's reasoning, creative, and coding capabilities are replaced by direct passage display. This is acceptable for a "knowledge base assistant" use case — the original Blend appeared to be a RAG system that grounded answers in documentation rather than a general-purpose chat.

## Summary Recommendation

| Decision | Rationale |
|----------|-----------|
| **Do not add local LLM mode in this sprint** | RAM constraints (only ~2.18 GB free, must share with 3 other apps); no packages/models can be installed; 2-core CPU will produce unacceptably slow token generation (<1 tok/sec estimated) |
| **Do not downgrade existing gateway mode** | Existing functionality when API key + gateway are configured works; 5 modes (A-F) verified; removing the guard would make it more usable offline but doesn't add new capability |
| **Proceed with "Retrieval-Augmented Documentation Mode" as default** | Already architected via the fallback handlers; add the `go_online` flag and API key guard replacement (Changes A & B from implementation plan); users get documentation answers without needing a gateway or API key; source attribution preserved; zero new dependencies |
| **Plan for future local LLM migration** | When hardware upgrades (8+ GB RAM, 4+ cores) or a dedicated inference machine is available; evaluate Qwen2.5 0.5B Q4 with llama.cpp; estimate ~2-3 month development window after infrastructure is in place |

**Go/No-Go**: **NO-GO for local LLM in this cycle. GO for enhanced documentation-only mode.**