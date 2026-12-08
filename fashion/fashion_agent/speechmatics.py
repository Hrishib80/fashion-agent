from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field


class SpeechmaticsError(RuntimeError):
    pass


@dataclass
class SpeechmaticsClient:
    api_key_env: str = "SPEECHMATICS_API_KEY"
    voice: str = "megan"
    timeout_seconds: float = 25.0
    _audio_cache: dict[str, tuple[float, bytes]] = field(default_factory=dict)

    @property
    def configured(self) -> bool:
        return bool(os.getenv(self.api_key_env, "").strip())

    def _key(self) -> str:
        key = os.getenv(self.api_key_env, "").strip()
        if not key:
            raise SpeechmaticsError(f"Set {self.api_key_env} before using speech")
        return key

    def temporary_realtime_key(self) -> str:
        request = urllib.request.Request(
            "https://mp.speechmatics.com/v1/api_keys?type=rt",
            data=json.dumps({"ttl": 60}).encode(),
            headers={"Authorization": f"Bearer {self._key()}", "Content-Type": "application/json"},
            method="POST",
        )
        payload = self._request(request)
        try:
            return json.loads(payload)["key_value"]
        except (KeyError, json.JSONDecodeError) as exc:
            raise SpeechmaticsError("Speechmatics returned an invalid temporary key") from exc

    def synthesize(self, text: str) -> bytes:
        text = " ".join(text.split())[:900]
        cached = self._audio_cache.get(text)
        if cached and time.time() - cached[0] < 600:
            return cached[1]
        request = urllib.request.Request(
            f"https://preview.tts.speechmatics.com/generate/{self.voice}?output_format=wav_16000",
            data=json.dumps({"text": text}).encode(),
            headers={"Authorization": f"Bearer {self._key()}", "Content-Type": "application/json"},
            method="POST",
        )
        audio = self._request(request)
        self._audio_cache[text] = (time.time(), audio)
        if len(self._audio_cache) > 32:
            self._audio_cache.pop(next(iter(self._audio_cache)))
        return audio

    def _request(self, request: urllib.request.Request) -> bytes:
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read(300).decode(errors="replace")
            raise SpeechmaticsError(f"Speechmatics HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise SpeechmaticsError(f"Speechmatics request failed: {exc}") from exc


def spoken_top_two(priorities: list[str]) -> str:
    items = [" ".join(item.split()) for item in priorities if item.strip()][:2]
    if not items:
        items = ["Your recommendation is still being prepared."]
    numbered = " ".join(f"Priority {index}: {item}" for index, item in enumerate(items, 1))
    return f"{numbered} Would you like more details?"
