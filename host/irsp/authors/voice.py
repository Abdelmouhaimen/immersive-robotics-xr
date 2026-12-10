"""Deepgram speech-to-text and text-to-speech (DEC-020). Keys from the environment; audio is not stored."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from .. import config
from . import _ledger, check_budget

STT_MODEL = "nova-3"
TTS_MODEL = "aura-2-thalia-en"


def transcribe(audio: bytes, content_type: str) -> dict:
    if not config.has("DEEPGRAM_API_KEY"):
        raise RuntimeError("Deepgram key not configured")
    check_budget("deepgram_audio_s")
    model = config.get("DEEPGRAM_STT_MODEL", STT_MODEL)
    q = urllib.parse.urlencode({"model": model, "smart_format": "true", "language": "en"})
    req = urllib.request.Request(f"https://api.deepgram.com/v1/listen?{q}", data=audio,
                                 headers={"Authorization": f"Token {config.get('DEEPGRAM_API_KEY')}", "Content-Type": content_type or "audio/webm"})
    t0 = time.time()
    try:
        resp = json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:                    # Deepgram's own reason (no request headers in it)
        raise RuntimeError(f"Deepgram HTTP {e.code}: {e.read()[:200].decode('utf-8', 'replace')}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(f"Deepgram not reachable from this PC: {getattr(e, 'reason', e)}") from None
    alt = resp["results"]["channels"][0]["alternatives"][0]
    dur = resp.get("metadata", {}).get("duration")
    _ledger({"provider": "deepgram", "purpose": "speech_to_text", "model": model, "audio_s": dur, "latency_s": round(time.time() - t0, 2)})
    return {"transcript": alt.get("transcript", ""), "confidence": alt.get("confidence"), "audio_s": dur, "model": model}


def speak(text: str) -> bytes:
    if not config.has("DEEPGRAM_API_KEY"):
        raise RuntimeError("Deepgram key not configured")
    check_budget("deepgram_tts_chars")
    model = config.get("DEEPGRAM_TTS_MODEL", TTS_MODEL)
    req = urllib.request.Request(f"https://api.deepgram.com/v1/speak?model={urllib.parse.quote(model)}",
                                 data=json.dumps({"text": text[:1500]}).encode(),
                                 headers={"Authorization": f"Token {config.get('DEEPGRAM_API_KEY')}", "Content-Type": "application/json"})
    t0 = time.time()
    audio = urllib.request.urlopen(req, timeout=60).read()
    _ledger({"provider": "deepgram", "purpose": "text_to_speech", "model": model, "characters": len(text), "latency_s": round(time.time() - t0, 2)})
    return audio
