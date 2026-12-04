from __future__ import annotations

import asyncio
import tempfile
import threading
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro

from .audio import convert_wav_to_ogg
from .config import Settings
from .model_files import KOKORO_MODEL, KOKORO_VOICES, ensure_file
from .voices import Voice, VoiceRegistry

# kokoro-onnx accepts speed only in this range.
MIN_SPEED = 0.5
MAX_SPEED = 2.0


def clamp_speed(speed: float) -> float:
    return min(max(float(speed), MIN_SPEED), MAX_SPEED)


def write_wav(path: Path, samples: np.ndarray, sample_rate: int) -> None:
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm.tobytes())


class SynthesizerAdapter:
    def __init__(self, settings: Settings, registry: VoiceRegistry):
        self.settings = settings
        self.registry = registry
        self.semaphore = asyncio.Semaphore(settings.max_concurrent_synthesis)
        self.executor = ThreadPoolExecutor(max_workers=settings.max_concurrent_synthesis)
        self._kokoro: Kokoro | None = None
        self._load_lock = threading.Lock()

    async def synthesize_ogg(self, text: str, voice_id: str, speed: float = 1.0) -> bytes:
        voice = self.registry.get_voice(voice_id)
        if voice is None:
            raise ValueError("unknown voice")

        async with self.semaphore:
            loop = asyncio.get_running_loop()
            return await asyncio.wait_for(
                loop.run_in_executor(self.executor, self._render, voice, text, speed),
                timeout=self.settings.synthesis_timeout_sec,
            )

    def _render(self, voice: Voice, text: str, speed: float) -> bytes:
        samples, sample_rate = self._get_kokoro().create(
            text, voice=voice.id, speed=clamp_speed(speed), lang=voice.lang
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            wav_path = Path(tmpdir) / "output.wav"
            ogg_path = Path(tmpdir) / "output.ogg"
            write_wav(wav_path, samples, sample_rate)
            convert_wav_to_ogg(wav_path, ogg_path)
            return ogg_path.read_bytes()

    def _get_kokoro(self) -> Kokoro:
        with self._load_lock:
            if self._kokoro is None:
                model_path = ensure_file(self.settings.voice_dir, KOKORO_MODEL)
                voices_path = ensure_file(self.settings.voice_dir, KOKORO_VOICES)
                self._kokoro = Kokoro(str(model_path), str(voices_path))
            return self._kokoro

    def prefetch_models(self) -> None:
        self._get_kokoro()
