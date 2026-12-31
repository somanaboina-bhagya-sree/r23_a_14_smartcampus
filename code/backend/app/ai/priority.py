import joblib

from app.ai.features import has_safety_keyword, priority_frame
from app.core.config import settings
from app.core.logging import log

_model = None
_loaded = False
ORDER = ["low", "medium", "high", "critical"]


def _load():
    global _model, _loaded
    if _loaded:
        return _model
    _loaded = True
    p = settings.MODEL_DIR / "priority_model.joblib"
    if p.exists():
        _model = joblib.load(p)
    else:
        log.warning("Priority model not found at %s. Run ml/train_priority.py", p)
    return _model


def reload():
    global _loaded
    _loaded = False


def predict(text, category, severity, affected, location_name, history_count):
    """Returns (priority, source, safety_flag). Source is 'ml_model' or 'safety_rule' or 'unavailable'."""
    safety = has_safety_keyword(text)
    m = _load()
    if m is None:
        # No model: do NOT invent a prediction. Safety rule still applies as an explicit rule.
        return ("high" if safety else None), ("safety_rule" if safety else "unavailable"), safety
    pred = str(m.predict(priority_frame(text, category, severity, affected, location_name, history_count))[0])
    source = "ml_model"
    if safety and ORDER.index(pred) < ORDER.index("high"):
        pred, source = "high", "ml_model+safety_rule"
    return pred, source, safety
