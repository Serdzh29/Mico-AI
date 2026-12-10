"""Знакомство и зима: вступление Mico Cloud читается, практика в панели, зимняя сцена реже перерисовывается,
первый запуск открывает знакомство, а не чат, и зима охватывает всё окно настроек. Без Windows и Qt: код и числа."""
import ast, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


def _func_source(src, name):
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(src, node)
    raise AssertionError("нет функции " + name)


def _constant(src, name):
    m = re.search(r"^%s\s*=\s*([0-9.]+)" % name, src, re.M)
    assert m, name
    return float(m.group(1))


def test_cloud_intro_is_long_enough_to_read_each_caption():
    ob = read("ui/onboarding.py")
    total = _constant(ob, "CL_INTRO")
    assert total >= 10.0, "вступление короче 10 секунд — подписи не успеют прочитать"
    caps = re.findall(r"\((\d+\.\d),\s*(\d+\.\d),\s*\"", ob[ob.index("CL_CAPTIONS = ("):ob.index("CL_CAPTIONS = (") + 600])
    assert len(caps) == 3, "три подписи: Mico-4, модели, как выбирать"
    for a, b in caps:
        assert float(b) - float(a) >= 2.8, f"подпись {a}–{b} висит меньше 2,8 с"
        assert float(b) <= total, "подпись не должна выходить за конец вступления"
    assert "ПРЕДСТАВЛЯЕМ" in ob, "вступление говорит «представляем», а не просто название"


def test_cloud_card_waits_for_intro_end_and_click_skips_it():
    ob = read("ui/onboarding.py")
    assert "QTimer.singleShot(int((CL_INTRO - .9) * 1000)" in ob
    assert "def _cl_finish_intro" in ob and "def _cl_skip_intro" in ob
    mp = _func_source(ob, "mousePressEvent")
    assert "_cl_in_intro()" in mp and "_cl_skip_intro()" in mp, "щелчок в любом месте пропускает вступление"
    assert "self._cl_placed = False" in ob[ob.index("elif i == S_CLOUD"):ob.index("elif i == S_PRACTICE")]


def test_cap_alpha_fades_in_holds_and_fades_out():
    ob = read("ui/onboarding.py")
    src = _func_source(ob, "_cap_alpha")
    ns = {"_clamp": lambda x, lo=0.0, hi=1.0: max(lo, min(hi, x))}
    exec(src, ns)
    f = ns["_cap_alpha"]
    assert f(3.0, 3.5, 6.9) == 0.0 and f(7.5, 3.5, 6.9) == 0.0, "вне своего времени подпись не видна"
    assert f(4.5, 3.5, 6.9) == 1.0, "держится полной яркостью"
    assert 0.0 < f(3.6, 3.5, 6.9) < 1.0, "появляется плавно"
    assert 0.0 < f(6.8, 3.5, 6.9) < 1.0, "уходит плавно"


def test_practice_scene_is_one_panel_with_rect_buttons_and_example_slot():
    ob = read("ui/onboarding.py")
    assert 'QPushButton#chipBox' in ob and '"chipBox"' in ob, "кнопки практики — прямоугольные, не пилюли"
    assert "def _paint_practice" in ob and "ПРИМЕР НА ЭКРАНЕ" in ob
    assert "Здесь появится результат" in ob, "пока нет команды, справа видно, где появится результат"
    assert "Вкл" in ob and "Выкл" in ob, "переключатель в демонстрации подписан состоянием"


def test_winter_scene_repaints_at_half_rate_and_caches_static_sky():
    ob = read("ui/onboarding.py")
    tick = _func_source(ob, "_tick")
    assert "self._frame % 2" in tick and "S_WINTER" in tick, "зимняя сцена перерисовывается 30 раз в секунду"
    w = read("ui/winter.py")
    assert "def _star_field" in w and "TWINKLE_STARS = 24" in w
    sky = _func_source(w, "_sky_pixmap")
    assert "halo" in sky and "_star_field" in sky, "луна и звёзды уходят в неподвижную картинку неба"
    night = _func_source(w, "draw_winter_night")
    assert "halo" not in night, "в кадре луна больше не рисуется заново"
    assert '_NIGHT["twinkle"]' in night


def test_first_run_opens_setup_not_chat():
    mico = read("mico.py")
    assert 'QTimer.singleShot(9000 if cfg.get("tour_done") else 1500, maybe_tour)' in mico
    assert "onboarding_open" in mico and "onboarding_open[0] = True" in mico
    click = mico[mico.index("    def _blob_clicked():"):mico.index("    blob.clicked.connect(_blob_clicked)")]
    assert "if onboarding_open[0]:" in click.split("\n")[1] + "\n" + click, "пока знакомство открыто, чат не открывается"


def test_winter_settings_cover_whole_window_and_side_card_is_drawn():
    mico = read("mico.py")
    assert "festive=True, gifts_x=None, scene=False" in mico and "light=True" in mico, "в настройках зима: гирлянда и лёгкий снег, без сугробов"
    w = read("ui/winter.py")
    scene = w[w.index("class WinterScene"):w.index("class FestiveLayer")]
    assert "addRoundedRect" in scene and "paint_drifts" in scene, "сцена в меню — ночная открытка со сугробом"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("OK", name)
