"""
Step 4 - Data storage.

Puts the cleaned data into ONE SQLite database, so the whole group works
with the same data and can query it with SQL or pandas.

Input : data/processed/jobs_clean.csv          (output of 03_clean.py)
        data/processed/duplicates_removed.csv  (output of 03_clean.py)
        data/lookup/tag_categories.csv         (output of 03_clean.py)
        arbeitnow_jobs_full.csv                (raw data - only read to check
                                                that no posting was lost; NOT stored)
Output: data/jobs.db

Tables
  jobs                cleaned data, unique postings only  -> use this for the analysis
  job_tags            one row per (posting, tag)  -> a posting can have many tags
  tag_categories      lookup: tag -> job category
  duplicates_removed  copies removed during cleaning, and which posting they copy
  metadata            when / from what the database was built

The raw scraped data is deliberately not stored here: it stays in
arbeitnow_jobs_full.csv, which is not published.

Why SQLite?
  - one portable file, no server, built into Python (sqlite3)
  - long descriptions with commas / line breaks are stored safely
    (in CSV they can break the file when opened in Excel)
  - tables are linked by slug, so data is not repeated

Run from the project folder:  python scripts/04_store.py
"""

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_FILE = ROOT / "arbeitnow_jobs_full.csv"
CLEAN_FILE = ROOT / "data" / "processed" / "jobs_clean.csv"
LOOKUP_FILE = ROOT / "data" / "lookup" / "tag_categories.csv"
DUP_FILE = ROOT / "data" / "processed" / "duplicates_removed.csv"
DB_FILE = ROOT / "data" / "jobs.db"

SCHEMA = """
CREATE TABLE jobs (
    slug              TEXT PRIMARY KEY,
    title_clean       TEXT NOT NULL,
    company           TEXT,
    category          TEXT NOT NULL,
    category_source   TEXT,      -- title / tags / none
    seniority         TEXT,      -- intern/student, entry, experienced, senior, lead, unknown
    employment_type   TEXT,      -- full-time, part-time, internship, ...
    contract          TEXT,      -- permanent, fixed-term, unknown
    city              TEXT,
    country           TEXT,
    remote            INTEGER,   -- 1 = remote
    language          TEXT,      -- en, de, nl, fr, ...
    posted_date       TEXT,      -- YYYY-MM-DD
    url               TEXT,
    was_html          INTEGER,   -- 1 = description was HTML
    has_requirements  INTEGER,   -- 1 = requirements section found
    n_words_clean     INTEGER,
    description_clean TEXT,
    requirements      TEXT
);

CREATE TABLE job_tags (
    slug TEXT NOT NULL REFERENCES jobs(slug),
    tag  TEXT NOT NULL,
    PRIMARY KEY (slug, tag)
);

CREATE TABLE tag_categories (
    tag        TEXT PRIMARY KEY,
    n_postings INTEGER,
    category   TEXT
);

CREATE TABLE duplicates_removed (
    slug         TEXT PRIMARY KEY,
    title        TEXT,
    company      TEXT,
    location     TEXT,
    duplicate_of TEXT REFERENCES jobs(slug)   -- the posting that was kept
);

CREATE TABLE metadata (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE INDEX idx_jobs_category ON jobs(category);
CREATE INDEX idx_jobs_country  ON jobs(country);
CREATE INDEX idx_jobs_language ON jobs(language);
CREATE INDEX idx_tags_tag      ON job_tags(tag);
"""

JOB_COLS = ["slug", "title_clean", "company", "category", "category_source",
            "seniority", "employment_type", "contract", "city", "country",
            "remote", "language", "posted_date", "url",
            "was_html", "has_requirements", "n_words_clean",
            "description_clean", "requirements"]
BOOL_COLS = ["remote", "was_html", "has_requirements"]


def to_int_bool(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """SQLite has no boolean type: store True/False as 1/0."""
    for c in cols:
        df[c] = df[c].astype(str).str.lower().map({"true": 1, "false": 0})
    return df


def main() -> None:
    clean = pd.read_csv(CLEAN_FILE)
    lookup = pd.read_csv(LOOKUP_FILE)
    dups = pd.read_csv(DUP_FILE)
    # raw data: only slugs and dates, for the checks and metadata
    raw = pd.read_csv(RAW_FILE, usecols=["slug", "created_at"])

    # one row per (posting, tag); same splitting as in 03_clean.py
    job_tags = (clean[["slug", "tags"]].dropna()
                .assign(tag=lambda d: d["tags"].str.split(";"))
                .explode("tag"))
    job_tags["tag"] = job_tags["tag"].str.strip()
    job_tags = (job_tags[job_tags["tag"] != ""][["slug", "tag"]]
                .drop_duplicates())

    jobs = to_int_bool(clean[JOB_COLS].copy(), BOOL_COLS)

    # ---- checks before writing -------------------------------------------
    raw_slugs = set(raw["slug"])
    assert jobs["slug"].is_unique, "jobs must not contain duplicates"
    assert set(jobs["slug"]) <= raw_slugs, "every cleaned job must come from the raw data"
    assert set(dups["slug"]) <= raw_slugs, "every removed duplicate must come from the raw data"
    assert len(jobs) + len(dups) == len(raw), \
        "every raw posting must be either kept or listed as duplicate"

    # rebuild from scratch every run -> always matches the CSV files
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    DB_FILE.unlink(missing_ok=True)
    with sqlite3.connect(DB_FILE) as con:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(SCHEMA)
        jobs.to_sql("jobs", con, if_exists="append", index=False)
        job_tags.to_sql("job_tags", con, if_exists="append", index=False)
        lookup.to_sql("tag_categories", con, if_exists="append", index=False)
        dups.to_sql("duplicates_removed", con, if_exists="append", index=False)

        dates = pd.to_datetime(raw["created_at"])
        meta = {
            "source": "Arbeitnow job board API (arbeitnow.com)",
            "collection_window": f"{dates.min():%Y-%m-%d} to {dates.max():%Y-%m-%d}",
            "n_postings_collected": len(raw),
            "n_duplicates_removed": len(dups),
            "n_postings_unique": len(jobs),
            "built_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "built_by": "scripts/04_store.py",
        }
        con.executemany("INSERT INTO metadata VALUES (?, ?)",
                        [(k, str(v)) for k, v in meta.items()])

        # ---- report ---------------------------------------------------
        print(f"Saved -> {DB_FILE.relative_to(ROOT)} "
              f"({DB_FILE.stat().st_size / 1e6:.1f} MB)\n")
        for t in ["jobs", "duplicates_removed", "job_tags",
                  "tag_categories", "metadata"]:
            n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            print(f"  {t:18} {n:6,} rows")
        print(f"\n  Checks passed: {len(raw):,} collected = {len(jobs):,} kept "
              f"+ {len(dups):,} duplicates removed (raw data not stored)")

        print("\nExample query - postings per category:")
        print(pd.read_sql("""SELECT category, COUNT(*) AS n
                             FROM jobs GROUP BY category
                             ORDER BY n DESC LIMIT 5""", con).to_string(index=False))


if __name__ == "__main__":
    main()
