"""
Step 2 - HTML parsing of Arbeitnow job descriptions.

Input : arbeitnow_jobs.csv          (raw scraped data, never modified)
Output: data/processed/jobs_parsed.csv

What it does
1. Detects whether a description is HTML or already plain text.
2. HTML      -> BeautifulSoup: drop junk tags, keep bullets/headings as
                separate lines, convert entities (&amp; -> &).
   Plain text -> only unescape entities and normalise whitespace.
3. Extracts the "requirements" section (e.g. "Your profile", "Ihr Profil")
   with a keyword heuristic, so skills can later be counted only where
   they are actually demanded.
4. Saves raw + cleaned columns side by side (raw data is kept).

Run from the project folder:  python scripts/02_parse_html.py
"""

import html
import re
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

# ---------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parent.parent
RAW_FILE = ROOT / "arbeitnow_jobs.csv"
OUT_DIR = ROOT / "data" / "processed"
OUT_FILE = OUT_DIR / "jobs_parsed.csv"

# ---------------------------------------------------------------- settings
# A description counts as HTML if it contains at least one real tag.
HTML_TAG = re.compile(r"<\s*/?\s*[a-zA-Z][a-zA-Z0-9]*[^>]*>")

# Tags whose content is never useful text.
JUNK_TAGS = ["script", "style", "img", "iframe", "noscript", "svg"]

# Tags that start a new line (otherwise words from neighbouring blocks merge,
# e.g. "<li>Python</li><li>SQL</li>" would become "PythonSQL").
BLOCK_TAGS = ["p", "div", "section", "li", "ul", "ol", "br", "hr", "tr",
              "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "td"]

# Headings that open the requirements section (English + German).
REQ_START = [
    r"your profile", r"requirements", r"qualifications", r"what you bring",
    r"what you('ll)? need", r"who you are", r"about you", r"your skills",
    r"skills you('ll| will)? need", r"(minimum|basic|preferred) qualifications",
    r"what we('re)? looking for", r"what you should bring",
    r"must[- ]haves?", r"you have", r"we('re)? looking for",
    r"ihr profil", r"dein profil", r"anforderungen", r"qualifikationen?",
    r"was (du|sie) mitbring(st|en)", r"das bring(st du|en sie) mit",
    r"wir erwarten", r"deine skills", r"ihre kenntnisse",
]
# Headings that close it (usually what the company offers / how to apply).
REQ_END = [
    r"what we offer", r"we offer", r"benefits", r"perks", r"why join",
    r"why us", r"how to apply", r"about us", r"nice to have",
    r"wir bieten", r"was wir (dir|ihnen) bieten", r"unser angebot",
    r"deine vorteile", r"ihre vorteile", r"benefits", r"bewerbung",
    r"über uns", r"kontakt",
]
REQ_START_RE = re.compile(r"(?i)\b(" + "|".join(REQ_START) + r")\b\s*[:?!]?")
REQ_END_RE = re.compile(r"(?i)\b(" + "|".join(REQ_END) + r")\b")
MAX_REQ_CHARS = 3000  # safety cap if no end heading is found


# ---------------------------------------------------------------- functions
def is_html(text: str) -> bool:
    return bool(HTML_TAG.search(text))


def normalise_whitespace(text: str) -> str:
    """Collapse spaces inside lines, drop empty lines."""
    text = text.replace("\xa0", " ")           # &nbsp;
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def parse_html(raw: str) -> str:
    """HTML description -> readable plain text, one block per line."""
    soup = BeautifulSoup(raw, "lxml")

    for tag in soup(JUNK_TAGS):
        tag.decompose()

    # Mark bullet points so the list structure survives.
    for li in soup.find_all("li"):
        li.insert(0, "- ")

    # Put a line break around every block element.
    for tag in soup.find_all(BLOCK_TAGS):
        tag.insert_before("\n")
        tag.insert_after("\n")

    # get_text also turns entities like &amp; into &.
    text = soup.get_text(separator=" ")
    text = html.unescape(text)                 # catch double-escaped entities
    text = normalise_whitespace(text)
    text = re.sub(r"^-\s*\n", "- ", text, flags=re.M)  # lone "-" + next line
    text = re.sub(r"^- +", "- ", text, flags=re.M)     # "-   Python" -> "- Python"
    return text


def clean_plain(raw: str) -> str:
    """Already-plain description: unescape entities, normalise whitespace."""
    return normalise_whitespace(html.unescape(raw))


MAX_HEADING_WORDS = 10  # a line this short is treated as a heading


def _is_heading(line: str) -> bool:
    return 0 < len(line.split()) <= MAX_HEADING_WORDS and not line.startswith("- ")


def _from_lines(text: str) -> str:
    """Structured text (from HTML): only short heading lines count."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if _is_heading(line) and REQ_START_RE.search(line):
            section = []
            for nxt in lines[i + 1:]:
                if _is_heading(nxt) and REQ_END_RE.search(nxt):
                    break
                section.append(nxt)
            return "\n".join(section)
    return ""


def _from_flat(text: str) -> str:
    """Flat text (one long line): first keyword up to the next end keyword."""
    start = REQ_START_RE.search(text)
    if not start:
        return ""
    rest = text[start.end():]
    end = REQ_END_RE.search(rest)
    return rest[: end.start()] if end else rest


def extract_requirements(text: str) -> str:
    """Return the requirements section, or '' if no heading is found.

    Heuristic: starts at the first requirements heading, ends at the next
    'what we offer'-style heading (or after MAX_REQ_CHARS). Uses real
    heading lines when the text has line breaks, else keyword matching.
    """
    # Structured text: trust only real headings (a wrong section is worse
    # than none). Flat text has no headings, so keyword matching is all we have.
    section = _from_lines(text) if "\n" in text else _from_flat(text)
    return section[:MAX_REQ_CHARS].strip(" :\n")


def word_count(text: str) -> int:
    return len(re.findall(r"\w+", text))


# ---------------------------------------------------------------- main
def main() -> None:
    df = pd.read_csv(RAW_FILE)
    df["description"] = df["description"].fillna("").astype(str)
    print(f"Loaded {len(df):,} postings from {RAW_FILE.name}")

    df = df.rename(columns={"description": "description_raw"})
    df["was_html"] = df["description_raw"].apply(is_html)
    df["description_clean"] = [
        parse_html(t) if h else clean_plain(t)
        for t, h in zip(df["description_raw"], df["was_html"])
    ]
    df["requirements"] = df["description_clean"].apply(extract_requirements)
    df["has_requirements"] = df["requirements"].str.len() > 0
    df["n_words_clean"] = df["description_clean"].apply(word_count)

    # ---- quality checks (numbers for the "challenges" slide) ----------
    left_tags = df["description_clean"].str.contains(HTML_TAG).sum()
    left_ent = df["description_clean"].str.contains(r"&[a-z]+;|&#\d+;").sum()
    print(f"HTML descriptions parsed      : {df['was_html'].sum():,}")
    print(f"Already plain text            : {(~df['was_html']).sum():,}")
    print(f"Tags left after parsing       : {left_tags}")
    print(f"Entities left after parsing   : {left_ent}")
    print(f"Empty after parsing           : {(df['n_words_clean'] == 0).sum()}")
    print("Requirements section found    :")
    print(df.groupby("was_html")["has_requirements"].mean()
            .rename({True: "  HTML rows", False: "  plain rows"})
            .map("{:.0%}".format).to_string())

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # utf-8-sig adds a BOM marker so Excel shows ö, ä, ü, — correctly
    df.to_csv(OUT_FILE, index=False, encoding="utf-8-sig")
    print(f"Saved -> {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
