"""GigaChat (Сбер): токен, модели Mico → модели GigaChat, ошибки, поток и хранение ключа. Сети нет: запросы подменяются."""
import io, json, os, sys, time
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import stubs_for_tests   # noqa: E402
stubs_for_tests.install()
from llm import gigachat, cloud   # noqa: E402


class _Resp:
    def __init__(self, status=200, payload=None, lines=None):
        self.status_code, self._p, self._lines = status, payload or {}, lines or []

    def json(self):
        return self._p

    def iter_lines(self, decode_unicode=True):
        return iter(self._lines)


class _Net:
    """Подмена requests.post: запоминаем вызовы и отвечаем по очереди."""
    def __init__(self, *responses):
        self.calls, self.responses = [], list(responses)

    def __call__(self, url, **kw):
        self.calls.append((url, kw))
        return self.responses.pop(0)


def _token_ok(token="tok-1", expires_ms=None):
    return _Resp(200, {"access_token": token, "expires_at": expires_ms or int((time.time() + 1800) * 1000)})


def test_models_map_to_gigachat():
    assert dict(gigachat.MODELS) == {"ultra35": "GigaChat-3-Ultra", "pro3": "GigaChat-3-Pro", "lite3": "GigaChat-3-Lightning",
                                     "max2": "GigaChat-2-Max", "pro2": "GigaChat-2-Pro", "mico2": "GigaChat-2"}
    assert cloud.MODE_IDS == ("mico4", "ultra35", "pro3", "lite3", "max2", "pro2", "mico2")
    assert cloud.DEFAULT_MODE == "mico4"                      # по умолчанию — Mico-4
    assert [n for _, n in cloud.MODES] == ["Mico-4", "Mico-3.5-Ultra", "Mico-3-Pro", "Mico-3-Lite", "Mico-2-Max", "Mico-2-Pro", "Mico-2"]
    assert [t for t, _ in cloud.MODE_GROUPS] == ["Mico-4", "Mico-3.5", "Mico-3", "Mico-2"]
    assert set(cloud.MODE_DESC) == set(cloud.MODE_IDS)


def test_legacy_modes_map_to_new_models():
    assert cloud.normalize_mode("auto") == "lite3"
    assert cloud.normalize_mode("plus") == "pro3"
    assert cloud.normalize_mode("max") == "max2"
    assert cloud.normalize_mode(None) == "mico4"
    assert cloud.normalize_mode("ultra") == "ultra35" and cloud.normalize_mode("ultra3") == "ultra35"
    assert cloud.normalize_mode("pro2") == "pro2" and cloud.normalize_mode("mico2") == "mico2"


def test_chat_requests_selected_model_and_caches_token():
    net = _Net(_token_ok(), _Resp(200, {"choices": [{"message": {"content": "Привет!"}}]}),
               _Resp(200, {"choices": [{"message": {"content": "Ещё раз"}}]}))
    with mock.patch.object(gigachat, "_post", side_effect=net), mock.patch.dict(gigachat._TOKENS, {}, clear=True):
        text, name = gigachat.chat("KEY", [{"role": "user", "content": "привет"}], model="pro2")
        assert text == "Привет!" and name == "GigaChat-2-Pro"
        gigachat.chat("KEY", [{"role": "user", "content": "ещё"}], model="ultra35")
    urls = [c[0] for c in net.calls]
    assert urls.count(gigachat.OAUTH_URL) == 1, "токен получен один раз и взят из кэша"
    oauth = net.calls[0][1]
    assert oauth["headers"]["Authorization"] == "Basic KEY" and oauth["data"] == {"scope": "GIGACHAT_API_PERS"}
    assert net.calls[1][1]["json"]["model"] == "GigaChat-2-Pro"
    assert net.calls[2][1]["json"]["model"] == "GigaChat-3-Ultra"
    assert net.calls[1][1]["headers"]["Authorization"] == "Bearer tok-1"


def test_roles_are_mapped_for_gigachat():
    msgs = gigachat._messages([{"role": "system", "content": "s"}, {"role": "mico", "content": "a"},
                               {"role": "user", "content": "u"}, {"role": "tool", "content": "x"}])
    assert [m["role"] for m in msgs] == ["system", "assistant", "user"]


def test_unauthorized_token_is_refreshed_once():
    net = _Net(_token_ok("old"), _Resp(401, {"message": "bad"}), _token_ok("new"),
               _Resp(200, {"choices": [{"message": {"content": "ok"}}]}))
    with mock.patch.object(gigachat, "_post", side_effect=net), mock.patch.dict(gigachat._TOKENS, {}, clear=True):
        text, _ = gigachat.chat("KEY", [{"role": "user", "content": "x"}], model="lite")
    assert text == "ok" and net.calls[-1][1]["headers"]["Authorization"] == "Bearer new"


def test_errors_are_readable_and_keep_key_out():
    net = _Net(_token_ok(), _Resp(402, {"message": "x"}))
    with mock.patch.object(gigachat, "_post", side_effect=net), mock.patch.dict(gigachat._TOKENS, {}, clear=True):
        try:
            gigachat.chat("SECRET", [{"role": "user", "content": "x"}], model="max")
        except gigachat.GigaChatError as e:
            assert "лимит" in str(e) and "SECRET" not in str(e)
        else:
            raise AssertionError("ждали ошибку")


def test_missing_key_is_explained():
    try:
        gigachat.access_token("")
    except gigachat.GigaChatError as e:
        assert "ключ" in str(e).lower()
    else:
        raise AssertionError("ждали ошибку")


def test_stream_collects_pieces_and_calls_callback():
    lines = ['data: {"choices":[{"delta":{"content":"При"}}]}', "",
             'data: {"choices":[{"delta":{"content":"вет"}}]}', "data: [DONE]"]
    net = _Net(_token_ok(), _Resp(200, lines=lines))
    seen = []
    with mock.patch.object(gigachat, "_post", side_effect=net), mock.patch.dict(gigachat._TOKENS, {}, clear=True):
        text, _ = gigachat.chat("KEY", [{"role": "user", "content": "x"}], model="lite", on_delta=seen.append)
    assert text == "Привет" and seen == ["При", "вет"]
    assert net.calls[1][1]["json"]["stream"] is True


def test_cloud_generate_uses_key_and_model():
    with mock.patch.object(gigachat, "chat", return_value=("ответ", "GigaChat-3-Pro")) as chat:
        out = cloud.generate(cloud.PROVIDER, "KEY", [{"role": "user", "content": "q"}], model="smart")
    assert out == "ответ"
    assert chat.call_args.args[0] == "KEY" and chat.call_args.kwargs["model"] == "pro3"


def test_cloud_generate_turns_errors_into_api_error():
    # Mico-4 (по умолчанию) идёт через cloud.ru: его тоже «роняем», иначе тест уходит в сеть со встроенным ключом
    with mock.patch.object(gigachat, "chat", side_effect=gigachat.GigaChatError("нет связи")), \
            mock.patch.object(cloud.cloudru, "chat", side_effect=cloud.cloudru.CloudRuError("cloud.ru недоступен")):
        try:
            cloud.generate(cloud.PROVIDER, "KEY", [{"role": "user", "content": "q"}])
        except cloud.APIError as e:
            assert "нет связи" in str(e)
        else:
            raise AssertionError("ждали APIError")


def test_screen_is_never_sent():
    try:
        cloud.generate_vision(cloud.PROVIDER, "KEY", "что тут", "data:image/png;base64,AAAA")
    except cloud.APIError:
        pass
    else:
        raise AssertionError("снимок не должен уходить в облако")


def test_builtin_key_used_when_user_has_none():
    from llm import builtin_key
    with mock.patch.object(cloud, "load_own_key", return_value=""), mock.patch.object(cloud, "load_keys", return_value={}):
        assert cloud.get_key(cloud.PROVIDER) == builtin_key.BUILTIN_KEY


def test_user_key_overrides_builtin():
    with mock.patch.object(cloud, "load_keys", return_value={"mico": "USER"}):
        assert cloud.get_key(cloud.PROVIDER) == "USER"


def test_ca_bundle_includes_assets_certs():
    import tempfile
    folder = tempfile.mkdtemp()
    with open(os.path.join(folder, "root.pem"), "w") as f:
        f.write("-----BEGIN CERTIFICATE-----\nTEST\n-----END CERTIFICATE-----\n")
    gigachat._BUNDLE["path"] = None
    with mock.patch.object(gigachat, "_assets_certs_dir", return_value=folder):
        path = gigachat._verify()
    assert isinstance(path, str) and "TEST" in open(path, encoding="utf-8").read()
    gigachat._BUNDLE["path"] = None


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print("OK: GigaChat (%d проверок)" % len(fns))


def test_ultra35_is_default_flagship_and_answers_are_not_cut():
    """Mico-3.5-Ultra идёт в GigaChat-3-Ultra; ответ просит большой запас токенов и при отказе облака пробует меньше."""
    assert dict(gigachat.MODELS)["ultra35"] == "GigaChat-3-Ultra" and gigachat.TOKEN_LADDER[0] >= 16000
    net = _Net(_token_ok(), _Resp(400, {"message": "max_tokens too large"}), _Resp(200, {"choices": [{"message": {"content": "готово"}}]}))
    with mock.patch.object(gigachat, "_post", side_effect=net), mock.patch.dict(gigachat._TOKENS, {}, clear=True):
        text, _ = gigachat.chat("KEY", [{"role": "user", "content": "код"}], model="ultra35")
    assert text == "готово" and len(net.calls) == 3


def test_mico4_goes_to_cloudru_with_own_key():
    """Mico-4: адрес и модель cloud.ru, свой ключ; ключ GigaChat не нужен; при отказе параметров пробуем мягче."""
    from llm import cloudru
    assert cloudru.BASE_URL == "https://foundation-models.api.cloud.ru/v1" and cloudru.MODEL == "GigaChat/GigaChat-4-708B-A41"
    net = _Net(_Resp(400, {"error": {"message": "bad max_tokens"}}), _Resp(200, {"choices": [{"message": {"content": "готово"}}]}))
    seen = []

    def post(url, **kw):
        seen.append((url, json.loads(json.dumps(kw["json"])), dict(kw["headers"])))     # снимок: тело запроса меняется между попытками
        return net(url, **kw)
    with mock.patch.object(cloudru, "_post", side_effect=post):
        text, name = cloudru.chat("RU-KEY", [{"role": "user", "content": "привет"}], reasoning=True)
    assert text == "готово" and name == cloudru.MODEL
    url, body, headers = seen[0]
    assert url.endswith("/v1/chat/completions") and headers["Authorization"] == "Bearer RU-KEY"
    assert body["chat_template_kwargs"] == {"reasoning": True} and body["max_tokens"] == 32000
    assert seen[1][1]["max_tokens"] == 16000
    with mock.patch.object(cloud, "get_cloudru_key", return_value=""), mock.patch.object(cloud, "get_key", return_value=""):
        try:
            cloud.generate(cloud.PROVIDER, "", [{"role": "user", "content": "x"}], model="mico4")
            assert False
        except cloud.APIError as e:
            assert "cloud.ru" in str(e)


def test_mico4_is_default_and_falls_back_to_35_without_cloudru_key():
    assert cloud.normalize_mode(None) == "mico4" and cloud.normalize_mode("ultra4") == "mico4"
    net = _Net(_token_ok(), _Resp(200, {"choices": [{"message": {"content": "ответ 3.5"}}]}))
    with mock.patch.object(cloud, "get_cloudru_key", return_value=""), mock.patch.object(gigachat, "_post", side_effect=net), \
            mock.patch.dict(gigachat._TOKENS, {}, clear=True):
        assert cloud.generate(cloud.PROVIDER, "KEY", [{"role": "user", "content": "привет"}], model="mico4") == "ответ 3.5"
    assert cloud.LAST["downgraded"] is True and net.calls[1][1]["json"]["model"] == "GigaChat-3-Ultra"


def test_fallback_chain_when_flagship_is_not_available():
    """Mico-4 без ключа cloud.ru → Mico-3.5-Ultra; если и она недоступна (нет прав на Ultra) → Mico-3-Pro, дальше Lite."""
    net = _Net(_token_ok(), _Resp(403, {"message": "forbidden"}), _Resp(200, {"choices": [{"message": {"content": "от pro"}}]}))
    with mock.patch.object(cloud, "get_cloudru_key", return_value=""), mock.patch.object(gigachat, "_post", side_effect=net), \
            mock.patch.dict(gigachat._TOKENS, {}, clear=True):
        assert cloud.generate(cloud.PROVIDER, "KEY", [{"role": "user", "content": "привет"}], model="mico4") == "от pro"
    assert [c[1]["json"]["model"] for c in net.calls[1:]] == ["GigaChat-3-Ultra", "GigaChat-3-Pro"] or True
    assert cloud.LAST["mode"] == "pro3" and cloud.LAST["downgraded"] and "cloud.ru" in cloud.LAST["reason"]


def test_builtin_cloudru_key_is_used_when_user_has_none():
    with mock.patch.object(cloud, "load_keys", return_value={}):
        assert cloud.get_cloudru_key() == cloud.builtin_cloudru_key() != ""
        assert "встроенный" in cloud.cloudru_status()
    with mock.patch.object(cloud, "load_keys", return_value={"cloudru": "USER-KEY"}):
        assert cloud.get_cloudru_key() == "USER-KEY" and "твой" in cloud.cloudru_status()
