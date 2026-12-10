"""Пересобирает мультиразмерный assets/mico.ico строго из статического assets/mico.png (без перерисовки живого Blob).

Запуск (на Windows, из папки проекта):  python tools/export_icon.py"""
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    out = os.path.join(HERE, "assets")
    src = os.path.join(out, "mico.png")
    dst = os.path.join(out, "mico.ico")
    if not os.path.exists(src):
        print("Не найден assets/mico.png")
        return 1
    img = Image.open(src).convert("RGBA")
    img.save(dst, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("Готово: assets/mico.ico обновлён из assets/mico.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
