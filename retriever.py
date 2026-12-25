from pathlib import Path
import re
from bs4 import BeautifulSoup

STOP_WORDS = {
    "the","and","for","that","with","this","from","what","when","where","which",
    "who","how","why","can","could","would","should","are","was","were","is",
    "a","an","to","of","in","on","at","by","it","as","be","or","do","does"
}

def clean_text(text):
    return re.sub(r"\s+", " ", text).strip()

def load_html_documents(folder):
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    documents = []
    for path in root.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".html", ".htm"}:
            try:
                soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
                for tag in soup(["script", "style", "nav", "footer", "header"]):
                    tag.decompose()
                text = clean_text(soup.get_text(" ", strip=True))
                if text:
                    # Small overlapping chunks keep retrieval passages manageable.
                    words = text.split()
                    chunk_size, overlap = 220, 35
                    for start in range(0, len(words), chunk_size - overlap):
                        chunk = " ".join(words[start:start + chunk_size])
                        if chunk:
                            documents.append({"source": path.name, "text": chunk})
            except OSError:
                continue
    return documents

def retrieve(query, documents, top_k=3):
    terms = {
        t for t in re.findall(r"[a-zA-Z0-9_+#.-]+", query.lower())
        if len(t) > 1 and t not in STOP_WORDS
    }
    if not terms:
        return []
    scored = []
    for doc in documents:
        words = re.findall(r"[a-zA-Z0-9_+#.-]+", doc["text"].lower())
        word_set = set(words)
        overlap = terms & word_set
        if overlap:
            # Term-frequency-inspired overlap score, intentionally simple and local.
            score = sum(words.count(term) for term in overlap) + 2 * len(overlap)
            scored.append((score, doc))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [dict(item[1], score=item[0]) for item in scored[:top_k]]
