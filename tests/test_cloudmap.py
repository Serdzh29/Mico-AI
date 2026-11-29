"""Сцена карты Mico Cloud: порядок примеров, печать вопроса, полёт пакета, подсветка Mico-4. Без Qt."""
import os as _os, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ui import cloudmap as cm


def test_nothing_before_start():
    assert cm.scene(-0.1) is None


def test_mico4_goes_first_and_is_lit_under_its_caption():
    st = cm.scene(0.0)
    assert st["k"] == 3 and st["model"] == "Mico-4"
    lit_time = cm._timeline(cm.EXAMPLES[0])["lit0"] + cm.LIT_LEN
    assert 5.0 < 2.4 + lit_time < 6.5      # карта стартует в 2,4 с; подпись «Mico-4» висит 3,4–6,3 с


def test_question_is_typed_letter_by_letter():
    early = cm.scene(0.3)
    later = cm.scene(0.9)
    assert 0 < early["q_chars"] < len(early["question"])
    assert later["q_chars"] > early["q_chars"]
    assert early["typing"] is True


def test_packet_flies_then_node_lights_up():
    tl = cm._timeline(cm.EXAMPLES[0])
    mid = (tl["f0"] + tl["f1"]) / 2
    st = cm.scene(mid)
    assert st["flying"] and 0 < st["fly"] < 1
    done = cm.scene(tl["lit0"] + cm.LIT_LEN + 0.01)
    assert not done["flying"] and done["lit"] == 1.0 and done["badge"] >= 0


def test_scene_loops_over_all_examples():
    cycle = sum(cm._timeline(ex)["total"] for ex in cm.EXAMPLES)
    assert cm.scene(0.2)["k"] == cm.scene(cycle + 0.2)["k"]
    seen = {cm.scene(t)["k"] for t in [i * 0.5 for i in range(int(cycle * 2))]}
    assert seen == {0, 1, 2, 3}


def test_ease_is_smooth_and_bounded():
    vals = [cm.ease(i / 20) for i in range(21)]
    assert vals[0] == 0 and abs(vals[-1] - 1) < 1e-9
    assert all(a <= b for a, b in zip(vals, vals[1:]))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
    print("OK cloud map")
