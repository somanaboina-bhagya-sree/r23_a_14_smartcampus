"""RAG over APPROVED campus documents only (backend/campus_docs/*.md). Complaint data is never indexed."""
import httpx
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import settings
from app.core.logging import log

_chunks: list[tuple[str, str]] = []
_vec = None
_mat = None


def build_index():
    global _chunks, _vec, _mat
    _chunks = []
    for f in sorted(settings.DOCS_DIR.glob("*.md")):
        for para in f.read_text(encoding="utf-8").split("\n\n"):
            para = para.strip()
            if len(para) > 40:
                _chunks.append((f.name, para))
    if _chunks:
        _vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        _mat = _vec.fit_transform([c for _, c in _chunks])
    log.info("RAG index built: %d chunks", len(_chunks))


def retrieve(q: str, k: int = 3, min_sim: float = 0.08):
    if _vec is None:
        build_index()
    if not _chunks:
        return []
    sims = cosine_similarity(_vec.transform([q]), _mat)[0]
    idx = sims.argsort()[::-1][:k]
    return [(_chunks[i][0], _chunks[i][1], float(sims[i])) for i in idx if sims[i] >= min_sim]


def answer(q: str) -> dict:
    hits = retrieve(q)
    if not hits:
        return {"answer": "I could not find this in the approved campus documents. "
                          "Please contact the administration office.", "sources": [], "mode": "no_context"}
    sources = sorted({h[0] for h in hits})
    context = "\n\n".join(h[1] for h in hits)
    if not settings.GEMINI_API_KEY:
        return {"answer": "Relevant information from campus documents (Gemini not configured, "
                          "showing retrieved text):\n\n" + context, "sources": sources, "mode": "retrieval_only"}
    prompt = ("You are SmartCampus AI. Answer ONLY using the context below. If the answer is not in the "
              "context, say you don't know. Be concise.\n\nCONTEXT:\n" + context + f"\n\nQUESTION: {q}")
    try:
        r = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": settings.GEMINI_API_KEY},
            json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=30)
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        return {"answer": text, "sources": sources, "mode": "gemini_rag"}
    except Exception as e:
        log.error("Gemini call failed: %s", e)
        return {"answer": "The AI service is unavailable. Retrieved text:\n\n" + context,
                "sources": sources, "mode": "retrieval_only"}
