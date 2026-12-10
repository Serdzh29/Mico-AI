"""PC Doctor использует только чтение показателей и форматирует отчёт."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import pcdoctor as P


class Obj:
    pass
class FakePS:
    @staticmethod
    def cpu_percent(interval=0): return 12
    @staticmethod
    def virtual_memory():
        x=Obj(); x.percent=45; x.used=4*1024**3; x.total=16*1024**3; return x
    @staticmethod
    def swap_memory():
        x=Obj(); x.percent=4; x.used=1; x.total=100; return x
    @staticmethod
    def disk_usage(path):
        x=Obj(); x.free=50*1024**3; x.total=100*1024**3; return x
    @staticmethod
    def boot_time(): return 1000
    @staticmethod
    def sensors_battery(): return None
    @staticmethod
    def process_iter(attrs): return []


def test_command_parser():
    assert P.command("проверь мой компьютер")
    assert P.command("PC Doctor")
    assert not P.command("почини компьютер автоматически")


def test_scan_and_read_only_report():
    report = P.scan(FakePS, disk_paths=["C:\\"], now=2000)
    assert report["overall"] == "ok"
    assert any(x["id"] == "cpu" for x in report["checks"])
    text = P.format_report(report)
    assert "не закрывает программы" in text


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok ", name)
    print("OK mico_upgrade_pcdoctor")
