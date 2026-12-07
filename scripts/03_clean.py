"""
Step 3 - Data cleaning.

Input : data/processed/jobs_parsed.csv   (output of 02_parse_html.py)
Output: data/processed/jobs_clean.csv          (unique postings only)
        data/processed/duplicates_removed.csv  (which copies were removed)
        data/lookup/tag_categories.csv         (every tag -> category, for review)

New columns
  title_clean      job title without gender tags such as (m/w/d)
  category         broad job category (from title, then tags)
  category_source  'title', 'tags' or 'none' (how the category was found)
  seniority        intern/student, entry, experienced, senior, lead, unknown
  employment_type  full-time, part-time, internship, working student,
                   freelance, minijob, unknown
  contract         permanent, fixed-term, unknown
  city, country    standardised location ('Remote' if fully remote)
  language         language of the description (en, de, fr, nl, ...)
  posted_date      created_at as a real date

Duplicates (same title, company and text) are removed: the first posting
is kept, the copies are listed in duplicates_removed.csv.

Rules are plain keyword lists below: edit them if the group disagrees
with a decision, then re-run.

Run from the project folder:  python scripts/03_clean.py
"""

import re
from pathlib import Path

import pandas as pd
from langdetect import DetectorFactory, LangDetectException, detect

# ---------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parent.parent
IN_FILE = ROOT / "data" / "processed" / "jobs_parsed.csv"
OUT_FILE = ROOT / "data" / "processed" / "jobs_clean.csv"
DUP_FILE = ROOT / "data" / "processed" / "duplicates_removed.csv"
LOOKUP_DIR = ROOT / "data" / "lookup"
TAG_LOOKUP_FILE = LOOKUP_DIR / "tag_categories.csv"

DetectorFactory.seed = 0  # make language detection reproducible


# ================================================================ 1. TITLES
# Gender markers in brackets: (m/w/d), (f/m/x), (all genders), (H/F), (gn) ...
GENDER_TOKEN = r"(?:m|w|d|f|x|h|a|e|i|gn|div|divers|diverse|all|all genders?|alle geschlechter|mwd|fmd)"
GENDER_BRACKET = re.compile(
    rf"[\(\[]\s*{GENDER_TOKEN}(?:\s*[/|,\*]\s*{GENDER_TOKEN})*\s*[\)\]]",
    re.IGNORECASE,
)
# Same markers without brackets at the end: "Engineer - m/w/d", "Engineer m/f/d"
GENDER_TAIL = re.compile(
    r"[\s\-–,]*\b[mwfdx]\s*/\s*[mwfdx]\s*(?:/\s*[mwfdx])?\s*$", re.IGNORECASE
)


def clean_title(title: str) -> str:
    t = GENDER_BRACKET.sub("", str(title))
    t = GENDER_TAIL.sub("", t)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip(" -–|,*")


# ================================================================ 2. CATEGORIES
# Order matters: the FIRST matching category wins.
# Business functions (HR, Sales, Marketing, Finance, Customer Service) are
# checked BEFORE Data & AI on purpose: an "AI Sales Specialist" is a sales
# job, so the category reflects the job's function, not a buzzword in it.
#   "Data Engineer"  -> Data & AI   (checked before Engineering)
#   "Sales Engineer" -> Sales       (checked before Engineering)
DATA_AI_RULE = ("Data & AI", [
    r"data", r"\bai\b", r"\bki\b", r"\bia\b", r"machine learning", r"\bml\b",
    r"\bllm", r"analytics", r"business intelligence", r"\bbi\b",
    r"artificial intelligence", r"deep learning", r"computer vision",
    r"\bnlp\b", r"statistic", r"daten",
])
CATEGORY_RULES = [
    ("HR & Recruiting", [
        r"recruit", r"talent", r"\bhr\b", r"human resources", r"\bpeople\b",
        r"personnel", r"personal(?:referent|sachbearbeiter|wesen|leiter)",
        r"payroll", r"lohn", r"entgelt",
    ]),
    ("Sales & Business Development", [
        r"sales", r"vertrieb", r"verkauf", r"account (?:manager|executive)",
        r"business development", r"\bbdr\b", r"\bsdr\b", r"key account",
        r"commercial", r"\bgtm\b", r"go to market", r"revenue", r"vente",
        r"alliances", r"partnerships?", r"außendienst", r"innendienst",
    ]),
    ("Marketing & Communication", [
        r"marketing", r"social media", r"\bseo\b", r"\bsea\b", r"content",
        r"brand", r"communication", r"kommunikation", r"public relations",
        r"\bpr\b", r"growth", r"\bcrm\b", r"media", r"redakt", r"copywrit",
        r"market research",
    ]),
    ("Finance & Accounting", [
        r"financ", r"accounting", r"accountant", r"controll", r"buchhalt",
        r"bilanz", r"steuer", r"\btax\b", r"audit", r"treasury", r"banking",
        r"fund", r"invest", r"accounts (?:payable|receivable)", r"m&a",
        r"mergers", r"credit", r"risk", r"actuar", r"finanz",
    ]),
    ("Customer Service & Support", [
        r"customer (?:service|success|support|experience|care)", r"helpdesk",
        r"help desk", r"kundenservice", r"kundenbetreuung",
        r"call ?center", r"client services?", r"customer care",
    ]),
    DATA_AI_RULE,
    ("Product & Project Management", [
        r"product (?:manager|owner|management|lead|director)",
        r"project (?:manager|management|lead|controls)", r"projekt", r"scrum",
        r"program(?:me)? manager", r"agile coach", r"pmo",
    ]),
    ("Software & IT", [
        r"software", r"developer", r"entwickler", r"programm", r"backend",
        r"back-end", r"frontend", r"front-end", r"full[- ]?stack", r"devops",
        r"\bsre\b", r"site reliability", r"cloud", r"\bit\b", r"system(?:s)? admin",
        r"network", r"netzwerk", r"security", r"cyber", r"sap", r"\berp\b",
        r"informatik", r"\bweb\b", r"mobile", r"\bios\b", r"android",
        r"firmware", r"embedded", r"infrastructure", r"platform", r"\bqa\b",
        r"quality assurance", r"test(?:er|ing)? engineer", r"database",
        r"it[- ]support", r"technical support", r"\bsupport engineer",
        r"tech lead", r"architect", r"\btech\b", r"technology", r"development",
    ]),
    ("Engineering & Manufacturing", [
        r"engineer", r"ingenieur", r"engineering", r"mechanic", r"mechani",
        r"electric", r"elektro", r"electronic", r"automation", r"automatisierung",
        r"manufactur", r"produktion", r"production", r"r&d", r"hardware",
        r"maintenance", r"instandhaltung", r"techniker", r"technician",
        r"construction", r"bau", r"building", r"civil", r"process", r"quality",
        r"qualität", r"inspection", r"field service", r"servicetechniker",
        r"montage", r"schlosser", r"mechatron", r"power", r"energy", r"energie",
    ]),
    ("Operations & Logistics", [
        r"operations", r"logistic", r"logistik", r"supply", r"procurement",
        r"einkauf", r"purchas", r"lager", r"warehouse", r"fleet", r"transport",
        r"delivery", r"fahrer", r"driver", r"dispon", r"shipping", r"versand",
        r"buyer", r"inkoop", r"achat", r"category manag",
    ]),
    ("Consulting & Strategy", [
        r"consult", r"berater", r"beratung", r"strategy", r"strateg",
        r"business analyst", r"advisor", r"advisory",
    ]),
    ("Design & Creative", [
        r"design", r"\bux\b", r"\bui\b", r"graphic", r"grafik", r"creative",
        r"art director", r"video", r"photograph", r"illustrat", r"motion",
    ]),
    ("Healthcare & Science", [
        r"health", r"medical", r"medizin", r"clinical", r"klinik", r"nurse",
        r"pflege", r"arzt", r"doctor", r"pharma", r"therap", r"biolog",
        r"chemi", r"laborat", r"labor\b", r"scientist", r"research", r"vaccin",
    ]),
    ("Legal & Administration", [
        r"legal", r"lawyer", r"jurist", r"recht", r"compliance", r"counsel",
        r"paralegal", r"office", r"büro", r"assistant", r"assistenz",
        r"administration", r"verwaltung", r"secretary", r"sekretär",
        r"reception", r"empfang", r"sachbearbeiter",
    ]),
    ("Management & Leadership", [
        r"\bceo\b", r"\bcoo\b", r"\bcfo\b", r"\bcto\b", r"chief", r"director",
        r"executive", r"geschäftsführ", r"managing", r"head of", r"management",
        r"team leader", r"teamleit", r"teamleider", r"general manager",
        r"chef d'équipe", r"\bpartner\b",
    ]),
]
CATEGORY_RES = [(cat, re.compile("|".join(pats), re.IGNORECASE))
                for cat, pats in CATEGORY_RULES]

# Tags that say nothing about the job itself.
IGNORE_TAGS = {
    "remote", "all departments", "high school or equivalent", "vocational",
    "stage", "stage & afstuderen", "other", "general", "various",
}


def match_category(text: str) -> str | None:
    for cat, rx in CATEGORY_RES:
        if rx.search(text):
            return cat
    return None


def split_tags(tags: str) -> list[str]:
    parts = [t.strip() for t in str(tags).split(";")] if pd.notna(tags) else []
    return [t for t in parts if t and t.lower() not in IGNORE_TAGS]


def assign_category(title: str, tags: list[str]) -> tuple[str, str]:
    """Title first (most specific), then tags; returns (category, source)."""
    cat = match_category(title)
    if cat:
        return cat, "title"
    for tag in tags:
        cat = match_category(tag)
        if cat:
            return cat, "tags"
    return "Other", "none"


# ================================================================ 3. SENIORITY
# Title words are more specific than job_types, so they are checked first.
SENIORITY_TITLE = [
    ("intern/student", r"\bintern(ship)?\b|praktik|werkstudent|working student|"
                       r"student|trainee|azubi|ausbildung|apprentice|stagiaire|thesis|"
                       r"abschlussarbeit|bachelorarbeit|masterarbeit"),
    # "Manager" alone is NOT lead: an Account Manager leads nobody.
    ("lead", r"\bhead\b|\blead\b|leiter|leitung|director|\bvp\b|vice president|"
             r"chief|\bc[etof]o\b|principal|geschäftsführ|team ?lead|teamleider|"
             r"chef d'équipe|managing director|general manager|"
             r"(?:engineering|team|people) manager"),
    ("senior", r"\bsenior\b|\bsr\.?\b|\bstaff\b|\bexpert\b|erfahren"),
    ("entry", r"\bjunior\b|\bjr\.?\b|graduate|entry|einsteiger|berufseinst"),
]
SENIORITY_JOBTYPE = [
    ("intern/student", r"internship|praktikum|student|werkstudent|"
                       r"hilfstätigkeit|no experience required"),
    ("lead", r"teamleitung|geschäftsleitung|manager|executive|director"),
    ("senior", r"mid-senior|senior"),
    ("entry", r"berufseinstieg|\bentry\b|junior|graduate"),
    ("experienced", r"berufserfahren|experienced|\bmid\b|professional|"
                    r"ervaren|expérimenté"),
]
SENIORITY_TITLE_RES = [(lvl, re.compile(p, re.I)) for lvl, p in SENIORITY_TITLE]
SENIORITY_JOBTYPE_RES = [(lvl, re.compile(p, re.I)) for lvl, p in SENIORITY_JOBTYPE]


def assign_seniority(title: str, job_types: str) -> str:
    for lvl, rx in SENIORITY_TITLE_RES:
        if rx.search(title):
            return lvl
    for lvl, rx in SENIORITY_JOBTYPE_RES:
        if rx.search(job_types):
            return lvl
    return "unknown"


# ================================================================ 4. JOB TYPES
EMPLOYMENT_RULES = [   # first match wins
    ("internship", r"internship|praktikum|stage\b|stagiaire"),
    ("working student", r"working student|werkstudent|student|hilfstätigkeit"),
    ("minijob", r"minijob|geringfügig"),
    ("freelance", r"freelance|freiberuf|contractor|\bcontract\b(?! \()|zzp"),
    ("part-time", r"part[- ]?time|teilzeit|deeltijd|temps partiel"),
    ("full-time", r"full[- ]?time|fulltime|vollzeit|voltijd|temps plein|cdi|"
                  r"unbefristet|permanent"),
]
CONTRACT_RULES = [
    ("fixed-term", r"fixed[- ]term|befristeter|\bbefristet|temporary|cdd|"
                   r"bepaalde tijd(?!\))"),
    ("permanent", r"permanent|unbefristet|indefinite|open-ended|\bcdi\b|"
                  r"onbepaalde tijd"),
]
EMPLOYMENT_RES = [(v, re.compile(p, re.I)) for v, p in EMPLOYMENT_RULES]
CONTRACT_RES = [(v, re.compile(p, re.I)) for v, p in CONTRACT_RULES]


def first_match(text: str, rules) -> str:
    for value, rx in rules:
        if rx.search(text):
            return value
    return "unknown"


def assign_contract(job_types: str) -> str:
    # "unbefristet" contains "befristet": check permanent wording first.
    if re.search(r"unbefristet|onbepaalde", job_types, re.I):
        return "permanent"
    return first_match(job_types, CONTRACT_RES)


# ================================================================ 5. LOCATION
REMOTE_WORDS = re.compile(r"^\s*(remote|remote job|homeoffice|home office|"
                          r"fully remote|anywhere|worldwide|poste à distance|"
                          r"télétravail|thuiswerk|remote first|emea|europe)\s*$", re.I)
# Words around a place name that are not part of it: "London Office", "Hybrid Berlin"
NOISE_WORDS = re.compile(r"\b(offices?|hq|headquarters|hybrid|remote|on-?site|"
                         r"campus|area|region|greater|metropolitan)\b|\*", re.I)

COUNTRY_ALIASES = {
    "Germany": ["germany", "deutschland"],
    "United Kingdom": ["united kingdom", "uk", "england", "scotland", "wales",
                       "great britain", "northern ireland"],
    "Netherlands": ["netherlands", "nederland", "the netherlands", "holland"],
    "France": ["france"],
    "Switzerland": ["switzerland", "schweiz", "suisse", "svizzera"],
    "Austria": ["austria", "österreich"],
    "Spain": ["spain", "españa"],
    "Italy": ["italy", "italia"],
    "Belgium": ["belgium", "belgië", "belgique"],
    "Ireland": ["ireland"],
    "Poland": ["poland", "polska"],
    "Portugal": ["portugal"],
    "Denmark": ["denmark", "danmark"],
    "Sweden": ["sweden", "sverige"],
    "Luxembourg": ["luxembourg"],
    "Czech Republic": ["czech republic", "czechia"],
    "United States": ["united states", "usa", "us"],
    "Australia": ["australia"],
    "Canada": ["canada"],
    "India": ["india"],
}
# Country codes and regions that also reveal the country.
REGION_COUNTRY = {
    "de": "Germany", "nl": "Netherlands", "ch": "Switzerland", "fr": "France",
    "at": "Austria", "gb": "United Kingdom",
    "bavaria": "Germany", "bayern": "Germany", "baden-württemberg": "Germany",
    "nrw": "Germany", "nordrhein-westfalen": "Germany",
    "north rhine-westphalia": "Germany", "hessen": "Germany", "hesse": "Germany",
    "niedersachsen": "Germany", "lower saxony": "Germany", "sachsen": "Germany",
    "saxony": "Germany", "rheinland-pfalz": "Germany", "thüringen": "Germany",
    "schleswig-holstein": "Germany", "brandenburg": "Germany",
    "île-de-france": "France", "ile-de-france": "France",
    "auvergne-rhône-alpes": "France", "occitanie": "France",
    "noord-holland": "Netherlands", "zuid-holland": "Netherlands",
    "noord-brabant": "Netherlands", "gelderland": "Netherlands",
    "overijssel": "Netherlands", "limburg": "Netherlands",
    "greater london": "United Kingdom",
}
CITY_COUNTRY = {
    # Germany
    "berlin": "Germany", "munich": "Germany", "münchen": "Germany",
    "hamburg": "Germany", "cologne": "Germany", "köln": "Germany",
    "düsseldorf": "Germany", "frankfurt": "Germany", "frankfurt am main": "Germany",
    "stuttgart": "Germany", "leipzig": "Germany", "karlsruhe": "Germany",
    "hannover": "Germany", "hanover": "Germany", "nuremberg": "Germany",
    "nürnberg": "Germany", "dresden": "Germany", "bremen": "Germany",
    "essen": "Germany", "dortmund": "Germany", "bonn": "Germany",
    "mannheim": "Germany", "heidelberg": "Germany", "augsburg": "Germany",
    "münster": "Germany", "aachen": "Germany", "wiesbaden": "Germany",
    "mainz": "Germany", "freiburg": "Germany", "potsdam": "Germany",
    "regensburg": "Germany", "ulm": "Germany", "kiel": "Germany",
    "bochum": "Germany", "duisburg": "Germany", "darmstadt": "Germany",
    "ingolstadt": "Germany", "wolfsburg": "Germany", "erlangen": "Germany",
    "garching": "Germany", "bielefeld": "Germany", "braunschweig": "Germany",
    "magdeburg": "Germany", "rostock": "Germany", "lübeck": "Germany",
    "kassel": "Germany", "würzburg": "Germany", "jena": "Germany",
    "chemnitz": "Germany", "osnabrück": "Germany", "oldenburg": "Germany",
    "freiburg im breisgau": "Germany", "parsdorf": "Germany", "föhren": "Germany",
    "memmingen": "Germany", "hallstadt": "Germany", "oberkochen": "Germany",
    "korntal-münchingen": "Germany", "gilching": "Germany", "mühldorf": "Germany",
    "ostfildern": "Germany", "paderborn": "Germany", "weßling": "Germany",
    "saarbrücken": "Germany", "oberhaching": "Germany", "unterföhring": "Germany",
    "walldorf": "Germany", "eschborn": "Germany", "ludwigsburg": "Germany",
    "sindelfingen": "Germany", "böblingen": "Germany", "heilbronn": "Germany",
    "göttingen": "Germany", "trier": "Germany", "koblenz": "Germany",
    "offenbach": "Germany", "neuss": "Germany", "krefeld": "Germany",
    # United Kingdom
    "london": "United Kingdom", "cambridge": "United Kingdom",
    "manchester": "United Kingdom", "bristol": "United Kingdom",
    "edinburgh": "United Kingdom", "oxford": "United Kingdom",
    "birmingham": "United Kingdom", "leeds": "United Kingdom",
    "glasgow": "United Kingdom", "reading": "United Kingdom",
    "winnersh": "United Kingdom", "moorgate london": "United Kingdom",
    "moorgate": "United Kingdom", "belfast": "United Kingdom",
    # Netherlands
    "amsterdam": "Netherlands", "rotterdam": "Netherlands",
    "utrecht": "Netherlands", "delft": "Netherlands",
    "schiphol-rijk": "Netherlands", "schiphol": "Netherlands",
    "eindhoven": "Netherlands", "den haag": "Netherlands",
    "the hague": "Netherlands", "leiden": "Netherlands",
    "haarlem": "Netherlands", "groningen": "Netherlands",
    "amstelveen": "Netherlands",
    # France
    "paris": "France", "lyon": "France", "marseille": "France",
    "toulouse": "France", "lille": "France", "bordeaux": "France",
    "nantes": "France", "strasbourg": "France", "saint-denis": "France",
    "lannion": "France", "orly": "France", "nice": "France", "rennes": "France",
    "montpellier": "France", "grenoble": "France", "la défense": "France",
    # Switzerland
    "zürich": "Switzerland", "zurich": "Switzerland", "bern": "Switzerland",
    "basel": "Switzerland", "baden": "Switzerland", "geneva": "Switzerland",
    "genève": "Switzerland", "lausanne": "Switzerland", "zug": "Switzerland",
    "luzern": "Switzerland", "lucerne": "Switzerland", "winterthur": "Switzerland",
    "opfikon": "Switzerland", "baar": "Switzerland", "schlieren": "Switzerland",
    "thun": "Switzerland", "fehraltorf": "Switzerland", "st. gallen": "Switzerland",
    "lugano": "Switzerland", "aarau": "Switzerland",
    "sydney": "Australia", "melbourne": "Australia", "toronto": "Canada",
    "new york": "United States", "san francisco": "United States",
    # Others
    "vienna": "Austria", "wien": "Austria", "graz": "Austria", "linz": "Austria",
    "madrid": "Spain", "barcelona": "Spain", "milan": "Italy", "milano": "Italy",
    "rome": "Italy", "brussels": "Belgium", "antwerp": "Belgium",
    "dublin": "Ireland", "warsaw": "Poland", "krakow": "Poland",
    "lisbon": "Portugal", "copenhagen": "Denmark", "stockholm": "Sweden",
    "prague": "Czech Republic",
}
CITY_ALIASES = {"münchen": "Munich", "köln": "Cologne", "zürich": "Zurich",
                "frankfurt am main": "Frankfurt", "nürnberg": "Nuremberg",
                "wien": "Vienna", "genève": "Geneva", "milano": "Milan",
                "hanover": "Hannover"}
ALIAS_TO_COUNTRY = {a: c for c, aliases in COUNTRY_ALIASES.items() for a in aliases}
PLACE_TO_COUNTRY = {**REGION_COUNTRY, **ALIAS_TO_COUNTRY}   # countries win


def parse_location(loc: str, remote: bool) -> tuple[str, str]:
    """Return (city, country).

    Examples
      'London, England, United Kingdom' -> ('London', 'United Kingdom')
      'UK - London' / 'London Office'   -> ('London', 'United Kingdom')
      'United Kingdom - Remote'         -> ('Remote', 'United Kingdom')
      'Remote' / 'Poste à distance'     -> ('Remote', 'Remote')
    """
    if pd.isna(loc) or not str(loc).strip():
        return ("Remote", "Remote") if remote else ("Unknown", "Unknown")
    loc = str(loc).strip()
    if REMOTE_WORDS.match(loc):
        return "Remote", "Remote"
    says_remote = bool(re.search(r"\bremote\b", loc, re.I))

    loc = re.sub(r"\(.*?\)", "", loc)
    raw_parts = re.split(r"[,/|;]| - | – ", loc)
    parts = [NOISE_WORDS.sub("", p).strip(" .-") for p in raw_parts]
    parts = [p for p in parts if p]
    if not parts:
        return "Remote", "Remote"

    country, city = "Unknown", None
    for p in parts:
        key = p.lower()
        if key in PLACE_TO_COUNTRY:
            if country == "Unknown" or key in ALIAS_TO_COUNTRY:
                country = PLACE_TO_COUNTRY[key]
        elif city is None:
            city = p                          # first part that is no country/region
    if city:
        country_from_city = CITY_COUNTRY.get(city.lower())
        if country == "Unknown" and country_from_city:
            country = country_from_city
        city = CITY_ALIASES.get(city.lower(), city.title() if city.islower() else city)
    else:
        city = "Remote" if says_remote else "Unknown"
    return city, country


# ================================================================ 6. LANGUAGE
def detect_language(text: str) -> str:
    try:
        return detect(text[:2000]) if len(text.split()) >= 5 else "unknown"
    except LangDetectException:
        return "unknown"


# ================================================================ main
def main() -> None:
    df = pd.read_csv(IN_FILE)
    n0 = len(df)
    print(f"Loaded {n0:,} postings from {IN_FILE.relative_to(ROOT)}")
    df["job_types"] = df["job_types"].fillna("")
    df["description_clean"] = df["description_clean"].fillna("")

    # 1. titles
    df["title_clean"] = df["title"].apply(clean_title)

    # 2. categories
    tag_lists = df["tags"].apply(split_tags)
    cats = [assign_category(t, tags) for t, tags in zip(df["title_clean"], tag_lists)]
    df["category"] = [c for c, _ in cats]
    df["category_source"] = [s for _, s in cats]

    # 3-4. seniority, employment type, contract
    df["seniority"] = [assign_seniority(t, j)
                       for t, j in zip(df["title_clean"], df["job_types"])]
    df["employment_type"] = df["job_types"].apply(lambda j: first_match(j, EMPLOYMENT_RES))
    df["contract"] = df["job_types"].apply(assign_contract)

    # 5. location
    locs = [parse_location(l, r) for l, r in zip(df["location"], df["remote"])]
    df["city"] = [c for c, _ in locs]
    df["country"] = [c for _, c in locs]

    # 6. language (takes ~1 minute)
    print("Detecting languages ...")
    df["language"] = df["description_clean"].apply(detect_language)

    # 7. dates
    df["posted_date"] = pd.to_datetime(df["created_at"], errors="coerce").dt.date

    # 8. duplicates: same title, company and text = same job posted twice
    #    (same title + company but other city/text is kept as its own job).
    #    The first posting is kept; the copies are removed and listed in
    #    duplicates_removed.csv. All 6,266 originals stay in raw_jobs (jobs.db).
    dup_key = ["title_clean", "company", "description_clean"]
    is_dup = df.duplicated(subset=dup_key, keep="first")
    first_slug = df.groupby(dup_key, sort=False)["slug"].transform("first")
    removed = df.loc[is_dup, ["slug", "title", "company", "location"]].copy()
    removed["duplicate_of"] = first_slug[is_dup]
    removed.to_csv(DUP_FILE, index=False, encoding="utf-8-sig")
    df = df[~is_dup].reset_index(drop=True)
    tag_lists = tag_lists[~is_dup].reset_index(drop=True)

    # ---- tag lookup table for the group to review ---------------------
    tag_counts = tag_lists.explode().dropna().value_counts()
    lookup = pd.DataFrame({"tag": tag_counts.index, "n_postings": tag_counts.values})
    lookup["category"] = lookup["tag"].apply(lambda t: match_category(t) or "Other")
    LOOKUP_DIR.mkdir(parents=True, exist_ok=True)
    # utf-8-sig adds a BOM marker so Excel shows ö, ä, ü, — correctly
    lookup.to_csv(TAG_LOOKUP_FILE, index=False, encoding="utf-8-sig")

    # ---- save ---------------------------------------------------------
    # Only cleaned columns are shared. The raw versions (original title,
    # location, job_types, HTML description, timestamp) stay in raw_jobs
    # inside jobs.db. 'tags' is kept: it is needed for the job_tags table.
    cols = ["slug", "title_clean", "company", "category",
            "category_source", "seniority", "employment_type", "contract",
            "city", "country", "remote", "language", "tags", "posted_date",
            "url", "was_html", "has_requirements", "n_words_clean",
            "description_clean", "requirements"]
    df[cols].to_csv(OUT_FILE, index=False, encoding="utf-8-sig")

    # ---- report (numbers for the slides) ------------------------------
    def show(col, top=20):
        vc = df[col].value_counts().head(top)
        pct = (vc / len(df) * 100).round(1)
        print(f"\n{col}:\n" + pd.DataFrame({"n": vc, "%": pct}).to_string())

    print(f"\nDuplicates removed: {len(removed):,}  (listed in {DUP_FILE.name})")
    print(f"Rows: {n0:,} -> {len(df):,} unique postings")
    print(f"Titles changed by gender-tag removal: "
          f"{(df['title'] != df['title_clean']).sum():,}")
    for col in ["category", "category_source", "seniority", "employment_type",
                "contract", "country", "language"]:
        show(col)
    print(f"\nSaved -> {OUT_FILE.relative_to(ROOT)}")
    print(f"Saved -> {TAG_LOOKUP_FILE.relative_to(ROOT)}")
    print(f"Saved -> {DUP_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
