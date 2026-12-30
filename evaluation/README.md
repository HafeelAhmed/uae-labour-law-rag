# Test questions

**Drafted for this project. Not written or checked by Hafeel yet.**

`questions.jsonl` holds 140 questions, one per line. `review.md` shows the same questions in an easy-to-read list.

Answerable + unanswerable questions in each split:

| | Tuning | Test | Final |
|---|---|---|---|
| Arabic | 12 + 3 | 28 + 7 | 15 + 5 |
| English | 12 + 3 | 28 + 7 | 15 + 5 |

- **Tuning:** for choosing settings.
- **Test:** the first measurement. The answer checks were changed after a review that followed it, so it is no longer
  unseen.
- **Final:** new questions written after that review. Score them once, after all changes, and do not tune on them.

Tuning and test were drawn at random once from the first 100 questions; the split is saved in the file. Ten of those
questions exist in both languages, to compare the languages; both sides of a pair are in the same split.

## How to review (for Hafeel)
Open `review.md` next to `questions.jsonl`. For each question:
- [ ] Would a worker or an HR person really ask it like this? Is the Arabic natural?
- [ ] Open the article. Does it say what the answer says?
- [ ] Is there another article that also answers it?
- [ ] For "the system should refuse": is the answer really missing from both documents?
- [ ] Tick the box in `review.md`. If something is wrong, correct the line in `questions.jsonl`.

Start with the ones marked "Check first" or "Note for Hafeel". You can stop at any time and continue later. After editing, run
`uv run pytest tests/test_questions.py`: it finds broken lines, unknown articles and answers that miss their own key facts.
Then run the scoring again. Scores from before and after an edit cannot be compared; each result file stores a
checksum of the questions. When all are checked, change the line at the top of this file and of `review.md`, and
`questions_status` in `src/uae_rag/evaluate_search.py`.

## Fields
| Field | Meaning |
|---|---|
| `id`, `language` | `ar-01`, `en-01` and so on |
| `answerable` | false when the two documents do not hold the answer |
| `sources` | every article that answers the question; any one of them is correct |
| `reference_answer` | short correct answer, or the reason there is none |
| `key_facts` | what a correct answer must contain; each fact is a list of accepted wordings, and one is enough |
| `topic`, `split`, `pair_id` | `pair_id` is the same for the two sides of a pair, else null |
| `may_be_outdated` | true if the subject is touched by the December 2026 amendment (see `docs/DATA.md`) |

## How the answers were checked
Each answer was compared with its articles in Arabic and in English. A script then confirmed that the phrase
supporting the answer is in every listed article, in both languages. Questions were avoided where the two official
texts disagree: labour law Articles 39(1)(c), 42(9) and 54(3), and Article 12(3) of the regulations.

## Metrics
All are reported for all questions, Arabic and English, with n. Shares have a 95% Wilson interval.

**Search** (`evaluate_search.py`, answerable questions only)
- **Hit rate at k** (1, 3, 5): share of questions with a passage of an acceptable article, in either language, among the
  first k passages.
- **Same-language hit rate at k**: the same, but the passage must also be in the language of the question.
- **MRR at 5**: mean of 1 / position of the first acceptable passage, 0 if it is not in the first 5. Range 0 to 1. It is
  not a share, so it has no Wilson interval.

**Answers** (`evaluate_answers.py`)
- **Answer accuracy**: share of answerable questions whose answer has every key fact. A refusal counts as wrong.
- **Citation correctness**: share of answered answerable questions with at least one citation, all of them acceptable.
- **Refusal rate**: share of unanswerable questions that were refused.
- **Wrong refusals**: share of answerable questions that were refused.

## Known weaknesses
- Key facts are matched as words. A wrong answer passes if it happens to contain them ("not 14 days" contains 14), and a
  right answer in unexpected words fails. Yes-or-no questions are the least reliable. Read a sample of answers by hand.
- A hit means the right article, not the right part of a long article.
- Some refusals are a matter of judgement: for a housemaid's days off, "this law does not cover domestic workers" is
  helpful, but it must still be marked as a refusal to count.
- 28 answerable test questions and 15 answerable final questions per language are small numbers, so the intervals are
  wide.
