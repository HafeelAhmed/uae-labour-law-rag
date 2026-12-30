"""Shapes of the data files. Unknown fields are errors."""

from datetime import date
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from uae_rag.layout import Language

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
SOURCES = ROOT / "data" / "sources.json"
PASSAGES = ROOT / "data" / "processed" / "passages.jsonl"
DIFFERENCES = ROOT / "data" / "text_differences.json"
SUMMARY = ROOT / "data" / "summary.json"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Document(Strict):
    """A law or resolution. Its articles must be numbered 1 to `articles`."""

    id: str
    title_en: str
    title_ar: str
    articles: int = Field(gt=0)


class SourceFile(Strict):
    """A downloaded PDF. It holds every document, in the order of `Sources.documents`."""

    name: str = Field(pattern=r"^[\w-]+\.pdf$")
    language: Language
    url: str = Field(pattern=r"^https://")
    publisher: str
    version_date: date
    retrieved: date
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    terms: str


class Sources(Strict):
    documents: list[Document]
    files: list[SourceFile]


class Passage(Strict):
    """An article, or one part of a long article. `pages` are PDF pages, counted from 1."""

    id: str
    document_id: str
    language: Language
    article_number: int = Field(gt=0)
    article_title: str = Field(min_length=1)
    part: int = Field(gt=0)
    pages: list[int] = Field(min_length=1)
    text: str = Field(min_length=1)
    source_url: str


class TextDifference(Strict):
    """A place where the official Arabic and English texts say different things."""

    document_id: str
    article_number: int = Field(gt=0)
    en: str = Field(min_length=1)
    ar: str = Field(min_length=1)


def load_differences(path: Path = DIFFERENCES) -> list[TextDifference]:
    return TypeAdapter(list[TextDifference]).validate_json(path.read_bytes())


def load_sources(path: Path = SOURCES) -> Sources:
    return Sources.model_validate_json(path.read_text(encoding="utf-8"))
