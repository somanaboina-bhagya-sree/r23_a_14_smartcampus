"""YOLO detection. Works ONLY with weights you trained (YOLO_WEIGHTS). No weights -> disabled."""
from app.core.config import settings
from app.core.logging import log

_model = None
_tried = False


def available() -> bool:
    return _get() is not None


def _get():
    global _model, _tried
    if _tried:
        return _model
    _tried = True
    if not settings.YOLO_WEIGHTS:
        log.warning("YOLO_WEIGHTS not set: image detection disabled.")
        return None
    try:
        from ultralytics import YOLO
        _model = YOLO(settings.YOLO_WEIGHTS)
        log.info("YOLO model loaded: %s", settings.YOLO_WEIGHTS)
    except Exception as e:  # missing package or bad weights
        log.error("YOLO could not be loaded: %s", e)
    return _model


def detect(image_path: str):
    """Returns the best detection {'cls','conf'} above threshold, or None."""
    m = _get()
    if m is None:
        return None
    res = m.predict(image_path, conf=settings.YOLO_MIN_CONF, verbose=False)[0]
    if len(res.boxes) == 0:
        return None
    i = int(res.boxes.conf.argmax())
    return {"cls": res.names[int(res.boxes.cls[i])], "conf": float(res.boxes.conf[i])}
