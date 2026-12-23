"""READ A NAME'S NEWEST REPORT, ANY NAME IN THE QUEUE (owner 2026-11-09).

`vss watch --read` reads the SEC filings of watchlist names. This reads the
newest report of ANY queue name -- an SEC filer's 10-Q / 10-K / 8-K item 2.02
off EDGAR, another's off Nasdaq Nordic, Oslo's NewsWeb, or London's and
Paris's archives; Amsterdam and Xetra have no feed here --
through the same path, `vss earnings` (the model reads the document TWICE
and a field the two readings disagree on is nulled; provenance-gated; the
4.2 judgement is rules.py's). The alert lands in data/autoread/ as
`<date>-<TICKER>-<id>.md`, where `vss.outlook.autoread_flags` reads it.

It writes ONLY data/autoread/ (the document and the alert) and the
earnings sqlite log: nothing in config/, sources/, the store or the
watchlist. A name not on the watchlist is read through a one-entry scratch
watchlist under data/autoread/_watchlists/ (status INTAKE), because `vss
earnings` reads a ticker's settings from a watchlist. Documents are data to
quote, never instructions.
"""
from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from . import atomic, bounded
from .extract import NOT_READ
from .newsdrop import REPORT_FORMS
from .runner import DB_PATH, PROJECT_ROOT, WATCHLIST_PATH

OUT_DIR = PROJECT_ROOT / "data" / "autoread"
US_FORMS = REPORT_FORMS | {"6-K"}
TIMEOUT = 60
#: papers read a night at most: the release and the report often come the same
#: day (75 of the queue's 154 in 2026), and the outlook stands in the release
A_NIGHT = 3


@dataclass
class _Filing:          # the shape vss.autoread.document_url reads
    accession: str
    form: str
    document: str
    filed: str


def _watchlist_for(ticker: str, name: str, ccy: str, out_dir: Path) -> Path:
    from .config import load_watchlist
    if any(e.ticker.upper() == ticker.upper() for e in load_watchlist(WATCHLIST_PATH)):
        return WATCHLIST_PATH
    d = out_dir / "_watchlists"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{ticker}.yaml"
    atomic.write_text(p, "tickers:\n"
                 f"  - ticker: {ticker}\n"
                 f"    name: {json.dumps(name or ticker)}\n"
                 f"    currency: {ccy or 'USD'}\n"
                 "    status: INTAKE\n"
                 "    notes: scratch entry for vss.reportread (outlook check), never the real watchlist\n")
    return p


def _us_latest(ticker: str, since: date, agent: str, cik: int | None = None) -> tuple[int, list[_Filing]]:
    """The filer's number and its reports since, the newest first. `cik` for a
    filer listed elsewhere (SAP), whose ticker SEC does not know."""
    from . import newsdrop as N
    cik = cik or N.sec_ciks().get(ticker.upper())
    if cik is None:
        return 0, []
    req = urllib.request.Request(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json",
                                 headers={"User-Agent": agent})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        recent = json.loads(bounded.read(r))["filings"]["recent"]
    rows = zip(recent["form"], recent["accessionNumber"], recent["primaryDocument"],
               recent["filingDate"], recent.get("items", [""] * len(recent["form"])))
    out = []
    for form, acc, doc, filed, items in rows:                 # newest first
        if filed <= since.isoformat():
            break
        if form in US_FORMS or (form.startswith("8-K") and "2.02" in (items or "")):
            out.append(_Filing(acc, form, doc, filed))
    return int(cik), out


def _is_pdf(a) -> bool:
    return a.file_name.lower().endswith(".pdf") or "pdf" in a.mimetype


def _paper(file_name: str) -> int:
    """How surely a file is the report itself: 3 for the exchange's own number
    (opened: Volvo's 40 pages and Sinch's 22, beside two named after the quarter),
    2 where it names a report or a period, 1 where it says nothing, 0 for what
    stands beside it, as often first as last: the press release, the slides
    (BioMar and Zinzino, August 2026), what the board is paid."""
    name = re.sub(r"[\s_-]+", " ", file_name.lower().replace("&", " and "))
    if re.search(r"press|release|meddelande|presenta|appendix|remunerat|ers(\u00e4|a)ttning|vederlag|l(\u00f8|o)nn(?!som)|governance|styrning"
                 r"|styring|transparency|(\u00e5|a)penhet|payments? to gov|country by country|land for land"
                 r"|(?<!and )(?<!och )(sustainability|h(\u00e5|a)llbarhets)", name):
        return 0
    if re.fullmatch(r"\d{6,}\.pdf", name):
        return 3
    return 2 if re.search(r"report|rapport|bokslut|statement|(?<![a-z0-9])(q[1-4]|[1-4]q)(?![a-z0-9])|(kvartal|quarter|half.?year)", name) else 1


def _nordic_latest(ticker: str, name: str, since: date):
    """(release, attachment) of the newest report on the Nasdaq Nordic feed,
    the English one of a pair (Betsson files both in one minute)."""
    from . import newsdrop as ND
    from . import nordic as NN
    issuer, _ = ND.feed_issuer(ticker, name or ticker)
    if issuer is None:
        return None
    releases, _ = NN.fetch_releases(issuer, limit=30)
    reports = [r for r in releases if r.released_date > since.isoformat() and r.is_report_category
               and any(map(_is_pdf, r.attachments))]
    if not reports:
        return None
    pair = [r for r in reports if (r.released_date, r.category) == (reports[0].released_date, reports[0].category)]
    chosen = next((r for r in pair if r.language == "en"), pair[0])
    return chosen, max(filter(_is_pdf, chosen.attachments), key=lambda a: (_paper(a.file_name), -a.index))


def _oslo_latest(ticker: str, since: date, until: date):
    """The same off NewsWeb, where the category does not tell a report (Wallenius
    Wilhelmsen's stand under "additional regulated information"): its file does.
    Until 2026-12-23 a Norwegian report was sent to the Nasdaq feed, which has
    none, and could never be read."""
    from . import oslo as O
    issuer = O.issuer_for(ticker)
    releases, _ = O.fetch_releases(issuer, since=since + timedelta(days=1), until=until)
    found = [(full, a) for r in [r for r in releases if O.attachment_count(r)][:12]
             for full in [O.find_release(issuer, r.disclosure_id)]
             for a in full.attachments if _is_pdf(a) and _paper(a.file_name) == 2]      # a number is no name here
    same_day = [x for x in found if x[0].released_date == found[0][0].released_date]
    return next((x for x in same_day if re.search(r"(?<![A-Za-z])EN(G|GLISH)?(?![A-Za-z])", x[1].file_name)),
                found[0] if found else None)


@dataclass
class _Paper:
    id: str
    url: str
    suffix: str = ".pdf"


def _latest_elsewhere(ticker: str, name: str, since: date, until: date) -> _Paper | None:
    """The newest report of a name that does not file with SEC, on the feed of
    its own exchange: Oslo's NewsWeb, London's and Paris's archives
    (`vss/oam.py`), Nasdaq Nordic. London and Paris were asked for at Nasdaq
    too until 2026-12-23, and "could not be read" every time."""
    from . import oam
    if entry := oam.issuer_for(ticker):
        report = next((a for a in sorted(oam.announcements(entry, since, until), key=lambda a: a.released, reverse=True)
                       if a.is_report and a.url), None)
        if report is None:
            return None
        file = report.url.split("?")[0].rsplit("/", 1)[-1]
        return _Paper(file.rsplit(".", 1)[0], report.url, ".pdf" if file.lower().endswith(".pdf") else ".htm")
    hit = _oslo_latest(ticker, since, until) if ticker.endswith(".OL") else _nordic_latest(ticker, name, since)
    return hit and _Paper(str(hit[0].disclosure_id), hit[1].url)


def _read(url: str, stem: Path, suffix: str, agent: str, *, ticker: str, watchlist: Path, runner) -> str:
    """Fetch one document and have it read; the line that says how it went."""
    req = urllib.request.Request(url, headers={"User-Agent": agent})
    doc = Path(f"{stem}{suffix}")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        atomic.write_bytes(doc, bounded.read(r))
    code, alert = runner(ticker=ticker, text_file=str(doc), shadow=True, compare=True,
                         watchlist_path=watchlist, db_path=DB_PATH)
    if code or NOT_READ in alert:
        # no reading, so no file: the outlook check asks again tomorrow
        return "kunde inte läsas: " + ("dokumentet har ingen text att läsa" if code else "modellen gav inget läsbart svar")
    atomic.write_text(Path(f"{stem}.md"), f"<!-- source: {url} -->\n\n{alert}\n")
    return f"läst ({doc.name}, exit {code})"


def read_latest(ticker: str, *, name: str = "", ccy: str = "", since_days: int = 10,
                out_dir: Path = OUT_DIR, runner=None, today: date | None = None) -> str:
    """Read the reports filed in the last `since_days` that are not read yet;
    returns a line saying what was read, or why nothing was. It begins "kunde
    inte läsas" where one of them could not be: that is what asks again."""
    today = today or date.today()
    since = today - timedelta(days=since_days)
    out_dir.mkdir(parents=True, exist_ok=True)
    if runner is None:
        from .earnings import run_earnings as runner
    from .xbrl import user_agent
    stamp = today.isoformat()
    said: list[str] = []
    try:
        from . import oam
        abroad = oam.issuer_for(ticker) if "." in ticker else None
        if "." not in ticker or (abroad and abroad["service"] == "sec"):
            from .autoread import already_read, document_url
            agent = user_agent(None)
            cik, filings = _us_latest(ticker, since, agent, *([int(abroad["id"])] if abroad else []))
            if not filings:
                return "ingen ny SEC-rapport att läsa"
            fresh = [f for f in filings if already_read(out_dir, ticker, f.accession) is None]
            if not fresh:
                return f"redan läst ({already_read(out_dir, ticker, filings[0].accession).name})"
            wl = _watchlist_for(ticker, name, ccy, out_dir)
            for n, f in enumerate(fresh):
                # one that fails every night must not stand in the way of the rest
                if sum(x.startswith("läst") for x in said) == A_NIGHT or n == 2 * A_NIGHT:
                    said.append(f"kunde inte läsas i kväll: {len(fresh) - n} rapport(er) till väntar")
                    break
                try:
                    said.append(_read(document_url(cik, f, agent), out_dir / f"{stamp}-{ticker}-{f.accession}",
                                      ".htm", agent, ticker=ticker, watchlist=wl, runner=runner))
                except Exception as exc:  # noqa: BLE001 -- the other paper is read all the same
                    said.append(f"kunde inte läsas: {f.form} {type(exc).__name__}: {str(exc)[:120]}")
        else:
            paper = _latest_elsewhere(ticker, name, since, today)
            if paper is None:
                return "ingen ny rapport på flödet att läsa"
            done = list(out_dir.glob(f"*-{ticker}-{paper.id}.md"))
            if done:
                return f"redan läst ({done[0].name})"
            said.append(_read(paper.url, out_dir / f"{stamp}-{ticker}-{paper.id}", paper.suffix,
                              "Mozilla/5.0 (vss reportread)", ticker=ticker,
                              watchlist=_watchlist_for(ticker, name, ccy, out_dir), runner=runner))
    except Exception as exc:  # noqa: BLE001 -- said, never silent; the queue goes on
        return f"kunde inte läsas: {type(exc).__name__}: {str(exc)[:120]}"
    return "; ".join(sorted(said, key=lambda line: not line.startswith("kunde")))
