import hashlib
import io
import wave

import numpy as np
import pytest

from tts_service.model_files import ModelFile, ensure_file
from tts_service.synth import clamp_speed, write_wav
from tts_service.voices import VOICE_CATALOG, VoiceRegistry


def test_catalog_maps_accent_to_language_and_label():
    assert VOICE_CATALOG["af_heart"].lang == "en-us"
    assert VOICE_CATALOG["bm_george"].lang == "en-gb"
    assert VOICE_CATALOG["af_heart"].label == "American English Heart (female)"
    assert VOICE_CATALOG["bm_george"].label == "British English George (male)"


def test_registry_rejects_unknown_and_old_piper_ids():
    with pytest.raises(ValueError):
        VoiceRegistry(["af_heart", "en_US_ryan"], "af_heart")


@pytest.mark.parametrize("speed, expected", [(0.1, 0.5), (1.0, 1.0), (1.5, 1.5), (5.0, 2.0)])
def test_speed_is_clamped_to_kokoro_range(speed, expected):
    assert clamp_speed(speed) == expected


def test_write_wav_produces_mono_16bit(tmp_path):
    path = tmp_path / "out.wav"
    write_wav(path, np.array([0.0, 0.5, -2.0], dtype=np.float32), 24000)
    with wave.open(str(path)) as wav_file:
        assert (wav_file.getnchannels(), wav_file.getsampwidth(), wav_file.getframerate()) == (1, 2, 24000)
        assert wav_file.getnframes() == 3


def _opener(payload: bytes):
    def open_url(url, timeout):
        return io.BytesIO(payload)
    return open_url


def test_ensure_file_downloads_and_verifies(tmp_path):
    payload = b"model-bytes"
    model = ModelFile("m.onnx", hashlib.sha256(payload).hexdigest())
    path = ensure_file(tmp_path, model, opener=_opener(payload))
    assert path.read_bytes() == payload
    # A present file is reused without downloading.
    assert ensure_file(tmp_path, model, opener=None) == path


def test_ensure_file_rejects_checksum_mismatch(tmp_path):
    model = ModelFile("m.onnx", "0" * 64)
    with pytest.raises(RuntimeError):
        ensure_file(tmp_path, model, opener=_opener(b"tampered"))
    assert list(tmp_path.iterdir()) == []
