"""Проверки Skills Studio и интеграции с агентным циклом без Windows/облака."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import skills_studio as S


def test_save_list_run_and_delete():
    cfg = {"user_skills": []}
    item = S.save(cfg, "Начать разработку", "Рабочий старт", "Открой папку проекта\nОткрой GitHub")
    assert item["id"] == "начать-разработку"
    assert len(S.all_skills(cfg)) == 1
    assert S.parse_list("мои навыки")
    assert S.parse_run("запусти навык «Начать разработку»") == "Начать разработку"
    assert "1. Открой папку проекта" in S.execution_prompt(item)
    assert S.delete(cfg, item["id"])
    assert not S.all_skills(cfg)


def test_validation_limits_and_no_code():
    cfg = {}
    try:
        S.save(cfg, "Пустой", "", [])
    except ValueError:
        pass
    else:
        raise AssertionError("пустой навык не должен сохраняться")
    try:
        S.save(cfg, "Сценарий", "", "```python\nprint(1)\n```")
    except ValueError:
        pass
    else:
        raise AssertionError("кодовые блоки запрещены")


def test_duplicate_names_are_rejected():
    cfg = {"user_skills": []}
    S.save(cfg, "Проверка", "", ["Открой блокнот"])
    try:
        S.save(cfg, "Проверка", "", ["Открой браузер"])
    except ValueError:
        pass
    else:
        raise AssertionError("дубликаты должны отклоняться")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok ", name)
    print("OK mico_upgrade_skills")
