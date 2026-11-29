"""Голоса Coqui TTS: каталог, определение языка, нарезка текста, путь модели. Без сети, без PyTorch и без Windows."""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_sys.path.insert(0, ROOT)
from voice import models as M
from voice.tts import CoquiXTTS


def test_catalog_has_male_and_female_coqui_voices():
    genders = [v["gender"] for v in M.COQUI_VOICES.values()]
    assert genders.count("ж") >= 3 and genders.count("м") >= 3
    assert all(k in M.VOICES and M.is_coqui_voice(k) for k in M.COQUI_VOICES)
    assert M.coqui_speaker("coqui_andrew") == "Andrew Chipper"
    assert M.coqui_speaker("irina") is None


def test_coqui_voices_have_unique_titles_and_do_not_touch_piper_paths():
    titles = [v["title"] for v in M.VOICES.values()]
    assert len(titles) == len(set(titles))
    assert M.paths("coqui_viktor") == (None, None)


def test_language_is_chosen_by_text():
    assert CoquiXTTS.language_of("Привет, как дела?") == "ru"
    assert CoquiXTTS.language_of("Hello there") == "en"


def test_split_text_keeps_chunks_short_and_loses_nothing():
    text = "Это длинное предложение, " * 30 + "конец."
    parts = CoquiXTTS.split_text(text)
    assert all(len(p) <= CoquiXTTS.MAX_CHARS for p in parts)
    assert " ".join(parts).split() == text.split()
    assert CoquiXTTS.split_text("") == []


def test_not_installed_until_model_file_exists():
    assert M.is_installed("coqui_claribel") == _os.path.isfile(_os.path.join(M.coqui_model_path(), "model.pth"))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("test_coqui_voices: все проверки прошли")
