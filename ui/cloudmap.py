"""Сцена «карта Mico Cloud» из сайта (index_v8.html): вопрос печатается, Mico выбирает модель, пакет летит
к узлу модели, узел загорается, появляется «✓ модель». Здесь только время и состояние сцены, без Qt.
Рисует её onboarding.py. Тексты и порядок моделей взяты с сайта."""
import math

# модели в том же порядке, что на сайте: k — индекс модели, dx/dy — смещение узла от центра карты
NODES = (
    {"k": 0, "name": "Mico-3-Lite", "sub": "быстрые ответы", "dx": -200, "dy": -40, "color": "#ffcfa3"},
    {"k": 1, "name": "Mico-2-Max", "sub": "креатив и тексты", "dx": 200, "dy": -40, "color": "#ffe0b8"},
    {"k": 2, "name": "Mico-3-Pro", "sub": "сложные вопросы", "dx": -200, "dy": 40, "color": "#f2d9a4"},
    {"k": 3, "name": "Mico-4", "sub": "самое трудное", "dx": 200, "dy": 40, "color": "#f0a98c"},
)

# примеры с сайта. Mico-4 идёт первым: его узел загорается как раз под подписью «Mico-4 — новое поколение»
EXAMPLES = (
    {"k": 3, "q": "Докажи, что корень из двух иррационален"},
    {"k": 0, "q": "Сколько будет 17 × 23?"},
    {"k": 1, "q": "Напиши короткий стих про осень"},
    {"k": 2, "q": "Объясни простыми словами, как работает Wi-Fi"},
)

ROUTE_TEXT = "Выбираю лучшую модель…"
TYPE_STEP = 0.03        # секунд на букву вопроса
ROUTE_DELAY = 0.3       # пауза после вопроса до «Выбираю…»
ROUTE_LEN = 0.5
FLY_LEN = 0.9           # пакет летит от центра к узлу
LIT_LEN = 0.35          # узел загорается
BADGE_DELAY = 0.3
BADGE_LEN = 0.4
HOLD = 1.2              # пауза с отметкой перед следующим примером


def _seg(t, a, b):
    """Линейная доля от a до b, зажатая в 0…1."""
    return min(1.0, max(0.0, (t - a) / (b - a)))


def ease(u):
    """Плавный старт и плавный финиш (как на сайте)."""
    return 4 * u * u * u if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def _timeline(ex):
    typing_end = len(ex["q"]) * TYPE_STEP
    r0 = typing_end + ROUTE_DELAY
    f0 = r0 + ROUTE_LEN
    f1 = f0 + FLY_LEN
    lit0 = f1
    badge0 = lit0 + BADGE_DELAY
    total = badge0 + BADGE_LEN + HOLD
    return {"typing_end": typing_end, "r0": r0, "f0": f0, "f1": f1, "lit0": lit0, "badge0": badge0, "total": total}


def node_of(k):
    return next(n for n in NODES if n["k"] == k)


def scene(t, examples=EXAMPLES):
    """Состояние сцены в момент t (сек от начала карты) или None до начала. Примеры идут по кругу."""
    if t < 0 or not examples:
        return None
    cycle = sum(_timeline(ex)["total"] for ex in examples)
    tt = t % cycle
    for ex in examples:
        tl = _timeline(ex)
        if tt < tl["total"]:
            break
        tt -= tl["total"]
    lt = tt
    q = ex["q"]
    lit = _seg(lt, tl["lit0"], tl["lit0"] + LIT_LEN)
    route_a = _seg(lt, tl["r0"], tl["r0"] + 0.3) * (1.0 - _seg(lt, tl["lit0"] - 0.1, tl["lit0"]))
    badge = _seg(lt, tl["badge0"], tl["badge0"] + BADGE_LEN)
    return {
        "k": ex["k"],
        "question": q,
        "q_chars": min(len(q), int(lt / TYPE_STEP)),
        "typing": lt < tl["typing_end"],
        "route_a": route_a,
        "route_text": ROUTE_TEXT,
        "flying": tl["f0"] <= lt < tl["f1"],
        "fly": ease(_seg(lt, tl["f0"], tl["f1"])),
        "lit": lit,
        "badge": badge,
        "model": node_of(ex["k"])["name"],
    }
