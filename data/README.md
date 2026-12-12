# Data – Arbeitnow job postings

Source: Arbeitnow job board API · posted 29 Nov – 11 Dec 2026 · 10,019 postings collected → **9,735 unique postings** after removing 284 duplicates

**Duplicates** = same job title, company and description text (the same job posted twice).
The first posting is kept; the copies are listed in `processed/duplicates_removed.csv`.
The same job in a *different* city or with different text is kept as its own posting.

## Pipeline

| Step | Script | Output |
|---|---|---|
| 1. Scraping | *(scraping script)* | `../arbeitnow_jobs_full.csv` (raw, never edited, not published) |
| 2. HTML parsing | `scripts/02_parse_html.py` | `processed/jobs_parsed.csv` |
| 3. Cleaning | `scripts/03_clean.py` | `processed/jobs_clean.csv`, `processed/duplicates_removed.csv`, `lookup/tag_categories.csv` |
| 4. Storage | `scripts/04_store.py` | `jobs.db` |

Re-run everything (from the project folder):

```
pip install -r requirements.txt
python scripts/02_parse_html.py
python scripts/03_clean.py
python scripts/04_store.py
```

## Database `jobs.db` (SQLite)

| Table | Content |
|---|---|
| `jobs` | cleaned data, unique postings only (9,735) – **use this for the analysis** |
| `duplicates_removed` | the 284 removed copies and which posting each one duplicates |
| `job_tags` | one row per posting–tag pair |
| `tag_categories` | lookup: tag → job category |
| `metadata` | source, collection window, build date |

### Columns in `jobs`

| Column | Meaning |
|---|---|
| `slug` | unique posting ID |
| `title_clean` | job title without gender tags such as (m/w/d) |
| `company` | employer |
| `category` | one of 15 job categories (from title, else tags) |
| `category_source` | `title`, `tags` or `none` |
| `seniority` | intern/student, entry, experienced, senior, lead, unknown |
| `employment_type` | full-time, part-time, internship, working student, freelance, minijob, unknown |
| `contract` | permanent, fixed-term, unknown |
| `city`, `country` | standardised location; `Remote` if fully remote |
| `remote` | 1 = remote |
| `language` | language of the description (en, de, nl, fr, ...) |
| `posted_date` | date posted (YYYY-MM-DD) |
| `was_html` | 1 = description was HTML before parsing (all postings in the full scrape) |
| `has_requirements` | 1 = a requirements section ("Your profile", "Ihr Profil", "What we are looking for", "Profil recherché", ...) was found – 8,616 of 9,735 postings (88.5 %) |
| `n_words_clean` | words in the cleaned description |
| `description_clean` | full description as plain text |
| `requirements` | requirements section only (empty if not found) |

## Using the data in Python

```python
import sqlite3, pandas as pd
con = sqlite3.connect("data/jobs.db")
df = pd.read_sql("SELECT * FROM jobs", con)

# e.g. only German postings in Germany
de = pd.read_sql("SELECT * FROM jobs WHERE country='Germany' AND language='de'", con)
```

## Known limitations

- Category, seniority and location come from keyword rules – check a sample by hand.
- 14 % of countries and 28 % of seniority levels are unknown.
- Descriptions are parsed from the original HTML (`description_html`); 1,999 of them were
  HTML-escaped twice in the scrape and are unescaped before parsing.
- The data covers Europe (DE 33 %, UK 21 %, NL 13 %, FR 9 %, CH 7 %), not only Germany.
