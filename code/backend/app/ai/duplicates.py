from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def find_duplicate(new_text: str, candidates: list[tuple[int, str]], threshold: float = 0.5):
    """candidates: [(complaint_id, text)] of open complaints in same category/location."""
    if not candidates:
        return None
    docs = [t for _, t in candidates] + [new_text]
    try:
        m = TfidfVectorizer(stop_words="english").fit_transform(docs)
    except ValueError:
        return None
    sims = cosine_similarity(m[-1], m[:-1])[0]
    i = int(sims.argmax())
    return candidates[i][0] if sims[i] >= threshold else None
