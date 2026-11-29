"""Генерирует CHANGELOG.md из version.py. Версии и изменения правим только в version.py."""
import os
from setup import version


def main():
    lines = ["# История изменений Mico AI", "",
             f"Текущая версия: **{version.user_version()}**. Этот файл создан из `version.py` — не правь его вручную.", ""]
    for ver in sorted(version.CHANGELOG, key=version._vt, reverse=True):
        lines.append(f"## {version.CHANGELOG[ver].get('user', ver)}")
        lines += [f"- {c}" for c in version.CHANGELOG[ver]["changes"]]
        lines.append("")
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "CHANGELOG.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("written:", path)


if __name__ == "__main__":
    main()
