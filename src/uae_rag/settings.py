"""Reads config/answer.toml and the prompt."""

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import Field

from uae_rag.models import ROOT, Strict

SETTINGS = ROOT / "config" / "answer.toml"
PROMPTS = ROOT / "prompts"


class AnswerSettings(Strict):
    """Contents of config/answer.toml, where the fields are explained."""

    base_url: str
    model: str
    prompt: str = Field(pattern=r"^[\w.-]+\.md$")
    search: Literal["bm25", "embedding", "hybrid"]
    passages: int = Field(ge=1, le=10)
    attempts: int = Field(ge=1, le=5)
    temperature: float = Field(ge=0, le=2)
    seed: int
    top_k: int = Field(ge=0)
    top_p: float = Field(gt=0, le=1)
    min_p: float = Field(ge=0, le=1)
    repeat_penalty: float = Field(ge=1, le=2)
    presence_penalty: float = Field(ge=0, le=2)
    frequency_penalty: float = Field(ge=0, le=2)
    context_tokens: int = Field(ge=2048)
    max_output_tokens: int = Field(ge=100)
    gpu_layers: int = Field(ge=0)
    cpu_threads: int = Field(ge=1)
    timeout_seconds: float = Field(gt=0)
    retries: int = Field(ge=0, le=5)


def load_settings(path: Path = SETTINGS) -> AnswerSettings:
    return AnswerSettings.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))


def load_prompt(settings: AnswerSettings) -> str:
    return (PROMPTS / settings.prompt).read_text(encoding="utf-8")
