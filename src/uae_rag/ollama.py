"""A small client for a local Ollama server."""

import time
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from uae_rag.settings import AnswerSettings


class ModelUnavailableError(Exception):
    """Ollama is not running, or it failed."""


class ModelNotInstalledError(ModelUnavailableError):
    """Ollama is running, but the model was never downloaded."""


class _Message(BaseModel):
    content: str = ""


class Reply(BaseModel):
    """One model turn. Ollama sends more fields; only these are used."""

    message: _Message
    prompt_eval_count: int = 0
    eval_count: int = 0


class _Installed(BaseModel):
    name: str
    digest: str


class _InstalledList(BaseModel):
    models: list[_Installed]


class OllamaClient:
    """Sends requests with a timeout and a fixed number of retries."""

    def __init__(
        self, settings: AnswerSettings, transport: httpx.BaseTransport | None = None
    ) -> None:
        self.settings = settings
        self._http = httpx.Client(
            base_url=settings.base_url,
            timeout=httpx.Timeout(settings.timeout_seconds, connect=3),
            transport=transport,
        )

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> bytes:
        for attempt in range(self.settings.retries + 1):
            if attempt:
                time.sleep(2 ** (attempt - 1))
            try:
                response = self._http.request(method, path, json=body)
                response.raise_for_status()
                return response.content
            except httpx.HTTPError as err:
                error = err
                # A 4xx answer, such as an unknown model, will not get better by asking again.
                if isinstance(err, httpx.HTTPStatusError) and err.response.is_client_error:
                    break
        raise ModelUnavailableError(f"Ollama request failed: {error}") from error

    def chat(self, messages: list[dict[str, str]], schema: dict[str, Any]) -> Reply:
        """One turn. `schema` is the JSON schema that the answer must follow."""
        settings = self.settings
        body = {
            "model": settings.model,
            "messages": messages,
            "format": schema,
            "stream": False,
            "think": False,
            "options": {
                "temperature": settings.temperature,
                "seed": settings.seed,
                "top_k": settings.top_k,
                "top_p": settings.top_p,
                "min_p": settings.min_p,
                "repeat_penalty": settings.repeat_penalty,
                "presence_penalty": settings.presence_penalty,
                "frequency_penalty": settings.frequency_penalty,
                "num_ctx": settings.context_tokens,
                "num_gpu": settings.gpu_layers,
                "num_thread": settings.cpu_threads,
                "num_predict": settings.max_output_tokens,
            },
        }
        try:
            return Reply.model_validate_json(self._request("POST", "/api/chat", body))
        except ValidationError as err:
            raise ModelUnavailableError("Ollama sent an answer in an unknown format") from err

    def model_digest(self) -> str:
        """Exact version of the installed model."""
        try:
            listed = _InstalledList.model_validate_json(self._request("GET", "/api/tags"))
        except ValidationError as err:
            raise ModelUnavailableError("Ollama sent an answer in an unknown format") from err
        for model in listed.models:
            if model.name == self.settings.model:
                return model.digest[:12]
        raise ModelNotInstalledError(f"The model {self.settings.model} is not installed.")
