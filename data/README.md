# Data – Arbeitnow job postings

Source: Arbeitnow job board API · collected 29 Nov – 6 Dec 2026 · 6,266 postings (6,182 without duplicates)

## Pipeline

| Step | Script | Output |
|---|---|---|
| 1. Scraping | *(scraping script)* | `../arbeitnow_jobs.csv` (raw, never edited) |
| 2. HTML parsing | `scripts/02_parse_html.py` | `processed/jobs_parsed.csv` |
| 3. Cleaning | `scripts/03_clean.py` | `processed/jobs_clean.csv`, `lookup/tag_categories.csv` |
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
| `raw_jobs` | scraped data exactly as collected |
| `jobs` | cleaned data, one row per posting (key: `slug`) |
| `job_tags` | one row per posting–tag pair |
| `tag_categories` | lookup: tag → job category |
| `metadata` | source, collection window, build date |
| `jobs_analysis` (view) | `jobs` without duplicates – **use this for the analysis** |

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
| `is_duplicate` | 1 = same title, company and text as an earlier posting |
| `was_html` | 1 = description was HTML before parsing |
| `has_requirements` | 1 = a requirements section ("Your profile", "Ihr Profil") was found |
| `n_words_clean` | words in the cleaned description |
| `description_clean` | full description as plain text |
| `requirements` | requirements section only (empty if not found) |

## Using the data in Python

```python
import sqlite3, pandas as pd
con = sqlite3.connect("data/jobs.db")
df = pd.read_sql("SELECT * FROM jobs_analysis", con)

# e.g. only German postings in Germany
de = pd.read_sql("SELECT * FROM jobs_analysis WHERE country='Germany' AND language='de'", con)
```

## Known limitations

- Category, seniority and location come from keyword rules – check a sample by hand.
- 14.5 % of countries and 27 % of seniority levels are unknown.
- 5,048 of 6,266 descriptions were already flattened to plain text when scraped, so
  their requirements section is found by keyword only (less precise than for HTML).
- The data covers Europe (DE 32 %, UK 18 %, NL 16 %, FR 9 %, CH 7 %), not only Germany.
