"""
Step 2 - HTML parsing of Arbeitnow job descriptions.

Input : arbeitnow_jobs_full.csv     (raw scraped data, never modified)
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
RAW_FILE = ROOT / "arbeitnow_jobs_full.csv"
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
    r"what we('re| are)? looking for( in you)?", r"what you should bring",
    r"must[- ]haves?", r"you have", r"we('re| are)? looking for",
    r"who we('re| are) looking for", r"what you('ll| will) need( to (thrive|succeed))?",
    r"what you('ll| will)? bring( to the (team|table|role))?",
    r"skills (and|&) experience", r"experience (and|&) skills",
    r"(key|required|essential) skills", r"(the )?ideal candidate",
    r"your background", r"your experience", r"is this you",
    r"what makes you a (great|good) fit", r"you should have",
    r"requirements (and|&) qualifications",
    r"what we look for", r"we expect you to have", r"our (humble )?expectations",
    r"you may be a (good|great) fit if you", r"your superpowers", r"your skills",
    r"what we expect( from you)?", r"what we require", r"(candidate|ideal) profile",
    r"you should apply if", r"you might thrive in this role if( you)?",
    r"^profile?$",
    # German
    r"ihr profil", r"dein profil", r"anforderungen", r"qualifikation(en)?",
    r"anforderungsprofil", r"was (du|sie) mitbring(st|en)",
    r"das bring(st du|en sie) mit", r"du bringst mit", r"sie bringen mit",
    r"das solltest du mitbringen", r"das sollten sie mitbringen",
    r"das zeichnet (dich|sie) aus", r"was wir (uns )?(von (dir|ihnen) )?(erwarten|wünschen)",
    r"wir erwarten", r"deine skills", r"ihre kenntnisse",
    r"deine qualifikationen", r"ihre qualifikationen", r"dein background",
    r"voraussetzungen", r"was (dich|sie) auszeichnet", r"wen wir suchen",
    r"(deine|ihre) kompetenzen", r"(dein|ihr) skillset", r"profil(?=\s*:)",
    r"das ist uns wichtig",
    # French
    r"profil recherché", r"profil souhaité", r"votre profil", r"ton profil",
    r"compétences (requises|attendues|recherchées)", r"(vos|tes) compétences",
    r"qualifications requises", r"ce que nous recherchons",
    r"ce que (tu apportes|vous apportez)",
    r"(le )?profil (que nous recherchons|idéal)", r"^compétences$",
    # Dutch
    r"jouw profiel", r"uw profiel", r"wat (wij|we) vragen", r"wat vragen (wij|we)",
    r"wat breng (je|jij) mee", r"functie-?eisen", r"functievereisten", r"vereisten",
    r"wie ben (je|jij)", r"wie (jij|je) bent", r"wij vragen", r"wat (jij|je) brengt",
    r"wat neem (je|jij) mee", r"wat heb (je|jij) nodig", r"wat (wij|we) zoeken",
    r"jouw (achtergrond|kwaliteiten|ervaring)",
    r"dit breng (je|jij) mee", r"dit ben jij", r"wat (wij|we) verwachten",
]
# Sentence starters that usually open the requirements list in German,
# Dutch and French ads. Used ONLY when no heading above is found.
REQ_START_SOFT = [
    r"du hast", r"du verfügst über", r"sie verfügen über", r"sie haben",
    r"idealerweise", r"(jij|je) hebt", r"vous (avez|possédez|disposez)",
    r"you are",
]
# Headings that close it (usually what the company offers / how to apply).
REQ_END = [
    r"what we offer", r"we offer", r"benefits", r"perks", r"why join",
    r"why us", r"how to apply", r"about us", r"nice[- ]to[- ]haves?",
    r"why you('ll| will) love", r"what('s| is) in it for you",
    r"wir bieten", r"was wir (dir|ihnen) bieten", r"unser angebot",
    r"das bieten wir", r"deine vorteile", r"ihre vorteile", r"bewerbung",
    r"über uns", r"kontakt",
    r"ce que nous (offrons|proposons)", r"nous offrons", r"avantages",
    r"ce que nous (t|vous)'(offrons|proposons)",
    r"wat (wij|we) bieden", r"wat bieden (wij|we)", r"arbeidsvoorwaarden",
    r"find jobs in [\w ]+ on arbeitnow", r"equal opportunity",
    r"our commitment to diversity",
]
# Curly apostrophes (what you’ll need) are matched as straight ones:
# both are one character, so positions in the text stay the same.
APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "´": "'", "`": "'"})
REQ_START_RE = re.compile(r"(?i)\b(" + "|".join(REQ_START) + r")\b\s*[:?!]?")
REQ_END_RE = re.compile(r"(?i)\b(" + "|".join(REQ_END) + r")\b")
REQ_SOFT_RE = re.compile(r"(?i)\b(" + "|".join(REQ_START_SOFT) + r")\b")
MAX_REQ_CHARS = 3000  # safety cap if no end heading is found
MIN_REQ_WORDS = 10    # shorter sections are treated as false matches


# ---------------------------------------------------------------- functions
# HTML that was escaped once more during scraping ("&lt;p&gt;" instead of "<p>")
ESCAPED_TAG = re.compile(r"&lt;\s*/?\s*[a-zA-Z][a-zA-Z0-9]*")


def unescape_html(text: str) -> str:
    """Turn escaped HTML ("&lt;p&gt;...") back into real tags."""
    return html.unescape(text) if ESCAPED_TAG.search(text) else text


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
        if _is_heading(line) and REQ_START_RE.search(line.translate(APOSTROPHES)):
            section = []
            for nxt in lines[i + 1:]:
                if _is_heading(nxt) and REQ_END_RE.search(nxt.translate(APOSTROPHES)):
                    break
                section.append(nxt)
            return "\n".join(section)
    # No heading: start at the first line that begins like a requirement
    # ("Du hast ...", "Jij hebt ...", "- Idealerweise ..."), keeping that line.
    for i, line in enumerate(lines):
        m = REQ_SOFT_RE.match(line.lstrip("- ").translate(APOSTROPHES))
        if m:
            section = []
            for nxt in lines[i:]:
                if _is_heading(nxt) and REQ_END_RE.search(nxt.translate(APOSTROPHES)):
                    break
                section.append(nxt)
            return "\n".join(section)
    return ""


def _from_flat(text: str) -> str:
    """Flat text (one long line): first keyword up to the next end keyword.

    A heading keyword is cut off; a soft sentence starter ("Du hast ...")
    is kept, because it is already part of the first requirement.
    """
    norm = text.translate(APOSTROPHES)       # same length -> same positions
    start = REQ_START_RE.search(norm)
    begin = start.end() if start else None
    if not start:
        soft = REQ_SOFT_RE.search(norm)
        if not soft:
            return ""
        begin = soft.start()
    end = REQ_END_RE.search(norm, begin + 1)
    return text[begin: end.start() if end else None]


def extract_requirements(text: str) -> str:
    """Return the requirements section, or '' if no heading is found.

    Heuristic: starts at the first requirements heading, ends at the next
    'what we offer'-style heading (or after MAX_REQ_CHARS). Uses real
    heading lines when the text has line breaks, else keyword matching.
    """
    # Structured text: trust only real headings (a wrong section is worse
    # than none). Flat text has no headings, so keyword matching is all we have.
    section = _from_lines(text) if "\n" in text else _from_flat(text)
    section = section[:MAX_REQ_CHARS].strip(" :\n")
    # A "section" of a few words is a false match (e.g. "Anforderungen" in
    # a normal sentence, or a heading directly followed by the next one).
    return section if len(section.split()) >= MIN_REQ_WORDS else ""


def word_count(text: str) -> int:
    return len(re.findall(r"\w+", text))


# ---------------------------------------------------------------- main
def main() -> None:
    df = pd.read_csv(RAW_FILE)
    df["description"] = df["description"].fillna("").astype(str)
    print(f"Loaded {len(df):,} postings from {RAW_FILE.name}")

    # The full scrape also stores the original HTML (description_html).
    # Use it when present: headings and bullet points survive, so the
    # requirements section is found more reliably than in flattened text.
    # Fall back to the flattened 'description' where the HTML is missing.
    if "description_html" in df.columns:
        html_src = df["description_html"].fillna("").astype(str)
        df["description"] = html_src.where(html_src.str.strip() != "",
                                           df["description"])
        df = df.drop(columns="description_html")

    n_escaped = df["description"].str.contains(ESCAPED_TAG).sum()
    df["description"] = df["description"].apply(unescape_html)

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
    print(f"Escaped HTML unescaped first  : {n_escaped:,}")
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
