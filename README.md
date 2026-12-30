# Arabic and English RAG over UAE labour rules

> Status: search works and is measured (milestones 1 to 3). No written answers yet. See [PLAN.md](PLAN.md).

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

- **Python:** Python 3.12, FastAPI, multilingual embeddings (ONNX Runtime), SQLite, an LLM.
- **C++:** Text normalisation (Arabic and English) and the BM25 keyword index, exposed to Python with pybind11.

## Setup
Needs [uv](https://docs.astral.sh/uv/) and a C++ compiler (on Windows: Visual Studio 2022 with the C++ workload). uv installs
Python 3.12 if it is missing.

```
uv sync                 # install
uv run python -m uae_rag.download   # get the two official PDFs (1.7 MB)
uv run python -m uae_rag.passages   # turn them into passages
uv run python -m uae_rag.index      # get the model (135 MB) and build the search index
uv run python -m uae_rag.evaluate_search --method embedding --split tuning   # score a method
uv run pytest           # test
uv run ruff check .     # lint
uv run ruff format --check .
uv run mypy src tests   # types
```

## Results
Search only; answers are not measured yet. The questions were drafted for this project and are not written or checked
by Hafeel yet. Share of 56 answerable test questions with a correct article in the first 5 passages:

| Method | Hit at 5 (95% interval) | Arabic (n=28) | English (n=28) |
|---|---|---|---|
| BM25 keyword search (baseline) | 0.61 (0.48-0.72) | 0.68 | 0.54 |
| Embedding search | 0.86 (0.74-0.93) | 0.82 | 0.89 |
| Hybrid of both | 0.82 (0.70-0.90) | 0.82 | 0.82 |

From `results/search-<method>-test.json`. Details and settings: [docs/SEARCH.md](docs/SEARCH.md).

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
