# Arabic and English RAG over UAE labour rules

> Status: set up, nothing measured yet. See [PLAN.md](PLAN.md).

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
Not legal advice. Covers only the documents listed in DOWNLOADS.md.

## Data and models
Every download, with source and licence, is listed in [DOWNLOADS.md](DOWNLOADS.md).

## Licence
Not chosen yet.
