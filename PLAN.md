# Plan

The only status file for this project.

## Milestones
- [x] **1. Collect and clean documents.** Done when Arabic text extracts correctly on a manual sample.
- [x] **2. Keyword baseline and evaluation script.** Done when one command prints the scores.
- [x] **3. Embedding search.** Done when it is compared with the baseline.
- [x] **4. Answers with citations and refusals.** Done when all metrics are measured.
- [x] **5. API and chat page.** Done when the app starts with one command. (Changed: Docker was dropped, because one plain command starts everything and Docker would need extra installs and memory.)

CI (lint, types, tests) is added in milestone 1. C++: Text normalisation (Arabic and English) and the BM25 keyword index, exposed to Python with pybind11. Added in milestone 2.

## Baseline
Plain keyword search (BM25).

## Metrics
- Correct passage in the top 5 results
- Answer accuracy
- Citation correctness
- Refusal rate on unanswerable questions
- Wrong refusals on answerable questions
- All results split by Arabic and English

Evaluation set: 140 questions, 30 of them unanswerable from the documents. They were drafted for
this project, not checked by a person yet. Until that is done, all scores are provisional.

Results come only from the evaluation script and are saved in `results/`.
