"""The regulators' own archives for London and Paris, as a feed.

`vss/nordic.py` reaches Nasdaq's Nordic markets and `vss/oslo.py` NewsWeb.
A listing in London, Paris or Frankfurt had NO feed: the queue relied on the
vendor's earnings date, which is a forecast that moves on once the day has
passed. Autotrader's half year of 2026-11-05 lay unread for six weeks and
Rightmove's trading statement of 2026-11-06 was never mentioned (found
2026-12-21).

Two Officially Appointed Mechanisms are open to read, without a key:

* **fca-nsm** -- the FCA's National Storage Mechanism (UK). `POST
  api.data.fca.org.uk/search?index=nsm-search`, keyed on the issuer's LEI.
  `type` is the RNS category. Every announcement, buybacks included.
* **amf** -- info-financiere.gouv.fr (France), an Opendatasoft catalogue
  keyed on the ISIN. Every release is filed in French and mostly in English
  too; the French copy is dropped where the English one stands beside it.

`sec` in `config/oam_issuers.yaml` names a European issuer that files on
EDGAR (SAP): the queue then reads it as any other foreign private issuer.

Read-only, and it reads nothing out of a document: date, category, headline
and link. A row of another issuer than the one asked for is REFUSED, not
filtered -- a service that ignores its key looks like data.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import yaml

from . import bounded
from .source import USER_AGENT

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ISSUERS_PATH = PROJECT_ROOT / "config" / "oam_issuers.yaml"

NSM_SEARCH = "https://api.data.fca.org.uk/search?index=nsm-search"
NSM_DOCUMENT = "https://data.fca.org.uk/artefacts/"
AMF_SEARCH = ("https://www.info-financiere.gouv.fr/api/explore/v2.1/catalog/"
              "datasets/flux-amf-new-prod/records")
SERVICES = ("fca-nsm", "amf", "sec")
TIMEOUT_SECONDS = 30
#: rows one question returns. A window longer than this many announcements is
#: said to be cut, never passed off as complete.
PAGE = 200
AMF_PAGE = 100

#: a periodic report, or a statement of how trading went
REPORT_CATEGORIES = frozenset({
    "half-year financial report", "half year results", "interim results",
    "final results", "preliminary results", "annual financial report",
    "trading statement", "trading update", "quarterly results",
    "1st quarter results", "3rd quarter results", "interim management statement",
    # the AMF's words
    "annual financial report and audit reports", "half yearly financial report",
    "half yearly financial reports and audit reports/limited reviews",      # as sent, 2026-07-27
    "quarterly financial information", "quarterly financial report"})
#: says nothing about the business on its own; listed in the report, never sent
ROUTINE_CATEGORIES = frozenset({
    "transaction in own shares", "holding(s) in company", "total voting rights",
    "director/pdmr shareholding", "director declaration", "block listing",
    "block listing interim review", "blocklisting interim review",
    "notice of agm", "result of agm", "notice of gm", "result of meeting",
    "notice of results", "proxy form", "final terms", "publication of a prospectus",
    "publication of a supplementary prospectus", "admission to trading",
    "dividend declaration", "change of name", "non regulatory announcement",
    "additional listing", "miscellaneous", "doc re.", "compliance with model code",
    "form 8 (opening position disclosure)", "form 8.3", "form 8.5 (epp/ri)",
    # the AMF's words
    "acquisition or disposal of the issuer's own shares",
    "total number of voting rights and capital", "null", ""})


class OamError(RuntimeError):
    """The archive did not answer, or answered for somebody else."""


@dataclass(frozen=True)
class Announcement:
    released: str                 # YYYY-MM-DD
    category: str
    headline: str
    url: str = ""

    @property
    def is_report(self) -> bool:
        head = self.headline.lower()
        return (self.category.strip().lower() in REPORT_CATEGORIES
                # Rightmove files its trading update as "Statement re"; the
                # AMF files a quarter's sales as inside information
                or ("trading update" in head and "notice of" not in head)
                or (self.category.strip().lower() == "inside information"
                    and any(w in head for w in ("quarter", "half", "full year",
                                                "annual results"))))

    @property
    def is_routine(self) -> bool:
        head = self.headline.lower()
        return (self.category.strip().lower() in ROUTINE_CATEGORIES
                # "Statement re" is a catch-all: a buyback's next tranche and
                # the notice of a coming update are filed under it too
                or "buyback programme" in head or "notice of trading" in head)


def load_issuers(path: Path = ISSUERS_PATH) -> dict[str, dict]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    out = {}
    for ticker, entry in (raw.get("issuers") or {}).items():
        if entry.get("service") not in SERVICES or not entry.get("id"):
            raise OamError(f"{path}: {ticker} needs `service` (one of "
                           f"{', '.join(SERVICES)}) and `id`")
        out[ticker] = {**entry, "id": str(entry["id"])}
    return out


def issuer_for(ticker: str, path: Path = ISSUERS_PATH) -> dict | None:
    return load_issuers(path).get(ticker.upper())


def _open(req) -> dict:
    with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
        return json.loads(bounded.read(resp))


def _nsm(lei: str, since: date, until: date, opener) -> list[Announcement]:
    body = {"from": 0, "size": PAGE, "sort": "publication_date", "sortorder": "desc",
            "criteriaObj": {"criteria": [
                {"name": "company_lei", "value": ["", lei, "disclose_org", ""]},
                {"name": "latest_flag", "value": "Y"}], "dateCriteria": None}}
    raw = opener(urllib.request.Request(
        NSM_SEARCH, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT}))
    rows = [h["_source"] for h in raw["hits"]["hits"]]
    if not rows:
        raise OamError(f"the NSM holds nothing for LEI {lei}")
    strangers = {str(r.get("lei")) for r in rows} - {lei}
    if strangers:
        raise OamError(f"asked the NSM for {lei} and got {sorted(strangers)[:3]}")
    if len(rows) == PAGE and rows[-1]["publication_date"][:10] > since.isoformat():
        raise OamError(f"more than {PAGE} announcements since {since}: the window is cut")
    return [Announcement(r["publication_date"][:10], str(r.get("type") or ""),
                         " ".join(str(r.get("headline") or "").split()),
                         NSM_DOCUMENT + str(r.get("download_link") or ""))
            for r in rows]


def _amf(isin: str, since: date, until: date, opener) -> list[Announcement]:
    where = (f'identificationsociete_iso_cd_isi="{isin}" and '
             f'informationdeposee_inf_dat_emt>="{(since + timedelta(days=1)).isoformat()}"')
    query = urllib.parse.urlencode({"limit": AMF_PAGE, "where": where,
                                    "order_by": "informationdeposee_inf_dat_emt desc"})
    raw = opener(urllib.request.Request(f"{AMF_SEARCH}?{query}",
                                        headers={"User-Agent": USER_AGENT}))
    rows = raw["results"]
    if raw.get("total_count", len(rows)) > len(rows):
        raise OamError(f"more than {AMF_PAGE} announcements since {since}: the window is cut")
    if any(r.get("identificationsociete_iso_cd_isi") != isin for r in rows):
        raise OamError(f"asked the AMF for {isin} and got another issuer's rows")
    english = {(r["informationdeposee_inf_dat_emt"][:10], r.get("subtype_of_information"))
               for r in rows if r.get("informationdeposee_inf_lng_inf") == "Anglais"}
    return [Announcement(r["informationdeposee_inf_dat_emt"][:10],
                         str(r.get("subtype_of_information") or ""),
                         " ".join(str(r.get("informationdeposee_inf_tit_inf") or "").split()),
                         str(r.get("url_de_recuperation") or ""))
            for r in rows
            if r.get("informationdeposee_inf_lng_inf") == "Anglais"
            or (r["informationdeposee_inf_dat_emt"][:10],
                r.get("subtype_of_information")) not in english]


def announcements(entry: dict, since: date, until: date, *, opener=None) -> list[Announcement]:
    """Everything the issuer filed in (since, until], newest first."""
    opener = opener or _open
    reader = {"fca-nsm": _nsm, "amf": _amf}.get(entry["service"])
    if reader is None:
        raise OamError(f"service {entry['service']} is not read here")
    seen, out = set(), []
    for a in reader(entry["id"], since, until, opener):
        key = (a.released, a.category, a.headline)
        if since.isoformat() < a.released <= until.isoformat() and key not in seen:
            seen.add(key)
            out.append(a)
    return out
