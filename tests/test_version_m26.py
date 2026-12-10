"""Новая схема версий M26.10.24: текущий номер, сравнение со старыми, теги GitHub, журнал изменений."""
import os as _os
import sys

ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from setup import updatecheck as U   # noqa: E402
from setup import version as V   # noqa: E402


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


def test_current_version_has_changelog():
    check(V.APP_VERSION in V.CHANGELOG and V.CHANGELOG[V.APP_VERSION]["changes"], "журнал для текущей версии есть")
    check(V.CHANGELOG[V.APP_VERSION]["user"] == V.USER_VERSION, "номер для людей у текущей версии совпадает")


def test_user_numbers_are_unique():
    users = [e.get("user") for e in V.CHANGELOG.values() if e.get("user")]
    dup = sorted({u for u in users if users.count(u) > 1})
    check(not dup, f"один номер для людей у разных выпусков: {dup}")


def test_m_version_is_newer_than_old_dated_versions():
    check(U.is_newer("M26.10.24", "2026.10.2301"), "M26.10.24 новее 2026.10.2301")
    check(U.is_newer("M26.10.24", "2026.10.1231"), "новее старых выпусков")
    check(not U.is_newer("2026.10.2301", "M26.10.24"), "старый номер не предлагаем вместо нового")


def test_several_releases_per_day_and_next_day_order():
    check(U.is_newer("M26.10.24.2", "M26.10.24"), "второй выпуск за день новее первого")
    check(U.is_newer("M26.10.25", "M26.10.24.2"), "следующий день новее всех за предыдущий")
    check(not U.is_newer("M26.10.24", "M26.10.24"), "та же версия — не предлагаем")


def test_github_tags_in_new_scheme_are_recognised():
    check(U.version_of("vM26.10.24") == "M26.10.24", U.version_of("vM26.10.24"))
    check(U.version_of("M26.10.24.2") == "M26.10.24.2")
    check(U.version_of("release-M26") is None, "мусор не принимаем")
    check(U.version_of("v2026.10.1231") == "2026.10.1231", "старые теги работают")


def test_changelog_file_is_generated_from_version_py():
    md = open(_os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    check(f"**{V.USER_VERSION}**" in md and f"## {V.USER_VERSION}" in md and "## 1129" in md and "## 1128" in md
          and V.APP_VERSION not in md and md.count(f"## {V.USER_VERSION}\n") == 1, "CHANGELOG.md обновлён, без буквы M")


if __name__ == "__main__":
    for _name, _fn in list(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            _fn()
            print("ok", _name)
    print("OK version")
