"""The headline search the queue and the news track share: one reader, and one
answer to whether a line is about the company at all.

Until 2026-12-23 each had its own. Of 536 searches the news track had stored,
59 had failed on a passing "too many requests", and the failure stood as the
reason for the fall on the phone; of the rest, one in seven opened with a line
about another company. The same day the search was found to ask for the name as
registered: "Telefonaktiebolaget LM Ericsson", "coca cola company the".
"""

from __future__ import annotations

import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from functools import lru_cache

from . import bounded

#: seconds before the second and the third attempt, on a refusal that passes
PAUSES = (4, 12)
PASSING = frozenset({429, 500, 502, 503, 504})

#: words of a registered name that stand before the one the press uses:
#: Telefonaktiebolaget LM Ericsson, Fastighets AB Balder, The Cigna Group
_BEFORE = {"the", "ab", "lm", "fastighets", "fastighetsbolaget"}
_LEGAL = {"inc", "incorporated", "corp", "corporation", "company", "companies", "co", "ab", "asa", "oyj", "plc", "group", "holding",
          "holdings", "publ", "nv", "sa", "se", "ag", "ltd", "limited", "aktiebolag", "aktiebolaget"}
#: plain first words: the word after must stand there too (United Rentals, not
#: United Natural). A name the press uses alone is not here though two companies
#: share it (Huntington, Siemens, Charter): a missed line costs more than a stray one
_SHARED = {"advanced", "air", "american", "applied", "associated", "automatic", "banca", "banco", "bank", "best",
           "better", "boston", "british", "capital", "central", "church", "comfort", "cooper", "crown", "danske", "deutsche", "digital",
           "dollar", "dow", "expand", "extra", "fair", "fastighets", "fifth", "first", "flat", "general", "genuine", "global", "grand",
           "home", "host", "interactive", "international", "investment", "iron", "jd", "koninklijke", "live", "nasdaq", "modern", "murphy",
           "national", "news", "nordic", "norsk", "northern", "norwegian", "packaging", "public", "realty",
           "republic", "royal", "sleep", "solar", "solid", "southern", "sparebanken", "standard", "stockholm", "stora", "surgical",
           "svenska", "swedish", "swiss", "texas", "union", "united", "universal", "viking", "waste", "west", "western"}
#: read off what each search brings, never off how much: "Dell" brought 93 lines
#: against 56, the first four about Tank Dell, a wide receiver (2026-12-23);
#: 178 names searched for three days, ten had obituaries and school sports on top.
#: First words that are a word, a surname or a place, or that two companies here
#: share: enough to know the company in a headline found under its whole name,
#: never asked for alone (Booking, Edwards, Dover)
_NOT_ALONE = set("""
abbott alexandria alfa align analog apollo arch archer ares arthur atlas atmos atrium avery baker baxter becton beijer bergman bloom
booking bristol brown cadence camden cardinal carrier casey charles charter cincinnati citizens clas coca coffee colgate constellation cooper
dell delta devon diamondback dominion dover duke eaton edison edwards emerson erie essex estee everest federal fenix ferguson
fidelity ford franklin freeport globe grand hansa henry hewlett hilton hoist humble huntington illinois intercontinental
intuitive invitation jack jacobs john johnson kimberly kinder kjell kraft lennox lime lowe lundin marathon marsh martin mccormick mcdonald
meta mettler moody motorola micro microchip momentum monolithic monster morgan morrow navigo norfolk novo occidental palo paradox parker philip
phillips pinnacle principal prisma prudential quest ralph raymond regency regions rocket rockwell roper ross salix
scandi scandinavian simon snap southwest sprouts stanley state steel stora take tractor tyler tyson universal vertex volvo vulcan
wells williams willis zebra zimmer""".split())
#: what the press calls a company that its registered name does not say, by the
#: root of the ticker. Read by hand off the 829 names of the news track and the
#: queue's, 2026-12-23, twice: the first reading passed over GM, Exxon and onsemi
_ALSO = {"AOS": ("A. O. Smith",), "AUTO": ("Auto Trader Group",), "AXP": ("Amex",), "COO": ("CooperCompanies",), "DIS": ("Disney",),
         "ED": ("Con Edison", "ConEd"), "GOTL": ("Gotlandsbolaget",), "HM": ("H&M",), "IBM": ("IBM",),
         "JNJ": ("J&J",), "LUND": ("Lundbergs", "Lundbergföretagen"), "MTG": ("MTG",), "NTECH": ("Nordtech",),
         "ON": ("onsemi",), "PEG": ("PSEG",), "PG": ("P&G",), "PUBLI": ("Public Property Invest",),
         "SBB": ("SBB",), "SCA": ("SCA",), "SCHW": ("Schwab",), "SEB": ("SEB-aktien",), "SFAB": ("Solid Försäkring",),
         "SHB": ("Handelsbanken",), "SJM": ("Smucker",), "SKYD": ("Paramount",), "SLB": ("SLB",), "SOBI": ("Sobi",),
         "VOLCAR": ("Volvo Cars",), "XOM": ("Exxon",)}
#: taken for the company in a headline, never asked for: the answers would be
#: the bank's advice on other shares, the search engine's own news, the index,
#: a football club's general manager
_TAKEN_FOR = {"BAC": ("BofA",), "BDX": ("BD",), "C": ("Citi",), "COP": ("Conoco",),
              "DOW": ("Dow shares", "Dow stock", "Dow Chemical", "Dow Inc"), "GOOG": ("Google",),
              "GM": ("GM",), "GOOGL": ("Google",), "PEP": ("Pepsi",), "KDP": ("Dr Pepper",), "KEY": ("KeyBank",), "LYB": ("Lyondell",), "META": ("Facebook",),
              "MTB": ("M&T",), "NHY": ("Hydro",), "ON": ("ON Semiconductor",), "RTX": ("Raytheon",),
              "TIETOS": ("Tietoevry",), "TXN": ("TI",), "WM": ("WM",), "WST": ("West Pharma",), "YUM": ("Yum",)}

#: a press name that is an ordinary word in small letters
_WORDS = {"Paramount", "Disney", "Yum", "Hydro", "Google"}
#: who else bears the name, by the root of the ticker: these words are taken out
#: before the company is looked for (Motorola's telephones are Lenovo's)
_ANOTHER = {"ATO": r"Dolby Atmos", "TPR": r"Bayeux Tapestry", "MMS": r"(Circus|Normand) Maximus", "EVO": r"Mega Evolution",
            "HPQ": r"[\d,.]+[ -]?HP|HP (government|govt|police|high court|board|cabinet|assembly|CM|minister|congress|BJP)", "LUV": r"Southwest Gas",
            "MSI": r"Motorola( Edge \d+|\W+(?!Solutions)(\w+\W+){0,3}(razr|moto|phones?|foldables?|smartphones?|smartwatch(es)?))",
            "NHY": r"Hydro[ -](One|Qu[eé]bec|Ottawa|Tasmania)",
            # the paper's own name, last in every line of Google's
            "SPGI": r"- S&P Global.*$", "NDAQ": r"- Nasdaq$", "MORN": r"- Morningstar.*$", "FOXA": r"- Fox\b.*$", "FOX": r"- Fox\b.*$",
            "NYT": r"- The New York Times$", "CSGP": r"- CoStar.*$|(?-i:[Cc]o-?stars?)", "HOOD": r"- Robinhood$", "AKAM": r"Akamai Daily News|SantaCast",
            "DOW": r"Dow stock (futures|market|index)s?|- (S&P Global|24/7 Wall St|Wall Street Journal|Nasdaq).*$"}
#: where the name alone is also somebody else's: what must stand around it.
#: Dow and Nasdaq are the company unless the line is about an index. Listing what
#: only the company does let 9 of 10 lines slip ("Dow posts Q4 loss, will cut
#: 4,500 jobs", 2026-12-23): the index does fewer things.
_INDEX = (r"DJIA?|S&P( 500)?|Russell|Wall Street|futures|points?\b|pts\b|(stock|global|asian|european|equity|broader) markets?|market today|stocks"
          r"|equities|blue.chips?|fed\b|(?<!dividend )yields?|bulls|bears|\d\d,\d{3}(?! \()|record,|record (highs?|close|run|rally)|(new|fresh|another|latest) (record|high)"
          r"|(weekly|losing|winning) (gain|loss|jump|drop|week|streak)|trading day"
          r"|NAME('s)?,? (just |has |is |now )?(ris|rose|fall|fell|gain|jump|add(s|ed)? \d|(sheds?|los(es?|t)) ([\d.]+ ?(%|percent)|steam|ground)|slip|slid|sink|sank|tumbl|surg|soar"
          r"|climb|advanc|ends?\b|opens?\b|hits?\b|snap|edg|tick|drop|dip|plung|plummet|rall|rebound|outperform|underperform|leads|trad|swing|turn|eras|pare|trim|recover|bounc|notch"
          r"|extend|sprint|flat|higher|lower|mixed|steady|up\b|down\b|peak|makes history|heads? (for|to)|posts? (its )?(biggest|best|worst)|cuts? (its |some |early )*loss"
          r"|(to |set to )?(clos|finish)\w* (\w+ly )?(at|up|down|higher|lower|above|below|flat|near|mixed|out|week|\d))")


def _but_the_index(name: str, others: str) -> str:
    return rf"^(?!.*(?<!\w)(?i:{others}|{_INDEX.replace('NAME', name)})).*(?<!\w){name}"


_ONLY_ITS = {"DOW": _but_the_index("Dow", r"Dow Jones|Nasdaq|the Dow(?! (plant|chemical|site|facility|company|inc))"),
             "NDAQ": _but_the_index("Nasdaq", r"Dow\b|(the|on|from|via|over) Nasdaq(?!['\\u2019])|Nasdaq[ -](100|composite|listed|stocks|stock (market|exchange|index|futures))|[(]Nasdaq|Nasdaq ?:"),
             "ON": r"(^|[:;|] |\b(?i:why|shares of|stock of|is) )On Semi(conductor)?|On Semi(conductor)?(['\u2019]s| (?i:stock|shares|corp|inc|earnings|q\d|beats|reports)(?!\w))"}


def _root(ticker: str) -> str:
    return ticker.split(".")[0].split("-")[0].upper()


def _plain(text: str) -> str:
    """Without accents: Estée and Estee, Ørsted and Orsted are one name."""
    text = text.translate(str.maketrans({"ø": "o", "Ø": "O", "æ": "ae", "Æ": "Ae"}))
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _name_words(name: str) -> list[str]:
    words = re.findall(r"[^\W_]+", re.sub(r"\([^)]*\)", " ", name or ""))
    while len(words) > 1 and (words[0].lower() in _BEFORE or words[0].lower().endswith("aktiebolaget")
                              or [w.lower() for w in words[:2]] == ["investment", "ab"]):
        words = words[1:]
    if re.match(r"\w{2,} \w \w(\s|$)", name or ""):
        words = [*words[1:3], words[0], *words[3:]]         # SMITH A O CORP, as SEC writes A. O. Smith
    return words


def press_names(name: str, ticker: str = "") -> list[str]:
    """What to ask for besides the registered name: Ericsson, Handelsbanken,
    Disney; Deckers for Deckers Brands and Proact for Proact IT Group, which no
    paper writes (3 headlines a week against 20). Empty where the name is what
    the press writes, or its first word alone would be anything."""
    if known := _ALSO.get(_root(ticker)):
        return list(known)
    words, whole = _name_words(name), re.findall(r"[^\W_]+", re.sub(r"\([^)]*\)", " ", name or ""))
    if not words:
        return []
    alone = len(words) > 1 and len(words[0]) >= 4 and _plain(words[0]).lower() not in _SHARED | _NOT_ALONE | _LEGAL
    return [words[0]] if alone or len(whole) - len(words) > (whole[0].lower() in ("the", "ab")) else []


def asked(name: str, ticker: str = "") -> str:
    """The search term: the name without its legal form, or any of what the
    press writes: ("Svenska Handelsbanken" OR "Handelsbanken")."""
    bare = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", name)).strip()
    while (cut := re.sub(r"[\s,]+(inc|incorporated|corp|corporation|plc|ab|asa|oyj|n\.v|nv|se|sa|ag|a/s|ltd|limited|"
                         r"company|companies|publ|b|class [ab])\.?$", "", bare, flags=re.I)) != bare:
        if cut.lower() in _SHARED:              # News Corp, Southern Company: the form is what tells it
            break
        bare = cut
    names = list({n.lower(): n for n in (bare, *press_names(name, ticker))}.values())
    return "(" + " OR ".join(f'"{n}"' for n in names) + ")" if len(names) > 1 else f'"{bare}"'


def _second(word: str) -> str:
    """The word after, as it is also shortened: Southern Co, News Corp."""
    return {"company": r"Co(?:mpany)?", "corporation": r"Corp(?:oration)?"}.get(word.lower(), re.escape(word))


@lru_cache(maxsize=4096)
def _forms(name: str, ticker: str) -> tuple[re.Pattern, ...]:
    words = _name_words(_plain(name))
    if not words or all(w.lower() in _LEGAL | _BEFORE for w in words):
        return ()
    first, told = words[0], []

    def add(pattern: str, flags: int = re.I) -> None:
        told.append(re.compile(rf"(?<!\w){pattern}s?(?!\w)", flags))
    initials = next((n for n, w in enumerate(words) if len(w) > 1), len(words))
    joined = r"\W{0,3}"
    if 0 < initials < len(words):                       # J.B. Hunt, S&P Global: the letters are not enough
        add(joined.join(map(re.escape, words[:initials + 1])))
    elif len(words) > 1 and (first.lower() in _SHARED or len(first) <= 3 and not first.isupper()
                             and words[1].lower() not in _LEGAL):
        upto = 3 if words[1].lower() in ("of", "and", "york") else 2
        add(joined.join([re.escape(first), *map(_second, words[1:upto])]))
    elif len(first) <= 3:                               # HP, CVS, ON: the capitals tell it from a word
        add(re.escape(first), 0)
    else:                                               # JP Morgan, Super Micro; Unitedhealthcare
        rest = first[1:]
        rest = ((r"[\s-]?" + r"[\s-]?".join(map(re.escape, rest)) if len(first) >= 8 else re.escape(rest))
                + (r"\w*" if len(first) >= 10 else ""))
        # with a capital, as a name is written: not "of paramount importance", "a monster rally"
        add(re.escape(first[0]) + f"(?i:{rest})", 0) if first[0].isupper() else add(re.escape(first[0]) + rest)
    root = _root(ticker)
    for other in (*press_names(name, ticker), *_TAKEN_FOR.get(root, ())):
        # as it is written where it is also a word: TI and GM, ON Semiconductor, Paramount
        add(re.escape(_plain(other)), 0 if re.match(r"[A-Z&]{2,3}\b", other) or other in _WORDS else re.I)
    if root in _ONLY_ITS:
        add(_ONLY_ITS[root], 0)
    if root:
        told.append(re.compile(rf"[(:]\s?{re.escape(root)}\b" + (rf"|\b{re.escape(root)}\b" if len(root) > 2 else "")))
    return tuple(told)


def names_company(headline: str, name: str, ticker: str = "") -> bool:
    """Whether the headline names the company as the press does: by the first
    identifying word of its name (`Pandorakonkurrent` is not Pandora), with the
    word after where the first is a plain or short one, by a name of `_ALSO`,
    or by its ticker as tickers are written. No name known: nothing is ruled out."""
    forms, text = _forms(name or "", ticker or ""), _plain(headline)
    if other := _ANOTHER.get(_root(ticker or "")):
        text = re.sub(rf"(?<!\w)({other})(?!\w)", " ", text, flags=re.I)
    return not forms or any(f.search(text) for f in forms)


def search(query: str, *, nordic: bool, until: date, timeout: int = 30) -> list[tuple[date, str]]:
    """(day, headline) from Google News up to the day after ``until``, newest
    first. Raises when the search was refused three times: no answer is not
    the answer that nothing was written."""
    lang = "hl=sv&gl=SE&ceid=SE:sv" if nordic else "hl=en-US&gl=US&ceid=US:en"
    req = urllib.request.Request(f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&{lang}",
                                 headers={"User-Agent": "Mozilla/5.0"})
    for pause in (*PAUSES, None):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as answer:
                root = ET.fromstring(bounded.read(answer))
            break
        except (urllib.error.URLError, TimeoutError) as lost:
            if pause is None or getattr(lost, "code", 503) not in PASSING:
                raise
            time.sleep(pause)
    out = []
    for item in root.iter("item"):
        try:
            day = parsedate_to_datetime(item.findtext("pubDate")).date()
        except (TypeError, ValueError):
            continue
        if day <= until + timedelta(days=1):
            out.append((day, (item.findtext("title") or "").strip()))
    return sorted(out, reverse=True)
