"""The Ollama client against a fake server."""

import json

import httpx
import pytest

from uae_rag.ollama import ModelNotInstalledError, ModelUnavailableError, OllamaClient
from uae_rag.settings import load_prompt, load_settings

SETTINGS = load_settings()


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("uae_rag.ollama.time.sleep", lambda seconds: None)


def client(*answers: httpx.Response | Exception) -> tuple[OllamaClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        answer = answers[min(len(seen), len(answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer

    return OllamaClient(SETTINGS, httpx.MockTransport(handle)), seen


def test_chat_sends_the_settings_and_schema() -> None:
    model, seen = client(httpx.Response(200, json={"message": {"content": "{}"}, "eval_count": 3}))
    assert model.chat([{"role": "user", "content": "hi"}], {"type": "object"}).eval_count == 3
    body = json.loads(seen[0].content)
    assert body["format"] == {"type": "object"}
    assert (body["think"], body["stream"]) == (False, False)
    options = body["options"]
    assert options["num_ctx"] == SETTINGS.context_tokens
    # Left out, each of these would silently take the default of the model file or of Ollama.
    for name in ("top_k", "top_p", "min_p", "repeat_penalty", "frequency_penalty"):
        assert options[name] == getattr(SETTINGS, name)


def test_server_error_is_tried_again() -> None:
    model, seen = client(
        httpx.Response(500), httpx.Response(200, json={"message": {"content": "ok"}})
    )
    assert model.chat([], {}).message.content == "ok"
    assert len(seen) == 2


@pytest.mark.parametrize(
    ("answer", "requests"),
    [
        (httpx.ConnectError("refused"), SETTINGS.retries + 1),
        (httpx.Response(404), 1),
        (httpx.Response(200, text="not json"), 1),
    ],
)
def test_failures_become_one_error(answer: httpx.Response | Exception, requests: int) -> None:
    model, seen = client(answer)
    with pytest.raises(ModelUnavailableError):
        model.chat([], {})
    assert len(seen) == requests


def test_digest_needs_the_installed_model() -> None:
    tags = {"models": [{"name": SETTINGS.model, "digest": "0123456789abcdef"}]}
    assert client(httpx.Response(200, json=tags))[0].model_digest() == "0123456789ab"
    with pytest.raises(ModelNotInstalledError):
        client(httpx.Response(200, json={"models": []}))[0].model_digest()


def test_prompt_file_exists() -> None:
    assert "{language}" in load_prompt(SETTINGS)
