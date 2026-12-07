# Data – Arbeitnow job postings

Source: Arbeitnow job board API · collected 29 Nov – 6 Dec 2026 · 6,266 postings collected → **6,182 unique postings** after removing 84 duplicates

**Duplicates** = same job title, company and description text (the same job posted twice).
The first posting is kept; the copies are listed in `processed/duplicates_removed.csv`.
The same job in a *different* city or with different text is kept as its own posting.

## Pipeline

| Step | Script | Output |
|---|---|---|
| 1. Scraping | *(scraping script)* | `../arbeitnow_jobs.csv` (raw, never edited, not published) |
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
| `jobs` | cleaned data, unique postings only (6,182) – **use this for the analysis** |
| `duplicates_removed` | the 84 removed copies and which posting each one duplicates |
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
| `was_html` | 1 = description was HTML before parsing |
| `has_requirements` | 1 = a requirements section ("Your profile", "Ihr Profil", "What we are looking for", "Profil recherché", ...) was found – 4,748 of 6,182 postings (77 %) |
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
- 14.5 % of countries and 27 % of seniority levels are unknown.
- 5,048 of 6,266 descriptions were already flattened to plain text when scraped, so
  their requirements section is found by keyword only (less precise than for HTML).
- The data covers Europe (DE 32 %, UK 18 %, NL 16 %, FR 9 %, CH 7 %), not only Germany.
