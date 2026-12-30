# Arabic and English RAG over UAE labour rules

> Status: documents collected and cleaned (milestone 1). No search or answers yet, nothing measured. See [PLAN.md](PLAN.md).

## Problem
UAE labour rules are spread across long documents, and a wrong answer can mislead people.

## What it will do
- Answers in Arabic or English, in the language of the question.
- Cites the exact passage and links to the source document.
- Refuses when the documents do not contain the answer.

## Demo
Not built yet.

## Architecture
Diagram to be added with the first working version.

- **Python:** Python 3.12, FastAPI, multilingual embeddings, PostgreSQL with pgvector, an LLM, Docker.
- **C++:** Text normalisation (Arabic and English) and the BM25 keyword index, exposed to Python with pybind11. Added in milestone 2.

## Setup
Needs [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 if it is missing.

```
uv sync                 # install
uv run python -m uae_rag.download   # get the two official PDFs (1.7 MB)
uv run python -m uae_rag.passages   # turn them into passages
uv run pytest           # test
uv run ruff check .     # lint
uv run ruff format --check .
uv run mypy src tests   # types
```

## Results
Not measured yet. Baseline: plain keyword search (BM25).

## Failure examples
Not measured yet.

## Limitations
- Not legal advice. Covers only the documents listed in DOWNLOADS.md.
- The labour law was amended again in December 2026. That change is not included; see [docs/DATA.md](docs/DATA.md).

## Data and models
The text, its sources, terms and checks are described in [docs/DATA.md](docs/DATA.md).
Every download, with source and licence, is listed in [DOWNLOADS.md](DOWNLOADS.md).

## Licence
Not chosen yet.
