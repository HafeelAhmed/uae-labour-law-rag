# Search

Given a question, find the articles that answer it. Three methods share one interface, `load_search(method)` in
`src/uae_rag/search.py`.

| Method | How it works |
|---|---|
| `bm25` (baseline) | Counts shared words. Rare words weigh more, and long passages are not favoured. Written in C++ (`cpp/`) |
| `embedding` | A small language model turns each text into 384 numbers. Texts with a similar meaning get similar numbers, so the words need not match |
| `hybrid` | Joins the 10 best of both by rank: each list gives a passage 1 / (60 + rank) |

## Results
The questions were drafted for this project and are **not written or checked by Hafeel yet**. "Hit at 5" is the share of
answerable questions with a correct article among the first 5 passages; 95% Wilson interval in brackets.

**Test questions (each method was run once, after the settings were fixed)**

| Method | n | Hit at 1 | Hit at 5 | Hit at 5, Arabic (n=28) | Hit at 5, English (n=28) | MRR at 5 |
|---|---|---|---|---|---|---|
| bm25 | 56 | 0.45 | 0.61 (0.48-0.72) | 0.68 | 0.54 | 0.50 |
| embedding | 56 | 0.64 | 0.86 (0.74-0.93) | 0.82 | 0.89 | 0.73 |
| hybrid | 56 | 0.57 | 0.82 (0.70-0.90) | 0.82 | 0.82 | 0.66 |

**Tuning questions (used to choose the settings, so these are too optimistic)**

| Method | n | Hit at 1 | Hit at 5 | MRR at 5 |
|---|---|---|---|---|
| bm25 | 24 | 0.58 | 0.88 (0.69-0.96) | 0.71 |
| embedding | 24 | 0.83 | 0.92 (0.74-0.98) | 0.86 |
| hybrid | 24 | 0.58 | 1.00 (0.86-1.00) | 0.74 |

Source: `results/search-<method>-<split>.json`.

- Embedding search beats the baseline: on the test questions it found 17 that BM25 missed, and missed 3 that BM25 found.
- **Hybrid did not beat embedding search.** It looked better at 5 on the tuning questions (24 against 22 of 24), but not on
  the test questions (46 against 48 of 56). Both gaps are small enough to be chance. Embedding search put the right
  article first more often on both.
- All methods score lower on test than on tuning. 24 tuning questions are few, so small gains there mean little.

## Settings and why
| Setting | Choice | Reason |
|---|---|---|
| Language | Only passages in the language of the question (more Arabic or more English letters) | On tuning, embedding search over both languages gave the same scores, and only 1 of 120 top passages was in the other language. Readers also get sources in their own language |
| Word endings (`STEM`) | Cut "ال", "بال", "لل" and similar, and English plurals | BM25 hit at 5 on tuning: 21 of 24 with it, 19 without. Hybrid: 24 with it, 22 without. But hybrid put the right article first less often: 14 with it, 17 without |
| `DEPTH` | Join the 10 best of each method | Without a limit, passages that were weak in both lists beat a passage that one method ranked first. Hybrid hit at 5 on tuning: 24 with the limit, 20 without |
| `K1`, `B`, `RRF_K` | 1.2, 0.75, 60 | Common defaults. Other values changed tuning scores by a question or two, too few to act on |

## The model
[`intfloat/multilingual-e5-small`](https://huggingface.co/intfloat/multilingual-e5-small), MIT licence, fixed to one
revision in `src/uae_rag/embedding.py`. It runs on the processor with ONNX Runtime, on 4 threads. The 8-bit file is
118 MB instead of 470 MB. Its vectors were compared once with those of the full model on all 285 passages: cosine
similarity was 0.992 or higher.

## Storage and speed
Passages and vectors are in one SQLite file, `data/index.db`. Every question is compared with every passage in its language,
so there is no search error from an approximate index. The index stores a checksum of the passages, the model and the
format. If one changes, search stops with a message that says to run `uv run python -m uae_rag.index`.

Measured once on a Ryzen 7 5800H with other programs running:

| | |
|---|---|
| Build the index, model already downloaded | 11 s |
| Load, `bm25` / `hybrid` | 0.02 s / 1.0 s |
| One question, median of 150, `bm25` / `embedding` / `hybrid` | 0.07 ms / 6.0 ms / 5.6 ms |
| Memory of the whole process, `bm25` / `hybrid` | 82 MB / 522 MB (peak 582 MB) |

## Limits
- A question that mixes languages is searched only in the language with more letters.
- Embedding search always returns passages, also when nothing fits. Refusing is the job of the answer step.
- The Arabic word cutting is simple: it does not handle a lone "و" or "ب" at the start, or word endings.
