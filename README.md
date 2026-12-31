# Questions about UAE labour law, in Arabic and English

Ask a question in everyday Arabic or English. The answer comes only from the law, shows the exact article under it, and is
refused when the documents do not contain it. Everything runs on your own computer, for free.

> Portfolio project. **Not legal advice.** The text is the October 2025 version and does not include the amendment
> announced on 17 December 2026.

## Try it
**Full version, on your computer (Windows):** do the [setup](#setup-once) once, then double-click `start.cmd`. It checks
what is missing, starts Ollama and the page, and opens your browser. Ask a question. To stop everything, press Ctrl+C or
close the black window.

**Visitor page, one file without a server:** live search of the law by words, and recorded answers of the full version,
mistakes included. It does not write new answers. It needs the first three setup commands, then:
```
uv run python -m uae_rag.demo        # writes dist/demo/index.html
```
Double-click `dist/demo/index.html` to open it.

![The visitor page: live search in the browser](docs/visitor-page.png)

## Problem
UAE labour rules are spread across long documents, and a wrong answer can mislead people. A chatbot that answers from
memory sounds sure even when it is wrong, and the reader cannot check it.

## Demo
![A question, its answer and the article it came from](docs/demo.png)

## Results
The 140 questions were **drafted for this project, not checked by a person yet**, so read the scores as a first
measurement. 30 were used to choose settings (tuning) and 70 for a first test. The last 40, "final", were added after a
separate review of the project. They were kept apart until the code was fixed and committed.
Brackets hold the 95% interval: with so few questions, the true value can be anywhere in that range.

**Main result: the 40 final questions**, 30 that the documents answer and 10 that they do not
(`results/answers-<method>-final.json`)

| Search method | Questions | Accurate | Right source | Refused when it should | Refused by mistake |
|---|---|---|---|---|---|
| Keywords, BM25 (baseline) | All | 21 of 30: 0.70 (0.52-0.83) | 22 of 23: 0.96 (0.79-0.99) | 10 of 10: 1.00 (0.72-1.00) | 7 of 30: 0.23 (0.12-0.41) |
| Keywords, BM25 (baseline) | Arabic | 15 of 15: 1.00 (0.80-1.00) | 14 of 15: 0.93 (0.70-0.99) | 5 of 5: 1.00 (0.57-1.00) | 0 of 15: 0.00 (0.00-0.20) |
| Keywords, BM25 (baseline) | English | 6 of 15: 0.40 (0.20-0.64) | 8 of 8: 1.00 (0.68-1.00) | 5 of 5: 1.00 (0.57-1.00) | 7 of 15: 0.47 (0.25-0.70) |
| **Embeddings (used by the app)** | All | 25 of 30: 0.83 (0.66-0.93) | 23 of 27: 0.85 (0.68-0.94) | 8 of 10: 0.80 (0.49-0.94) | 3 of 30: 0.10 (0.03-0.26) |
| **Embeddings (used by the app)** | Arabic | 14 of 15: 0.93 (0.70-0.99) | 11 of 15: 0.73 (0.48-0.89) | 4 of 5: 0.80 (0.38-0.96) | 0 of 15: 0.00 (0.00-0.20) |
| **Embeddings (used by the app)** | English | 11 of 15: 0.73 (0.48-0.89) | 12 of 12: 1.00 (0.76-1.00) | 4 of 5: 0.80 (0.38-0.96) | 3 of 15: 0.20 (0.07-0.45) |

- **Accurate**: has every key fact of the reference answer. **Right source**: of the answers given, every cited article is
  an accepted one. **Refused when it should**: of the 10 questions without an answer. **Refused by mistake**: of the 30 with
  one. Exact definitions: [evaluation/README.md](evaluation/README.md).
- **What it shows:** embeddings gave more accurate answers, but BM25 was better at refusing and was ahead in Arabic. The
  intervals overlap, so these 40 questions do not prove that either method is better.
- Median time per answer: 6.2 seconds, longest 13, on an AMD RX 6600M graphics card. An answer costs nothing.
- **Second look:** the score only looks for facts in the text. The 30 answers with embeddings were read again in a
  separate review that no person has confirmed. It found that three answers that counted as accurate are wrong (`ar-51`,
  `ar-53`, `ar-64`), and two that counted as wrong are right (`en-55`, `en-58`). That makes 24 of 30 instead of 25.

**The first 70 test questions, before and after the review**

| Search method | Version | Accurate | Right source | Refused when it should | Refused by mistake |
|---|---|---|---|---|---|
| Keywords, BM25 (baseline) | Before the review | 31 of 56 | 36 of 43 | 12 of 14 | 13 of 56 |
| Keywords, BM25 (baseline) | After | 29 of 56 | 34 of 41 | 12 of 14 | 15 of 56 |
| **Embeddings (used by the app)** | Before the review | 42 of 56 | 47 of 48 | 13 of 14 | 8 of 56 |
| **Embeddings (used by the app)** | After | 40 of 56 | 45 of 46 | 13 of 14 | 10 of 56 |

The review found holes in the checks, and that led to the changes, not these scores. The scores went down. With embeddings,
two answers were lost: the model wrote 50 days instead of 45 for maternity leave and the stricter number check stopped it
(`ar-02`), and "does this law cover my maid?" now gets the fixed text, which counts as a refusal (`ar-12`).
These questions had been seen before the changes, so the final questions are the fairer measure.

**Search only**, first test questions: share of the 56 questions with a correct article in the first 5 passages (`results/search-<method>-test.json`)

| Search method | All | Arabic (n=28) | English (n=28) |
|---|---|---|---|
| Keywords, BM25 (baseline) | 0.61 (0.48-0.72) | 0.68 | 0.54 |
| **Meaning, embeddings (used by the app)** | 0.86 (0.74-0.93) | 0.82 | 0.89 |
| Hybrid of both | 0.82 (0.70-0.90) | 0.82 | 0.82 |

**Why embeddings:** the method was chosen on the tuning questions only, by scoring full answers. Embeddings and hybrid tied:
both gave 21 of 24 accurate answers and 5 of 6 right refusals (hybrid cited the right source once more, 23 against 22).
BM25 gave 18 of 24 and 5 of 6. A tie goes to the simpler method. 24 questions cannot separate methods that are this close.
The search scores on the test questions, where embeddings were ahead of hybrid, already existed when the tie was broken.
The rule for a tie was set before the tie was known, but the choice was not made blind.
Five wordings of the prompt and one model setting were also tried on the tuning questions.

## Failure examples
With embedding search, from the final questions and the first test:

| Question | What happened | Why |
|---|---|---|
| My contract ended during probation. Can they use the non-compete against me? (`ar-64`) | Said the non-compete can apply. The law exempts this worker | The exemption was in an article it was given, but it used the general rule. **No check in the code can see this** |
| My father passed away. How many paid days off? (`en-18`) | Said five days. The law gives five for a husband or wife and three for a parent | Right article, wrong line. No check can see this either |
| I am an Emirati in a private company. How is my gratuity worked out? (`ar-26`) | Gave the formula for foreign workers. The law sends citizens to the pension rules | The article holds both rules and the model took the wrong one |
| I am an Emirati. What share of my wage goes to my pension? (`ar-67`) | Answered "the share that the law sets" | It should have refused: the number is not in the documents |
| My son is 17. How many hours a day may he work? (`en-57`) | Refused, although the law answers it | The model kept repeating "17" from the question. The number check needs every number to be in the article. If numbers from the question were allowed, "Is it 45 days?" could be answered "Yes, 45 days" |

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
   - every number in a sentence, with its unit (days, months, dirhams and so on), must be in the text of the passage it
     cites. Article and clause numbers do not count
   - an answer without evidence becomes a refusal

   These checks compare numbers, not meaning. "They do **not** have to pay within 14 days" would pass, and so would a right
   number taken from the wrong line. That is why the original article is always shown.
   - the answer must be in the language of the question
5. **Sources.** The model writes only sentences and passage numbers. Article numbers, pages, links and the original text come
   from the stored data, so a source cannot be made up.
6. **People the law excludes** (domestic workers, government staff, armed forces and police): the model only names the group.
   The sentence they see is always fixed text with Article 3 as its source, and it counts as a refusal.
7. **Two official texts that disagree.** In four articles the Arabic and English versions say different things. The app shows
   a warning with both versions. The list is in [docs/DATA.md](docs/DATA.md).

The question and the passages are treated as data. The model has no tools, so the worst a hidden instruction can do is a
bad answer. Four such questions were tried and none was obeyed; that is a small check, not proof.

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
| Page and API | `src/uae_rag/app.py`, `static/index.html`, `start.py`, `start.cmd` |
| Visitor page | `src/uae_rag/demo.py`, `static/demo.html`, `cpp/page.cpp` |
| Scoring | `src/uae_rag/evaluate_search.py`, `run_answers.py`, `evaluate_answers.py` |

## Setup (once)
Tested on Windows 11 only. You need:
- [uv](https://docs.astral.sh/uv/), which installs Python and the packages
- Visual Studio 2022 or its Build Tools, with "Desktop development with C++"
- [Ollama](https://ollama.com/), which runs the language model
- about 3 GB of free memory. Scores were measured on a graphics card with 8 GB; without one it works but is slower
  (not measured)

Get the folder and open PowerShell in it:
1. If you received a ZIP file, right-click it and choose "Extract All". If you received a link to a Git repository, run
   `git clone <link>` instead.
2. Open the extracted folder in File Explorer, the one that holds this `README.md`.
3. Click the address bar at the top, type `powershell` and press Enter. A window opens that is already in the right folder.

Type these commands there, one at a time:

```
uv sync                              # install, and build the C++ part
uv run python -m uae_rag.download    # get the two official PDFs (1.7 MB)
uv run python -m uae_rag.passages    # cut them into passages
uv run python -m uae_rag.index       # get the search model (135 MB) and build the index
ollama pull qwen3.5:4b               # get the language model (3.3 GB); Ollama must be running
```

## Run
Double-click `start.cmd`. If Ollama is already running, it asks you to quit it first, or to go on with search only.

By hand, for other systems or to see each step:
1. If Ollama is already running (icon near the clock), quit it, so that the settings below count.
2. In a first PowerShell window, start Ollama and leave the window open:
   ```
   $env:LLAMA_ARG_CACHE_RAM = "0"
   $env:LLAMA_ARG_CTX_CHECKPOINTS = "4"
   ollama serve
   ```
   Reason: without the first two lines it grew to more than 6 GB of memory after about 20 questions. With them it stayed
   below 3 GB through more than 600 questions.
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

## The visitor page
| Way to search in a browser | Download | Right article in the first 5 (56 test questions) |
|---|---|---|
| **Words, BM25 (chosen)** | 0.8 MB, 0.3 MB compressed | 0.61 |
| Meaning, embedding model | 135 MB | 0.86 |

The embedding model finds more, but it is a long wait on a phone, and its 118 MB file is above GitHub's limit of 100 MB.
The C++ word splitter is compiled to WebAssembly, and the BM25 weights are calculated in advance. For all 140 questions
the page gave the same order of passages as the Python search. The page sends nothing anywhere.

### Put the visitor page online
Not done, and nothing in this repository does it by itself. The folder `dist/demo/` works on any static file server and
under any address, such as `/01-uae-rag/`.

**Hosting it republishes parts of the law text.** The page holds up to 300 characters of each of the 285 passages, and a
list of the words in each one, with links to the official PDFs. Article 3 of the UAE copyright law excludes texts of laws,
but the ministry's website terms restrict copying ([docs/DATA.md](docs/DATA.md)). Whether to host it is the owner's decision.
That is why the page is written to `dist/`, which git ignores.

## Score it again
```
uv run python -m uae_rag.run_answers --split tuning                    # method from config/answer.toml
uv run python -m uae_rag.run_answers --split tuning --method bm25      # the baseline
uv run python -m uae_rag.evaluate_search --method embedding --split tuning
```
A stopped run continues where it was. Choose settings with `tuning` only, and use new questions for a new final score.

Checks used in development: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`,
`uv run mypy src tests`. They need neither Ollama nor the PDFs. The first test run compiles the WebAssembly part.

## Limitations
- Not legal advice. About one in five answerable final questions did not get a right answer. Always open the source.
- A wrong answer can have the right article under it, as in the first failure example. No check here understands "not".
- In four articles the official Arabic and English texts disagree (labour law 39, 42 and 54, resolution 12). The app warns
  about them but cannot say which text is right.
- Only two documents: the labour law (Federal Decree-Law 33 of 2021) and its executive regulations (Cabinet Resolution 1
  of 2022). No visas, no unemployment insurance, no rules of single free zones.
- The amendment announced on 17 December 2026 is missing, because its official text was not found. The subjects it
  touches are in [docs/DATA.md](docs/DATA.md).
- The questions, their reference answers and the Arabic text have not been checked by a person yet.
- One question at a time. It does not remember the question before.

## Data and terms
The two PDFs come from the Ministry of Human Resources and Emiratisation (MOHRE). They are not in this repository, because
the ministry's website terms restrict copying; the setup downloads them. Details, terms and text checks:
[docs/DATA.md](docs/DATA.md). Every download with its licence: [DOWNLOADS.md](DOWNLOADS.md).

## Licence
The code is under the [MIT licence](LICENSE). It does not cover:
- **The law texts** and quotes from them: see [docs/DATA.md](docs/DATA.md).
- **The models**, which are downloaded and not included: `multilingual-e5-small` (MIT) and `qwen3.5:4b` (Apache 2.0).
- **Third-party libraries**, which keep their own licences: MIT, BSD, Apache 2.0, MPL 2.0 and similar. They are installed and
  not copied here. The visitor page contains small compiled parts of LLVM libc++ (Apache 2.0 with LLVM exception) and
  wasi-libc (MIT).
