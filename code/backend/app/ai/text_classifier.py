import joblib

from app.core.config import settings
from app.core.logging import log

_model = None
_loaded = False


def _load():
    global _model, _loaded
    if _loaded:
        return _model
    _loaded = True
    p = settings.MODEL_DIR / "text_classifier.joblib"
    if p.exists():
        _model = joblib.load(p)
        log.info("Loaded text classifier from %s", p)
    else:
        log.warning("Text classifier not found at %s. Run ml/train_text_baseline.py", p)
    return _model


def reload():
    global _loaded
    _loaded = False


def predict(text: str):
    """Returns (category, confidence) or None when no trained model exists."""
    m = _load()
    if m is None:
        return None
    probs = m.predict_proba([text])[0]
    i = int(probs.argmax())
    return str(m.classes_[i]), float(probs[i])
