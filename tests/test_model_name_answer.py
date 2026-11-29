"""Ответ на вопрос о модели: называем настоящую модель из настроек. Без Qt и сети."""
import os as _os, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import modelname
from llm import cloud


def test_question_detection():
    assert modelname.is_question("какая модель используется в этом чате")
    assert modelname.is_question("ты на какой модели работаешь")
    assert not modelname.is_question("какая модель телефона лучше")


def test_cloud_answer_names_chosen_model():
    cfg = {"llm_backend": cloud.PROVIDERS[0], "cloud_model": "ultra35"}
    cloud.LAST.update({"mode": "", "model": "", "downgraded": False})
    assert modelname.answer("какая модель в этом чате", cfg).startswith("Сейчас в этом чате отвечает Mico-3.5-Ultra")


def test_downgrade_is_reported():
    cfg = {"llm_backend": cloud.PROVIDERS[0], "cloud_model": "mico4"}
    cloud.LAST.update({"mode": "pro3", "model": "Mico-3-Pro", "downgraded": True})
    assert "Mico-3-Pro" in modelname.answer("какая модель сейчас отвечает", cfg)
    cloud.LAST.update({"mode": "", "model": "", "downgraded": False})


def test_non_model_question_returns_none():
    assert modelname.answer("как настроить голос", {"llm_backend": "local"}) is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
    print("OK model name answer")
