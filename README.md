# AI Skills Beyond Tech Jobs – Arbeitnow Job Postings

Seminar project *Webscraping and Textual Analysis in Python* – Group 7 (Data Explorers)

## Research question

**Do employers expect AI skills only in tech jobs, or in all kinds of jobs?**

1. Which job categories ask for AI skills?
2. Do companies really need AI skills, or just talk about AI?
   (AI in the requirements section vs. only in the company description)
3. Do English and German job ads differ? (compared within Germany)

## Data

6,266 job postings from the [Arbeitnow](https://www.arbeitnow.com) job board API,
collected 29 Nov – 6 Dec 2026, across all job categories.
Postings come from Germany (32 %), the UK (18 %), the Netherlands (16 %),
France (9 %), Switzerland (7 %) and others.

See [data/README.md](data/README.md) for all tables and columns.

## Pipeline

| Step | Script | Output |
|---|---|---|
| 1. Scraping | *(not included)* | `arbeitnow_jobs.csv` – raw data, not published |
| 2. HTML parsing | [scripts/02_parse_html.py](scripts/02_parse_html.py) | `data/processed/jobs_parsed.csv` |
| 3. Cleaning | [scripts/03_clean.py](scripts/03_clean.py) | `data/processed/jobs_clean.csv`, `data/lookup/tag_categories.csv` |
| 4. Storage | [scripts/04_store.py](scripts/04_store.py) | `data/jobs.db` (SQLite) |

**Included in this repo:** the cleaned data (`data/processed/jobs_clean.csv`),
the database (`data/jobs.db`) and the tag lookup – ready for analysis.
**Not included:** the raw scraped CSV. To re-run the pipeline, place it as
`arbeitnow_jobs.csv` in the project folder.

## Quick start

```bash
pip install -r requirements.txt
```

```python
import sqlite3, pandas as pd
con = sqlite3.connect("data/jobs.db")
df = pd.read_sql("SELECT * FROM jobs_analysis", con)   # cleaned, no duplicates
```

Re-run the pipeline (needs the raw CSV):

```bash
python scripts/02_parse_html.py
python scripts/03_clean.py
python scripts/04_store.py
```

## Tools

Python · BeautifulSoup + lxml (HTML parsing) · pandas (cleaning) ·
langdetect (language detection) · sqlite3 (storage).
Scripts were developed with the help of an AI coding assistant (Claude Code).
