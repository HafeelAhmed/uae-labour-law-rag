"""The API with a fake answerer, and the start-up messages."""

import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from uae_rag import app as app_module
from uae_rag.answer import Result, Sentence
from uae_rag.app import MAX_WAITING, create_app
from uae_rag.index import IndexNotReadyError
from uae_rag.models import Passage, load_differences, load_sources
from uae_rag.ollama import ModelUnavailableError

PASSAGES = [
    Passage(
        id=f"decree-law-33-2021/en/{number}/1",
        document_id="decree-law-33-2021",
        language="en",
        article_number=number,
        article_title="Title",
        part=1,
        pages=[7],
        text="Original text",
        source_url="https://example.org/law.pdf",
    )
    for number in (1, 2, 3)
]
ANSWERED = Result(
    language="en",
    status="answered",
    sentences=[Sentence(text="B.", passages=[3]), Sentence(text="A.", passages=[1, 3])],
    passages=PASSAGES,
    problems=[],
    replies=["raw"],
    prompt_tokens=1,
    output_tokens=1,
)


def client(result: Result = ANSWERED) -> TestClient:
    return TestClient(create_app(lambda question: result, load_sources().documents))


def test_only_cited_passages_are_shown_and_renumbered() -> None:
    reply = client().post("/api/ask", json={"question": "Leave?"}).json()
    assert [s["sources"] for s in reply["sentences"]] == [[1], [1, 2]]
    assert [(s["number"], s["article_number"]) for s in reply["sources"]] == [(1, 3), (2, 1)]
    assert reply["sources"][0]["url"] == "https://example.org/law.pdf#page=7"
    assert "replies" not in reply


def test_page_has_a_short_name_for_every_document() -> None:
    page = app_module.PAGE.read_text(encoding="utf-8")
    assert all(page.count(f'"{document.id}": ') == 2 for document in load_sources().documents)


def test_sources_whose_two_official_texts_differ_have_a_warning() -> None:
    changed = PASSAGES[0].model_copy(update={"article_number": 39})
    result = ANSWERED.model_copy(update={"passages": [changed, *PASSAGES[1:]]})
    reply = client(result).post("/api/ask", json={"question": "Penalty?"}).json()
    warnings = {s["article_number"]: s["warning"] for s in reply["sources"]}
    assert "not more than" in warnings[39]
    assert warnings[3] is None


def test_every_recorded_difference_is_an_article_of_a_known_document() -> None:
    articles = {d.id: d.articles for d in load_sources().documents}
    differences = load_differences()
    assert len(differences) == 4
    assert all(1 <= d.article_number <= articles[d.document_id] for d in differences)


def test_search_only_shows_every_passage() -> None:
    result = ANSWERED.model_copy(update={"status": "search_only", "sentences": []})
    reply = client(result).post("/api/ask", json={"question": "Leave?"}).json()
    assert (reply["status"], len(reply["sources"])) == ("search_only", 3)


@pytest.mark.parametrize(
    "body", [{}, {"question": "  "}, {"question": "x" * 501}, {"question": "x", "other": 1}]
)
def test_bad_requests_have_one_error_shape(body: dict[str, object]) -> None:
    response = client().post("/api/ask", json=body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


def test_failure_hides_the_details() -> None:
    def broken(question: str) -> Result:
        raise RuntimeError("secret")

    web = TestClient(create_app(broken, []), raise_server_exceptions=False)
    response = web.post("/api/ask", json={"question": "Leave?"})
    assert response.status_code == 500
    assert "secret" not in response.text


def test_too_many_waiting_questions() -> None:
    release, started = threading.Event(), threading.Event()

    def slow(question: str) -> Result:
        started.set()
        release.wait(10)
        return ANSWERED

    with TestClient(create_app(slow, load_sources().documents)) as web:
        codes: list[int] = []

        def ask() -> None:
            codes.append(web.post("/api/ask", json={"question": "Leave?"}).status_code)

        threads = [threading.Thread(target=ask) for _ in range(MAX_WAITING + 1)]
        for thread in threads:
            thread.start()
        assert started.wait(10)
        # Exactly one of them is turned away; the others wait for their turn.
        while not codes:
            pass
        release.set()
        for thread in threads:
            thread.join()
    assert sorted(codes) == [200] * MAX_WAITING + [429]


def test_page_and_host_check() -> None:
    page = client().get("/")
    assert "default-src 'none'" in page.headers["content-security-policy"]
    assert "Not legal advice" in page.text and "ليست استشارة قانونية" in page.text
    assert client().get("/health").json() == {"status": "ok"}
    assert client().get("/", headers={"host": "evil.example"}).status_code == 400


def test_start_up_says_what_to_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("sys.argv", ["app"])
    monkeypatch.setattr(app_module, "PASSAGES", tmp_path / "missing")
    with pytest.raises(SystemExit, match="uae_rag.download"):
        app_module.main()

    def not_ready(method: str) -> None:
        raise IndexNotReadyError("Run: uv run python -m uae_rag.index")

    monkeypatch.setattr(app_module, "PASSAGES", app_module.PAGE)
    monkeypatch.setattr(app_module, "load_search", not_ready)
    with pytest.raises(SystemExit, match="uae_rag.index"):
        app_module.main()


def test_search_only_never_asks_a_model() -> None:
    with pytest.raises(ModelUnavailableError):
        app_module.NoModel().chat([], {})
