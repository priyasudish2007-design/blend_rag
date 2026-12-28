"""Offline answer formatter for Blend.

Organizes retrieved knowledge-base passages into a structured, readable
response. Does not generate new facts; only reformats retrieved content.
Standard library only.
"""
import re


def _extract_code_examples(text):
    """Return list of (code, output_or_None) from [CODE EXAMPLE] markers."""
    examples = []
    for match in re.finditer(
        r"\[CODE EXAMPLE\]\n(.*?)\n\[END CODE EXAMPLE\]", text, re.DOTALL
    ):
        code = match.group(1).strip("\n")
        # Try to find an immediately following "Output:" line.
        tail = text[match.end():match.end() + 300]
        output = None
        m = re.search(r"Output:\s*(.+)", tail)
        if m:
            output = m.group(1).strip()
            # strip inline code markers
            output = re.sub(r"\[INLINE CODE\]\s*(.*?)\s*\[/INLINE CODE\]", r"\1", output)
        examples.append((code, output))
    return examples


def _clean_inline(text):
    return re.sub(r"\[INLINE CODE\]\s*(.*?)\s*\[/INLINE CODE\]", r"\1", text)


def _split_sections(text):
    lines = text.splitlines()
    sections = []
    current = []
    for line in lines:
        if line.strip() == "":
            if current:
                sections.append("\n".join(current).strip())
                current = []
        else:
            current.append(line)
    if current:
        sections.append("\n".join(current).strip())
    return [s for s in sections if s]


def build_offline_answer(query, retrieved_documents):
    if not retrieved_documents:
        return (
            "I couldn't find reliable information about this topic in the "
            "current offline knowledge base."
        )

    # Collect unique explanatory text (non-code) and code examples.
    explanations = []
    code_examples = []
    sources = []
    seen_text = set()

    for doc in retrieved_documents:
        source = doc.get("source", "unknown")
        if source not in sources:
            sources.append(source)
        text = doc.get("text", "")
        # Extract code examples first.
        for code, output in _extract_code_examples(text):
            code_examples.append((code, output, source))
        # Remove code blocks from explanatory text.
        cleaned = re.sub(
            r"\[CODE EXAMPLE\].*?\[END CODE EXAMPLE\]", "", text, flags=re.DOTALL
        )
        cleaned = _clean_inline(cleaned)
        for section in _split_sections(cleaned):
            if section not in seen_text:
                seen_text.add(section)
                explanations.append((section, source))

    # Build answer.
    parts = []
    parts.append(f"Based on the local knowledge base, here is information relevant to: {query.strip()}\n")

    if explanations:
        parts.append("## Explanation")
        for section, src in explanations:
            parts.append(f"{section}\n(Source: {src})")

    if code_examples:
        parts.append("## Code Example")
        for code, output, src in code_examples:
            parts.append(f"```python\n{code}\n```")
            if output:
                parts.append(f"**Expected output:** `{output}`")
            parts.append(f"(Source: {src})")
    else:
        parts.append("## Code Example\nNo code example is available in the retrieved documentation.")

    parts.append("## Sources")
    for s in sources:
        parts.append(f"- {s}")

    parts.append(
        "\nNote: This is an offline answer assembled from retrieved documentation. "
        "It does not include generated content beyond the retrieved material."
    )

    return "\n\n".join(parts)