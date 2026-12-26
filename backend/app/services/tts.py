"""Speech synthesis with Piper. Blocking: call from a thread."""
import io
import re
import threading
import wave

from ..config import settings

# id -> (label, language). The first voice listed for a language is its default.
VOICES: dict[str, tuple[str, str]] = {
    "en_US-lessac-medium": ("Lessac (US English)", "en"),
    "en_US-ryan-medium": ("Ryan (US English)", "en"),
    "en_US-amy-medium": ("Amy (US English)", "en"),
    "en_GB-alba-medium": ("Alba (British English)", "en"),
    "es_ES-davefx-medium": ("Davefx (Spanish)", "es"),
    "fr_FR-siwis-medium": ("Siwis (French)", "fr"),
    "de_DE-thorsten-medium": ("Thorsten (German)", "de"),
    "it_IT-paola-medium": ("Paola (Italian)", "it"),
    "pt_BR-faber-medium": ("Faber (Brazilian Portuguese)", "pt"),
    "hi_IN-pratham-medium": ("Pratham (Hindi)", "hi"),
    "ml_IN-meera-medium": ("Meera (Malayalam)", "ml"),
    "zh_CN-huayan-medium": ("Huayan (Mandarin)", "zh"),
}

_loaded: dict = {}
_lock = threading.Lock()


def pick_voice(preferred: str, language: str) -> str | None:
    """The preferred voice if it speaks `language`, else that language's default.

    None means no voice speaks the language; reading it with the wrong phonemes
    would be gibberish, so callers stay silent instead.
    """
    if preferred in VOICES and (not language or VOICES[preferred][1] == language):
        return preferred
    return next((v for v, (_, lang) in VOICES.items() if lang == (language or "en")), None)


def _get_voice(voice_id: str):
    if voice_id not in VOICES:
        raise ValueError("Unknown voice")
    with _lock:
        if voice_id not in _loaded:
            from piper_tts import PiperVoice
            from piper_tts.download_voices import download_voice

            folder = settings.voices_path
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{voice_id}.onnx"
            if not path.exists() or not path.with_suffix(".onnx.json").exists():
                # Returns the current name if the voice has been renamed upstream.
                path = folder / f"{download_voice(voice_id, folder)}.onnx"
            _loaded[voice_id] = PiperVoice.load(path)
        return _loaded[voice_id]


def speakable(text: str) -> str:
    """Strip Markdown so the voice doesn't read out symbols or code."""
    text = re.sub(r"```.*?(```|$)", " ", text, flags=re.S)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"^\s*(#{1,6}|[-*+>]|\d+\.)\s+", "", text, flags=re.M)
    text = re.sub(r"[*_`~|#]+", "", text)
    return re.sub(r"\s+", " ", text).strip()


def synthesize(text: str, voice_id: str, speed: float = 1.0) -> bytes:
    """Return WAV bytes, or b"" when there is nothing to say."""
    text = speakable(text)
    if not any(c.isalnum() for c in text):
        return b""
    from piper_tts import SynthesisConfig

    voice = _get_voice(voice_id)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        voice.synthesize_wav(text, wav, syn_config=SynthesisConfig(length_scale=1 / speed))
    return buffer.getvalue()


class SentenceSplitter:
    """Cuts streamed text into sentences so speech starts before the reply is complete."""

    _boundary = re.compile(r"(?<=[.!?])\s+|(?<=[。！？।])|\n+")

    def __init__(self, min_chars: int = 25):
        self.buffer = ""
        self.min_chars = min_chars

    def feed(self, text: str) -> list[str]:
        self.buffer += text
        out, start = [], 0
        for match in self._boundary.finditer(self.buffer):
            piece = self.buffer[start:match.end()]
            # Merge short pieces, and never cut inside a code block.
            if len(piece.strip()) < self.min_chars or piece.count("```") % 2:
                continue
            out.append(piece)
            start = match.end()
        self.buffer = self.buffer[start:]
        return out

    def flush(self) -> str:
        rest, self.buffer = self.buffer, ""
        return rest
