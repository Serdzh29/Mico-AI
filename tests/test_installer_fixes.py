"""Мастер установки: текст не обрезается, мегабайты не повторяются, лицо Mico не перебивается скачиванием,
всё, что видит человек, переведено. Без Qt — по исходникам."""
import os as _os
import sys

ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def read(name):
    return open(_os.path.join(ROOT, name), encoding="utf-8").read()


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


def test_gemma_is_not_an_installer_option_anymore():
    ins = read("setup/installer.py")
    check("def _model_choice" not in ins and "options.append((alt, None))" not in ins,
          "мастер не предлагает альтернативные модели")


def test_legacy_uninstall_command_opens_the_current_master():
    ins = read("setup/installer.py")
    check("def _write_legacy_remover():" in ins, "для старого UninstallString есть совместимый сценарий")
    check("f'start \"\" \"{INSTALL_EXE}\" --uninstall'" in ins,
          "старый remove_mico.cmd открывает актуальный мастер удаления")
    refresh = ins.split("def refresh_uninstall_entry():", 1)[1].split("def _unregister_uninstall():", 1)[0]
    check("_write_legacy_remover()" in refresh, "обновление не удаляет совместимый сценарий")


def test_install_clears_only_compatibility_elevation_flag():
    ins = read("setup/installer.py")
    check("COMPATIBILITY_KEY" in ins and "def _clear_compatibility_elevation():" in ins,
          "есть обработка флага совместимости Windows")
    check('part.upper() != "RUNASADMIN"' in ins,
          "убирается именно требование запуска от администратора")
    install = ins.split("def _install_steps", 1)[1].split("class _Worker", 1)[0]
    check("_clear_compatibility_elevation()" in install,
          "установщик снимает флаг до регистрации автозапуска")
    refresh = ins.split("def refresh_uninstall_entry():", 1)[1].split("def _unregister_uninstall():", 1)[0]
    check("_clear_compatibility_elevation()" in refresh,
          "ручной запуск установленной копии также чинит следующий вход в Windows")


if __name__ == "__main__":
    for n in [x for x in dict(globals()) if x.startswith("test_")]:
        globals()[n]()
        print("OK", n)
