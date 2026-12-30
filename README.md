# Questions about UAE labour law, in Arabic and English

Ask a question in everyday Arabic or English. The answer comes only from the law, shows the exact article under it, and is
refused when the documents do not contain it. Everything runs on your own computer, for free.

> Portfolio project. **Not legal advice.** The text is the October 2025 version and does not include the amendment
> announced on 17 December 2026.

## Problem
UAE labour rules are spread across long documents, and a wrong answer can mislead people. A chatbot that answers from
memory sounds sure even when it is wrong, and the reader cannot check it.

## Demo
![A question, its answer and the article it came from](docs/demo.png)

## Results
100 questions were **drafted for this project. They are not written or checked by Hafeel yet**, so read the scores as a
first measurement. 30 questions were used to choose settings (tuning). The 70 below were used once per method, at the end:
56 that the documents answer and 14 that they do not. Brackets hold the 95% interval: with so few questions, the true
value can be anywhere in that range.

**Answers** (`results/answers-<method>-test.json`)

| Search method | Questions | Accurate | Right source | Refused when it should | Refused by mistake |
|---|---|---|---|---|---|
| Keywords, BM25 (baseline) | All | 31 of 56: 0.55 (0.42-0.68) | 36 of 43: 0.84 (0.70-0.92) | 12 of 14: 0.86 (0.60-0.96) | 13 of 56: 0.23 (0.14-0.36) |
| Keywords, BM25 (baseline) | Arabic | 18 of 28: 0.64 (0.46-0.79) | 20 of 25: 0.80 (0.61-0.91) | 6 of 7: 0.86 (0.49-0.97) | 3 of 28: 0.11 (0.04-0.27) |
| Keywords, BM25 (baseline) | English | 13 of 28: 0.46 (0.30-0.64) | 16 of 18: 0.89 (0.67-0.97) | 6 of 7: 0.86 (0.49-0.97) | 10 of 28: 0.36 (0.21-0.54) |
| **Embeddings (used by the app)** | All | 42 of 56: 0.75 (0.62-0.84) | 47 of 48: 0.98 (0.89-1.00) | 13 of 14: 0.93 (0.69-0.99) | 8 of 56: 0.14 (0.07-0.26) |
| **Embeddings (used by the app)** | Arabic | 21 of 28: 0.75 (0.57-0.87) | 23 of 24: 0.96 (0.80-0.99) | 6 of 7: 0.86 (0.49-0.97) | 4 of 28: 0.14 (0.06-0.31) |
| **Embeddings (used by the app)** | English | 21 of 28: 0.75 (0.57-0.87) | 24 of 24: 1.00 (0.86-1.00) | 7 of 7: 1.00 (0.65-1.00) | 4 of 28: 0.14 (0.06-0.31) |

- **Accurate**: has every key fact of the reference answer. **Right source**: of the answers given, every cited article is
  an accepted one. **Refused when it should**: of the 14 questions without an answer. **Refused by mistake**: of the 56 with
  one. Exact definitions: [evaluation/README.md](evaluation/README.md).
- Median time per answer: 5.8 seconds, longest 16, on an AMD RX 6600M graphics card. An answer costs nothing.
- **Read by hand:** the score only looks for facts in the text. The developer of this project read the 42 answers that
  counted as accurate with embedding search. Two are wrong (`ar-05` says the opposite, `en-11` garbles "one month before").
  One answer that counted as wrong is right (`en-33`).

**Search only**: share of the 56 questions with a correct article in the first 5 passages (`results/search-<method>-test.json`)

| Search method | All | Arabic (n=28) | English (n=28) |
|---|---|---|---|
| Keywords, BM25 (baseline) | 0.61 (0.48-0.72) | 0.68 | 0.54 |
| **Meaning, embeddings (used by the app)** | 0.86 (0.74-0.93) | 0.82 | 0.89 |
| Hybrid of both | 0.82 (0.70-0.90) | 0.82 | 0.82 |

**Why embeddings:** the method was chosen on the tuning questions only, by scoring full answers. Embeddings and hybrid tied:
both gave 21 of 24 accurate answers and 5 of 6 right refusals (hybrid cited the right source once more, 23 against 22).
BM25 gave 18 of 24 and 5 of 6. A tie goes to the simpler method. 24 questions cannot separate methods that are this close.
Five wordings of the prompt and one model setting were also tried on the tuning questions.

## Failure examples
From the test questions, with embedding search:

| Question | What happened | Why |
|---|---|---|
| My father passed away. How many paid days off? (`en-18`) | Said five days. The law gives five for a husband or wife and three for a parent | The right article was cited, but the model took the wrong line. **No check in the code can see this** |
| My court claim is 300,000 dirhams. What are the fees? (`ar-45`) | Said claims are free of fees, up to 100,000 | It should have refused: the fee for larger claims is not in the documents |
| My son is 14 and wants to work in summer. Can he? (`ar-14`) | Refused, although the law answers it | The model repeated "14" from the question. The number check rejects any number that is not in the article, also a harmless one. `en-32` failed the same way |
| My manager took my passport. Is that allowed? (`en-09`) | Refused, although the law answers it | The right article was given to the model, which did not see that it answers the question |

Of the 14 answerable questions that failed, search missed the right article in 6. In the other 8 the model had it.

The number check could accept numbers from the question. That was left alone: the test questions showed it, and
changing the system after seeing them would make the scores above untrue. It needs new questions first.

## How it works
This design is called RAG, retrieval-augmented generation: first **find** the right text, then let a language model **write**
an answer from that text only. It is like an open-book exam.

```mermaid
flowchart TD
    A[Two official PDFs, Arabic and English] -->|once, at setup| B[285 short passages,<br/>each with article and page]
    B --> C[(Search index)]
    Q[Your question] --> D[Find the 6 passages<br/>closest in meaning]
    C --> D
    D --> E[Local language model:<br/>copies the evidence, then writes<br/>sentences with passage numbers]
    E --> F{Checks in code}
    F -->|pass| G[Answer with the original articles]
    F -->|fail: up to 3 tries| E
    F -->|still failing| H[Refusal]
    E -->|no evidence| H
```

1. **Passages.** The law is cut by article, because that is how people cite it.
2. **Search.** An *embedding* model turns a text into a list of 384 numbers. Texts that mean similar things get similar
   numbers, so "when do I have to move out" finds "evacuating the accommodation". Keyword search needs the same words.
3. **Writing.** `qwen3.5:4b` gets the question, the passages and Article 3, which says who the law covers. It must first
   copy the words that answer the question. If there are none, it refuses.
4. **Checks in code**, because a small model makes mistakes:
   - every sentence needs a passage number, and only passages the model was given count
   - every number in a sentence must be in the passage it cites
   - the answer must be in the language of the question
5. **Sources.** The model writes only sentences and passage numbers. Article numbers, pages, links and the original text come
   from the stored data, so a source cannot be made up.
6. **People the law excludes** (domestic workers, government staff, armed forces and police): the model only names the group.
   The sentence they see is fixed text with Article 3 as its source, and it counts as a refusal.

The question and the passages are treated as data. The model has no tools, so the worst a hidden instruction can do is a
bad answer. Four such questions were tried by hand and none was obeyed; that is a small check, not proof.

| Choice | Why |
|---|---|
| `qwen3.5:4b` through Ollama | Free, reads Arabic, and uses about 3.4 GB of the graphics card |
| `multilingual-e5-small` for search | Small, handles both languages, and runs on the processor in milliseconds |
| SQLite and comparing with every passage | 285 passages do not need a database server |
| BM25 in C++ (`cpp/`) | The baseline, and one option in `config/answer.toml` |

| Part | Where |
|---|---|
| PDF to passages | `src/uae_rag/download.py`, `layout.py`, `articles.py`, `passages.py` |
| Search and its choices | `src/uae_rag/search.py`, `index.py`, [docs/SEARCH.md](docs/SEARCH.md) |
| Answer and checks | `src/uae_rag/answer.py`, `ollama.py`, `prompts/`, `config/answer.toml` |
| Page and API | `src/uae_rag/app.py`, `static/index.html` |
| Scoring | `src/uae_rag/evaluate_search.py`, `run_answers.py`, `evaluate_answers.py` |

## Setup (once)
Tested on Windows 11 only. You need:
- [uv](https://docs.astral.sh/uv/), which installs Python and the packages
- Visual Studio 2022 or its Build Tools, with "Desktop development with C++"
- [Ollama](https://ollama.com/), which runs the language model
- about 3 GB of free memory. Scores were measured on a graphics card with 8 GB; without one it works but is slower
  (not measured)

In PowerShell, in this folder:

```
uv sync                              # install, and build the C++ part
uv run python -m uae_rag.download    # get the two official PDFs (1.7 MB)
uv run python -m uae_rag.passages    # cut them into passages
uv run python -m uae_rag.index       # get the search model (135 MB) and build the index
ollama pull qwen3.5:4b               # get the language model (3.3 GB); Ollama must be running
```

## Run
1. If Ollama is already running (icon near the clock), quit it, so that the settings below count.
2. In a first PowerShell window, start Ollama and leave the window open:
   ```
   $env:LLAMA_ARG_CACHE_RAM = "0"
   $env:LLAMA_ARG_CTX_CHECKPOINTS = "4"
   ollama serve
   ```
   Reason: without the first two lines it grew to more than 6 GB of memory after about 20 questions. With them it stayed
   below 3 GB through more than 300 questions.
3. In a second window, in this folder:
   ```
   uv run python -m uae_rag.app
   ```
   It checks the documents, the index, Ollama and the model, and prints the command to run if one is missing.
4. Open http://127.0.0.1:8000 and ask. The first answer takes longer, because the model has to load.
5. Stop both with Ctrl+C.

The link under a source downloads the official PDF from the ministry; go to the page number shown.
If Ollama is not running, the page still shows the best passages, marked as search results only.
Only this computer can open the page. Questions are not saved.

## Score it again
```
uv run python -m uae_rag.run_answers --split tuning                    # method from config/answer.toml
uv run python -m uae_rag.run_answers --split tuning --method bm25      # the baseline
uv run python -m uae_rag.evaluate_search --method embedding --split tuning
```
A stopped run continues where it was. Choose settings with `tuning` only, and use `test` once at the end.

Checks used in development: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`,
`uv run mypy src tests`. They need neither Ollama nor the PDFs.

## Limitations
- Not legal advice. About a quarter of the answerable test questions did not get an accurate answer. Always open the source.
- A wrong answer can have the right article under it, as in the first failure example.
- Only two documents: the labour law (Federal Decree-Law 33 of 2021) and its executive regulations (Cabinet Resolution 1
  of 2022). No visas, no unemployment insurance, no rules of single free zones.
- The amendment announced on 17 December 2026 is missing, because its official text was not found. The subjects it
  touches are in [docs/DATA.md](docs/DATA.md).
- The questions and the Arabic text have not been checked by a native reader yet.
- One question at a time. It does not remember the question before.

## Data and terms
The two PDFs come from the Ministry of Human Resources and Emiratisation (MOHRE). They are not in this repository, because
the ministry's website terms restrict copying; the setup downloads them. Details, terms and text checks:
[docs/DATA.md](docs/DATA.md). Every download with its licence: [DOWNLOADS.md](DOWNLOADS.md).

## Licence
Not chosen yet.
