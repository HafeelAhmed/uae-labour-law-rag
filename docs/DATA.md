# Data

**Task:** answer questions about UAE private-sector labour rules, citing the article.

`data/sources.json` lists the files with their checksums. `data/summary.json` has the counts below and is written by
`uv run python -m uae_rag.passages`.

| Document | Articles | English passages | Arabic passages |
|---|---|---|---|
| Federal Decree-Law 33 of 2021 (labour law), with the 2022 to 2024 amendments | 74 | 96 | 86 |
| Cabinet Resolution 1 of 2022 (its executive regulations) | 39 | 55 | 48 |

All 113 articles are present in both languages, so there are no gaps between the two lists. A long article becomes
several passages of at most 250 words (up to 275 when an amendment note is added). An Arabic passage and an English passage belong to the same article when
`document_id` and `article_number` match. Parts are cut in different places in each language, so `part` does not match.

## Sources
Two PDFs from the Ministry of Human Resources and Emiratisation (MOHRE), one per language. Each holds both documents.
`version_date` is the creation date stored inside the PDF (16 October 2025), because no date is printed on it.
The ministry publishes both languages. We could not open an official page that says which one counts when they differ, so
this project does not say so either.

## Licence and terms
- Article 3 of the UAE copyright law ([Federal Decree-Law 38 of 2021](https://added.gov.ae/ipu/-/media/Files/Batch-3/copyright.pdf))
  excludes official documents "such as texts of laws, regulations, decisions". It adds that a compilation or arrangement
  can be protected if it is innovative.
- [MOHRE's copyright page](https://www.mohre.gov.ae/en/copyright) forbids "unauthorized use, reproduction or printing" of
  what is on its website.

To respect both, this repository has no PDF and no full text. The setup commands download the PDFs from MOHRE and rebuild
the passages on your computer. Only short excerpts appear in the tests and documents. The saved results keep the scores and the
answers of the model, but not the law text that it copied as evidence. This is one reading, not legal advice.

## Limitation: a newer amendment is not included
On 17 December 2026 MOHRE [announced](https://www.mohre.gov.ae/en/media-center/news/17/12/2026/uae-government-issues-federal-decree-law-amending-certain-provisions-of-federal-decree-law)
a decree-law that changes the labour law again. The announcement covers:
- fictitious establishments: a definition, and fines of AED 200,000 to 1 million
- extra maternity leave beyond 60 days, on conditions the Cabinet will set
- unauthorised absence: a foreign worker may return to the employer or move to a new one, under set procedures
- absence caused by forced labour or exploitation: not counted as unauthorised, and wages are kept

It gives no decree number, article numbers or start date, and we did not find the official text on 30 December 2026.
The PDFs used here are older. Answers about these four subjects may be out of date.

## From PDF to text
The PDFs show two book pages side by side, and the order of the text inside the file is not the reading order. These
problems were found and handled in `src/uae_rag/layout.py` and `articles.py`:

| Problem | What was done |
|---|---|
| Common tools moved numbers to another place in the line: "(6) six months" came out as "(6)" at the start of the line | Each line is rebuilt from the position of its letters |
| Arabic digits came out reversed: 14 as 41 | Numbers are turned back, including 100,000 and 50،000 |
| The English file has hidden copies of text that runs on to the next page (Article 60 was unreadable) | Text outside the visible area is left out |
| Vowel marks landed on the wrong letter: يصُدر for يُصدر | Marks are matched to letters by their position in this font |
| Terms and meanings in the definitions tables were mixed | Tables are read by column |
| Page numbers and amendment notes fell inside articles | Page numbers are removed. Notes go to the end of their article |

`text` keeps the ministry's wording, including its mistakes. Only layout is changed: line breaks, joined letters such as
"ﬁ", and the stretch mark (ـ) that fills out Arabic lines. The introductions before Article 1, contents pages and
signatures are left out.

## How the text was checked
- **Against page images:** 24 Arabic articles were compared with images of their pages: labour law 8, 9, 17 to 19, 25 to 31, 44 and
  51 to 54, and resolution 8, 9, 17 and 25 to 28. Article 19 was compared up to clause 3 and Article 54 up to clause 3;
  article 9 of the resolution up to the first line of clause 4.
  One error was found: 50،000 in Article 54 came out as 000،50. It was fixed, and a test covers it. No wrong or missing
  word was found.
- **Definitions:** the first version paired some terms with the wrong meaning on PDF page 7. It was fixed, tested, and that page
  compared with its image.
- **By script, whole text:** every line on the article pages is in a passage. Every Arabic and English word also appears in
  the output of a second tool (pypdf), except three Arabic words. pypdf had broken those three.
- **Arabic against English:** clause numbers and figures were compared for all 113 articles. Every difference was compared,
  and the ones that matter are in the next section.
- **Length:** with the tokenizer of `multilingual-e5-small`, the longest passage with its title is 370 tokens in English and
  435 in Arabic, below the 512 limit.

The Arabic articles not listed above were checked by script only. No check here has been
confirmed by a person yet.

## Where the Arabic and English texts say different things
Each was compared on images of both PDF pages. The app shows a warning on these four articles, in the language of the
question, from `data/text_differences.json`. Other differences may exist: only numbers were compared for every article.

| Article | English text | Arabic text |
|---|---|---|
| Law 39(1)(c), penalty deduction | "not less than" 5 days' wage per month | not more than 5 days' wage |
| Law 42(9), end of the contract | the worker **fails** to fulfil the conditions for renewing the work permit | the worker **fulfils** them |
| Law 54(3), challenging a ministry decision | Court of Appeal | Court of First Instance |
| Law 54(2), claims of any size | the ministry decides if **neither** party broke an earlier settlement | if **a** party did not keep to it |
| Resolution 12(3), non-competition clause | does not apply if the contract ended because of the employer | words are missing, so the sentence is not complete |

## Mistakes and differences in the official PDFs
They are kept as printed, except the first one, which would lose an article.
- English resolution: the number "Article (2)" is missing above "Classification of Establishments". The contents page and
  the Arabic PDF have it, so the code adds the number.
- Arabic resolution, Article 9(2)(b): the figure is (300) but the words say three hundred thousand, as in English.
- Arabic resolution, Article 26: the list starts at 3 instead of 1.
- Arabic law, Article 19(2): (25) has no percent sign, but the words say twenty-five percent.
- Law, Article 60(1): English has items a to f. Arabic has five, because it joins e and f.
- Resolution, Article 7(2): Arabic has five items. English has four, because it joins documents and fees.
- Law, Articles 58 to 64 share one printed title, "Penalties".
