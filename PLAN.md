# Plan

The only status file for this project.

## Milestones
- [x] **1. Collect and clean documents.** Done when Arabic text extracts correctly on a manual sample.
- [ ] **2. Keyword baseline and evaluation script.** Done when one command prints the scores.
- [ ] **3. Embedding search.** Done when it is compared with the baseline.
- [ ] **4. Answers with citations and refusals.** Done when all metrics are measured.
- [ ] **5. API, chat page and Docker.** Done when the app starts with one command.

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

Evaluation set: about 100 questions written and checked by Hafeel, about 20 of them unanswerable from the documents.

Results come only from the evaluation script and are saved in `results/`.
