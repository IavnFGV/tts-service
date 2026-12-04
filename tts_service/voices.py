from dataclasses import dataclass
from typing import Dict

# Kokoro v1.0 English voices. Id prefix: a = American, b = British; f/m = female/male.
_ACCENTS = {"a": ("American English", "en-us"), "b": ("British English", "en-gb")}
_GENDERS = {"f": "female", "m": "male"}
_KOKORO_ENGLISH_VOICES = (
    "af_alloy", "af_aoede", "af_bella", "af_heart", "af_jessica", "af_kore", "af_nicole",
    "af_nova", "af_river", "af_sarah", "af_sky",
    "am_adam", "am_echo", "am_eric", "am_fenrir", "am_liam", "am_michael", "am_onyx",
    "am_puck", "am_santa",
    "bf_alice", "bf_emma", "bf_isabella", "bf_lily",
    "bm_daniel", "bm_fable", "bm_george", "bm_lewis",
)


@dataclass(frozen=True)
class Voice:
    id: str
    label: str
    lang: str


def _build_voice(voice_id: str) -> Voice:
    accent, lang = _ACCENTS[voice_id[0]]
    name = voice_id.split("_", 1)[1].capitalize()
    return Voice(id=voice_id, label=f"{accent} {name} ({_GENDERS[voice_id[1]]})", lang=lang)


VOICE_CATALOG: Dict[str, Voice] = {voice_id: _build_voice(voice_id) for voice_id in _KOKORO_ENGLISH_VOICES}


class VoiceRegistry:
    def __init__(self, enabled_voice_ids: list[str], default_voice_id: str):
        unknown = [voice_id for voice_id in enabled_voice_ids if voice_id not in VOICE_CATALOG]
        if unknown:
            raise ValueError(f"Unknown voice ids in TTS_ENABLED_VOICE_IDS: {', '.join(unknown)}")

        self.voices = [VOICE_CATALOG[voice_id] for voice_id in enabled_voice_ids]
        self.index = {voice.id: voice for voice in self.voices}

        if default_voice_id not in self.index:
            raise ValueError("TTS_DEFAULT_VOICE_ID must be one of enabled voices")

        self.default_voice_id = default_voice_id

    def get_voice(self, voice_id: str):
        return self.index.get(voice_id)

    def list_serializable(self):
        return [{"id": voice.id, "label": voice.label} for voice in self.voices]
