"""Download and verify the Kokoro model files into the persisted model directory."""
from __future__ import annotations

import hashlib
import logging
import urllib.request
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger("tts_service")

_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"


@dataclass(frozen=True)
class ModelFile:
    name: str
    sha256: str

    @property
    def url(self) -> str:
        return f"{_RELEASE}/{self.name}"


KOKORO_MODEL = ModelFile(
    "kokoro-v1.0.fp16.onnx", "c1610a859f3bdea01107e73e50100685af38fff88f5cd8e5c56df109ec880204"
)
KOKORO_VOICES = ModelFile(
    "voices-v1.0.bin", "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"
)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_file(model_dir: Path, model_file: ModelFile, *, opener=urllib.request.urlopen) -> Path:
    """Return the verified local file, downloading it once if it is missing."""
    target = model_dir / model_file.name
    if target.exists():
        return target
    model_dir.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    logger.info("Downloading %s", model_file.url)
    with opener(model_file.url, timeout=60) as response, partial.open("wb") as handle:
        while chunk := response.read(1 << 20):
            handle.write(chunk)
    actual = sha256_of(partial)
    if actual != model_file.sha256:
        partial.unlink()
        raise RuntimeError(f"Checksum mismatch for {model_file.name}: {actual}")
    partial.rename(target)
    return target
