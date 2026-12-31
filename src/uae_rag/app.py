"""The chat page and its API, on this computer only.

Run: uv run python -m uae_rag.app
"""

import argparse
import logging
import threading
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any, Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import StringConstraints
from starlette.middleware.trustedhost import TrustedHostMiddleware

from uae_rag.answer import Answerer, Result, load_scope, make_answerer
from uae_rag.index import IndexNotReadyError
from uae_rag.layout import Language
from uae_rag.models import PASSAGES, Document, Strict, load_differences, load_sources
from uae_rag.ollama import ModelNotInstalledError, ModelUnavailableError, OllamaClient
from uae_rag.ollama import Reply as ModelReply
from uae_rag.search import load_search
from uae_rag.settings import load_prompt, load_settings

PAGE = Path(__file__).parent / "static" / "index.html"
MAX_QUESTION = 500  # characters
MAX_WAITING = 4  # questions being answered or waiting; one is answered at a time
SETUP = """The documents are not ready. Run these three commands once, in this order:
  uv run python -m uae_rag.download
  uv run python -m uae_rag.passages
  uv run python -m uae_rag.index"""
START_OLLAMA = """Ollama is not running. Questions will only show search results until it is.
Open a second PowerShell window, run these lines and keep it open:
  $env:LLAMA_ARG_CACHE_RAM = "0"        # without this it slowly takes several GB of memory
  $env:LLAMA_ARG_CTX_CHECKPOINTS = "4"
  ollama serve"""
logger = logging.getLogger(__name__)


class Ask(Strict):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION)
    ]


class ShownSentence(Strict):
    text: str
    sources: list[int]


class Source(Strict):
    """An original passage. `number` is the number shown next to the sentences."""

    number: int
    document_id: str
    document: str
    article_number: int
    article_title: str
    pages: list[int]
    text: str
    url: str
    warning: str | None  # set if the official Arabic and English texts differ here


class Reply(Strict):
    language: Language
    status: Literal["answered", "refused", "search_only"]
    sentences: list[ShownSentence]
    sources: list[Source]
    seconds: float


def to_reply(result: Result, documents: Sequence[Document], seconds: float) -> Reply:
    """Keep the cited passages only, numbered in reading order. Without a model, keep all."""
    if result.status == "search_only":
        used = list(range(1, len(result.passages) + 1))
    else:
        used = list(dict.fromkeys(n for s in result.sentences for n in s.passages))
    titles = {d.id: d.title_ar if result.language == "ar" else d.title_en for d in documents}
    differences = {(d.document_id, d.article_number): d for d in load_differences()}
    sources = []
    for number, old in enumerate(used, start=1):
        passage = result.passages[old - 1]
        difference = differences.get((passage.document_id, passage.article_number))
        sources.append(
            Source(
                number=number,
                document_id=passage.document_id,
                document=titles[passage.document_id],
                article_number=passage.article_number,
                article_title=passage.article_title,
                pages=passage.pages,
                text=passage.text,
                url=f"{passage.source_url}#page={passage.pages[0]}",
                warning=getattr(difference, result.language) if difference else None,
            )
        )
    return Reply(
        language=result.language,
        status=result.status,
        sentences=[
            ShownSentence(text=s.text, sources=sorted({used.index(n) + 1 for n in s.passages}))
            for s in result.sentences
        ],
        sources=sources,
        seconds=round(seconds, 1),
    )


def create_app(answer: Answerer, documents: Sequence[Document]) -> FastAPI:
    """Build the web app around a function that answers questions."""
    waiting = threading.BoundedSemaphore(MAX_WAITING)
    # One at a time: a second model run at the same time would only slow the computer down.
    one_at_a_time = threading.Lock()
    # The built-in API pages load scripts from another site, so they are off.
    app = FastAPI(title="UAE labour law questions", docs_url=None, redoc_url=None)
    # Stops other web pages from reaching this local server through a changed DNS name.
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        first = error.errors()[0]
        field = ".".join(str(part) for part in first["loc"][1:])
        return JSONResponse({"detail": f"{field}: {first['msg']}"}, status_code=422)

    @app.exception_handler(Exception)
    async def failed(request: Request, error: Exception) -> JSONResponse:
        return JSONResponse({"detail": "Something went wrong. Try again."}, status_code=500)

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        policy = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline';"
        headers = {"Content-Security-Policy": f"{policy} connect-src 'self'"}
        return HTMLResponse(PAGE.read_text(encoding="utf-8"), headers=headers)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/ask")
    def ask(body: Ask) -> Reply:
        if not waiting.acquire(blocking=False):
            raise HTTPException(429, "Too many questions are waiting. Try again soon.")
        try:
            with one_at_a_time:
                started = time.perf_counter()
                result = answer(body.question)
                seconds = time.perf_counter() - started
        finally:
            waiting.release()
        # The question itself is not logged: it can hold personal details.
        logger.info("%s in %.1f s, problems: %s", result.status, seconds, result.problems)
        return to_reply(result, documents, seconds)

    return app


class NoModel:
    """Used for search only: no question goes to a model, even if Ollama runs."""

    def chat(self, messages: list[dict[str, str]], schema: dict[str, Any]) -> ModelReply:
        raise ModelUnavailableError("Started with search only")


def main(arguments: Sequence[str] | None = None) -> None:
    """Check that everything is ready, then start the page."""
    parser = argparse.ArgumentParser(description="Questions about UAE labour law, with sources")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--search-only", action="store_true", help="do not use Ollama")
    options = parser.parse_args(arguments)
    port = options.port
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    logger.setLevel(logging.INFO)

    if not PASSAGES.exists():
        raise SystemExit(SETUP)
    settings = load_settings()
    try:
        search = load_search(settings.search)
    except (IndexNotReadyError, FileNotFoundError) as err:
        raise SystemExit(str(err)) from err
    print("[ok] Documents and search index")

    client = OllamaClient(settings)
    try:
        if options.search_only:
            print("[ok] Search only, without written answers")
        else:
            client.model_digest()
            print(f"[ok] Ollama with {settings.model}")
    except ModelNotInstalledError as err:
        print(f"[!!] {err} Get it once (3.3 GB, free):\n  ollama pull {settings.model}")
    except ModelUnavailableError:
        print(f"[!!] {START_OLLAMA}")

    answer = make_answerer(
        search,
        NoModel() if options.search_only else client,
        load_prompt(settings),
        {"en": load_scope("en"), "ar": load_scope("ar")},
        count=settings.passages,
        attempts=settings.attempts,
    )
    print(f"Open http://127.0.0.1:{port} in your browser. Press Ctrl+C here to stop.", flush=True)
    app = create_app(answer, load_sources().documents)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
