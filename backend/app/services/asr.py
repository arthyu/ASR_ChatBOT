"""Speech recognition with Whisper (faster-whisper). Blocking: call from a thread."""
import io
import threading

import av
import numpy as np

from ..config import settings

_model = None
_load_lock = threading.Lock()


def _get_model():
    global _model
    with _load_lock:
        if _model is None:
            from faster_whisper import WhisperModel

            _model = WhisperModel(
                settings.whisper_model,
                device=settings.whisper_device,
                compute_type=settings.whisper_compute_type,
            )
        return _model


def _decode(audio: bytes) -> np.ndarray:
    """16 kHz mono float samples.

    Done here because faster-whisper 1.2's own decoder passes PyAV an option
    that newer PyAV versions no longer accept.
    """
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = []
    with av.open(io.BytesIO(audio)) as container:
        for frame in container.decode(audio=0):
            chunks += [f.to_ndarray().reshape(-1) for f in resampler.resample(frame)]
        chunks += [f.to_ndarray().reshape(-1) for f in resampler.resample(None)]
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def transcribe(audio: bytes, language: str = "auto") -> tuple[str, str]:
    """Return (text, language). Accepts any container PyAV can decode (webm, ogg, mp4, wav)."""
    segments, info = _get_model().transcribe(
        _decode(audio),
        language=None if language == "auto" else language,
        vad_filter=True,
        beam_size=5,
    )
    return " ".join(s.text.strip() for s in segments).strip(), info.language
