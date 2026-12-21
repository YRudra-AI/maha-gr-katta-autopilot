"""Marathi voiceover. Providers: ElevenLabs (v3), Google Cloud TTS (Chirp 3 HD), or silent for tests."""
import base64
import os
import subprocess
from pathlib import Path

import requests


def _duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip())


def _elevenlabs(text: str, out: Path, cfg: dict) -> None:
    key = os.environ["ELEVENLABS_API_KEY"]
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID") or cfg["voice"]["elevenlabs"]["voice_id"]
    if not voice_id:
        raise RuntimeError("Set voice.elevenlabs.voice_id in config/channel.yaml or the ELEVENLABS_VOICE_ID secret")
    resp = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        params={"output_format": "mp3_44100_128"},
        headers={"xi-api-key": key, "Content-Type": "application/json"},
        json={"text": text, "model_id": cfg["voice"]["elevenlabs"]["model_id"]},
        timeout=300,
    )
    resp.raise_for_status()
    out.write_bytes(resp.content)


def _google(text: str, out: Path, cfg: dict) -> None:
    key = os.environ["GOOGLE_TTS_API_KEY"]
    g = cfg["voice"]["google"]
    resp = requests.post(
        "https://texttospeech.googleapis.com/v1/text:synthesize",
        params={"key": key},
        json={
            "input": {"text": text},
            "voice": {"languageCode": "mr-IN", "name": g["voice_name"]},
            "audioConfig": {"audioEncoding": "MP3", "speakingRate": g.get("speaking_rate", 1.0)},
        },
        timeout=300,
    )
    resp.raise_for_status()
    out.write_bytes(base64.b64decode(resp.json()["audioContent"]))


def _silent(text: str, out: Path, cfg: dict) -> None:
    # Test-only: silence as long as the narration would roughly take (130 words a minute).
    seconds = max(2.0, len(text.split()) / 130 * 60)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
         "-t", f"{seconds:.2f}", "-c:a", "libmp3lame", "-b:a", "128k", str(out)],
        check=True,
    )


PROVIDERS = {"elevenlabs": _elevenlabs, "google": _google, "silent": _silent}


def speak(text: str, out: Path, cfg: dict) -> float:
    """Writes an MP3 of `text` to `out` and returns its length in seconds."""
    provider = os.environ.get("VOICE_PROVIDER") or cfg["voice"]["provider"]
    PROVIDERS[provider](text, out, cfg)
    return _duration(out)
