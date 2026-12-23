"""The headline reader the queue and the news track share."""

from __future__ import annotations

import io
import urllib.error
from datetime import date

import pytest

from vss import headlines as H
from vss import newsdrop as N


@pytest.mark.parametrize("name,ticker,about,not_about", [
    ("Huntington Bancshares", "HBAN", "Huntington shares fall as bank investigates cyber incident", "Fifth Third falls"),
    ("ON Semiconductor", "ON", "Why ON Semiconductor Stock Fell", "What Is Going on With Marvell Tech Stock on Tuesday?"),
    ("United Rentals", "URI", "United Rentals cuts its outlook", "United Natural Set to Release Q1 Earnings"),
    ("General Mills", "GIS", "General Mills earnings miss", "General Motors recalls trucks"),
    ("HP Inc.", "HPQ", "HP lowers guidance", "This boat has 300 hp and a cabin"),
    ("AT&T", "T", "AT&T to cut jobs", "Stocks fall at the close"),
    ("W. R. Berkley Corporation", "WRB", "W.R. Berkley reports loss", "Kinsale Capital Group stock price"),
    ("Las Vegas Sands", "LVS", "Las Vegas Sands sinks", "Las comidas de Navidad"),
    ("Supermicro", "SMCI", "Super Micro Computer (SMCI) Stock Falls 9%", "symbol__ Stock Quote Price and Forecast - CNN"),
    ("Altria", "MO", "Altria raises dividend (NYSE:MO)", "MOre pain for tobacco"),
    ("Pandora A/S", "PNDORA.CO", "Pandora sänker prognosen", "Pandorakonkurrent sänker prognosen"),
    ("Sinch AB (publ)", "SINCH.ST", "Sinchs vd slutar", "Börsen faller"),
    ("CME Group", "CME", "CME volumes fall", "Gold Fields and Newmont shares skyrocket")])
def test_a_line_is_about_the_company_or_it_is_not(name, ticker, about, not_about):
    assert H.names_company(about, name, ticker) and (H.names_company(about, name) or ticker == "SMCI")
    assert not H.names_company(not_about, name, ticker) and not H.names_company(not_about, name)


@pytest.mark.parametrize("name,ticker,asked,line", [
    ("Telefonaktiebolaget LM Ericsson (publ)", "ERIC-B.ST", '("Telefonaktiebolaget LM Ericsson" OR "Ericsson")', "Ericssons vd: marknaden vänder"),
    ("Svenska Handelsbanken AB (publ)", "SHB-A.ST", '("Svenska Handelsbanken" OR "Handelsbanken")', "Handelsbanken faller på rapport"),
    ("Skandinaviska Enskilda Banken AB (publ)", "SEB-A.ST", '("Skandinaviska Enskilda Banken" OR "SEB-aktien")', "SEB-aktien rasade på börsen"),
    ("Fastighets AB Balder (publ)", "BALD-B.ST", '("Fastighets AB Balder" OR "Balder")', "Balder säljer innehav"),
    ("Investment AB Latour (publ)", "LATO-B.ST", '("Investment AB Latour" OR "Latour")', "Latour lyfter"),
    ("H & M Hennes & Mauritz AB (publ)", "HM-B.ST", '("H & M Hennes & Mauritz" OR "H&M")', "Därför slaktas H&M-aktien"),
    ("Samhällsbyggnadsbolaget i Norden AB (publ)", "SBB-B.ST", '("Samhällsbyggnadsbolaget i Norden" OR "SBB")', "SBB rasar"),
    ("Gruvaktiebolaget Viscaria (publ)", "VISC.ST", '("Gruvaktiebolaget Viscaria" OR "Viscaria")', "Boliden ingår avtal med Viscaria"),
    ("Walt Disney Company (The)", "DIS", '("Walt Disney" OR "Disney")', "Disney shares sink 9%"),
    ("Estée Lauder Companies (The)", "EL", '"Estée Lauder"', "Estee Lauder cuts its outlook"),
    ("Coca-Cola Company (The)", "KO", '"Coca-Cola"', "Coca-Cola raises prices"),
    ("News Corp (Class A)", "NWSA", '"News Corp"', "News Corp updates on its repurchases"),
    ("Southern Company", "SO", '"Southern Company"', "Southern Co. earnings miss"),
    ("Bank of America", "BAC", '"Bank of America"', "Bank of America falls"),
    ("JPMorgan Chase", "JPM", '("JPMorgan Chase" OR "JPMorgan")', "JP Morgan sinks"),
    ("Supermicro", "SMCI", '"Supermicro"', "Super Micro Stock Slides After Nvidia Reveals It Blocked Deals"),
    ("UnitedHealth Group", "UNH", '("UnitedHealth Group" OR "UnitedHealth")', "Unitedhealthcare Partners With Independent Pharmacies"),
    ("Consolidated Edison", "ED", '("Consolidated Edison" OR "Con Edison" OR "ConEd")', "Con Edison Arranges Forward Sale"),
    # the short name the press uses, unless it is a word or a surname
    ("Deckers Brands", "DECK", '("Deckers Brands" OR "Deckers")', "What Deckers Outdoor Holders Got Wrong"),
    ("Proact IT Group", "PACT.ST", '("Proact IT Group" OR "Proact")', "Proact: Inga tydliga data"),
    ("Booking Holdings", "BKNG", '"Booking Holdings"', "Booking.com faces a claim"),
    ("Edwards Lifesciences", "EW", '"Edwards Lifesciences"', "Edwards raises its outlook"),
    # as SEC and the exchanges write them
    ("SMITH A O CORP", "AOS", '("SMITH A O" OR "A. O. Smith")', "A.O. Smith Corp. stock outperforms"),
    ("NOVO NORDISK CLASS B", "NOVO-B.CO", '"NOVO NORDISK"', "Novo Nordisk wins approval"),
    ("Midsona AB (publ) B", "MSON-B.ST", '"Midsona"', "Midsona faller"),
    ("General Motors", "GM", '"General Motors"', "GM recalls 500,000 trucks, shares fall"),
    ("ON Semiconductor", "ON", '("ON Semiconductor" OR "onsemi")', "onsemi shares tumble 12% after guidance cut"),
    ("ExxonMobil", "XOM", '("ExxonMobil" OR "Exxon")', "Exxon vs. Chevron"),
    ("L E Lundbergföretagen AB (publ)", "LUND-B.ST", '("L E Lundbergföretagen" OR "Lundbergs" OR "Lundbergföretagen")',
     "Lundbergföretagen höjer utdelningen"),
    # known in a headline, not asked for
    ("Citigroup", "C", '"Citigroup"', "Citi to cut 20,000 jobs"), ("Dow Inc.", "DOW", '"Dow Inc."', "Dow shares slide 9%"),
    ("M&T Bank", "MTB", '"M&T Bank"', "M&T beats estimates"), ("Yum! Brands", "YUM", '"Yum! Brands"', "Yum stock falls"),
    ("Texas Instruments", "TXN", '"Texas Instruments"', "TI forecasts weak quarter"),
    ("NORSK HYDRO", "NHY.OL", '"NORSK HYDRO"', "Hydro kutter 900 stillinger")])
def test_the_name_the_press_writes_is_asked_for_and_known(name, ticker, asked, line):
    assert H.asked(name, ticker) == asked and H.names_company(line, name, ticker)


@pytest.mark.parametrize("name,ticker,line", [
    ("Dow Inc.", "DOW", "Dow Jumps 1,448 Points"), ("International Paper", "IP", "Occidental Petroleum burns paper"),
    ("H & M Hennes & Mauritz AB (publ)", "HM-B.ST", "Hon fick rätt - här är hennes prognos"),
    ("Bank of America", "BAC", "Bank of Canada holds"), ("News Corp (Class A)", "NWSA", "Good news for bulls"),
    ("S&P Global", "SPGI", "S&P 500 falls"), ("Stora Enso Oyj", "STE-R.ST", "Stora fall på börsen"),
    ("JD SPORTS FASHION PLC", "JD.L", "JD.com beats"), ("MURPHY USA INC.", "MUSA", "Murphy Oil drills"),
    ("GRAND CANYON EDUCATION, INC.", "LOPE", "A grand day for bulls"), ("Texas Instruments", "TXN", "ti amo"),
    ("SMITH A O CORP", "AOS", "Smith & Wesson sinks"), ("U.S. Bancorp", "USB", "U.S. stocks lower at close of trade"),
    ("American International Group", "AIG", "American Airlines cuts routes")])
def test_a_plain_word_is_not_the_company(name, ticker, line):
    assert not H.names_company(line, name, ticker)


def test_every_name_of_the_news_track_is_known_by_what_is_asked_for():
    """A search term whose answers the filter then drops is a silent company."""
    names = [(x.ticker, x.name) if hasattr(x, "ticker") else (x[0], x[1]) for x in N.universe()]
    assert len(names) > 700
    from vss import queue as Q
    known = Q._company_names()
    names += [(r.ticker, r.name or known.get(r.ticker) or "") for r in Q.load_queue(Q.QUEUE_PATH)]
    for ticker, name in names:
        for term in H.asked(name, ticker).strip("()").split(" OR "):
            assert H.names_company(f"Why {term[1:-1]} fell on Tuesday", name, ticker), (ticker, term)


def test_without_a_name_nothing_is_ruled_out():
    assert H.names_company("Anything", "") and H.names_company("Anything", "The Company Inc.")


RSS = b"""<rss><channel><item><title>United Natural reports</title><pubDate>05 Nov 2026 09:00:00 GMT</pubDate></item>
<item><title>United Rentals sinks</title><pubDate>04 Nov 2026 09:00:00 GMT</pubDate></item></channel></rss>"""


def _answers(monkeypatch, *codes):
    asked = []

    def opener(req, timeout):
        asked.append(req.full_url)
        code = codes[len(asked) - 1]
        if code != 200:
            raise urllib.error.HTTPError(req.full_url, code, "no", {}, None)
        return io.BytesIO(RSS)
    monkeypatch.setattr(H.urllib.request, "urlopen", opener)
    return asked


def test_a_passing_refusal_is_asked_again_and_a_lasting_one_is_said(monkeypatch):
    asked = _answers(monkeypatch, 429, 503, 200)
    assert H.search("x", nordic=False, until=date(2026, 11, 5))[0] == (date(2026, 11, 5), "United Natural reports")
    assert len(asked) == 3
    asked = _answers(monkeypatch, 429, 429, 429)
    with pytest.raises(urllib.error.HTTPError):
        H.search("x", nordic=False, until=date(2026, 11, 5))
    assert len(asked) == 3
    asked = _answers(monkeypatch, 404)
    with pytest.raises(urllib.error.HTTPError):
        H.search("x", nordic=False, until=date(2026, 11, 5))
    assert len(asked) == 1


def _fall(**more):
    f = N.Flag("URI", "United Rentals", "US", "drop", "2026-11-05", -0.12, -0.02, 1e9, mclass="own-other", close=40.0,
               own=["2026-11-04 8-K 5.02,9.01"], **more)
    return f


def test_the_reason_on_the_phone_is_about_the_company_and_never_a_failed_search(monkeypatch):
    """22 of 203 messages gave "nyheter kunde inte läsas: HTTPError" as the
    reason, with the company's own release lying unused beside it."""
    monkeypatch.setattr(N, "sec_ciks", lambda: {})
    monkeypatch.setattr(N, "our_value", lambda t: None)

    def said(*codes):
        _answers(monkeypatch, *codes)
        f = _fall()
        N.deepen([f])
        f.verdict = "no-fv"
        return f, N.notify_lines(date(2026, 11, 5), [f])[0], "\n".join(N.deep_lines(f))
    f, line, page = said(200)
    assert f.headlines == ["2026-11-04 United Rentals sinks"] and line.endswith("United Rentals sinks")
    f, line, page = said(429, 429, 429)
    assert f.headlines == [] and "VD/CFO" in line and "läsas" not in line
    assert "Nyheter: nyheterna kunde inte läsas: HTTPError 429." in page
    quiet = _fall(verdict="no-fv")
    assert "ingen rubrik den veckan nämner bolaget" in "\n".join(N.deep_lines(quiet))


def test_the_line_on_the_phone_is_the_one_about_the_fall():
    junk, fell = "2026-12-23 Sandisk Tokenized Stock: Team and Key Events", "2026-12-22 Why Sandisk Stock Plunged Today"
    f = _fall(headlines=[junk, fell])
    assert N.reason(f) == fell
    f.headlines = [junk]
    assert "VD/CFO" in N.reason(f)                      # its own release before a line that says nothing
    f.own = []
    assert N.reason(f) == junk
    f.headlines, f.series_note = [], "split 2 on 2026-12-20"
    assert N.reason(f) == "split 2 on 2026-12-20"


@pytest.mark.parametrize("name,ticker,lines,not_about", [
    ("ON Semiconductor Corporation", "ON", ("ON Semiconductor raises prices", "On Semiconductor beats estimates", "onsemi falls 11%",
                                              "Why On Semiconductor Stock Sank Today", "Shares of On Semiconductor tumble", "On Semi shares fall - CNBC"),
     ("Chip stocks rally on semiconductor demand", "KOSPI Rises on Semiconductor Rally", "Tariffs On Semiconductor Imports")),
    ("Dow Inc.", "DOW", ("Dow shares fall after outlook", "Dow Inc. to cut 4,500 jobs", "Dow stock falls 8%",
                          "Dow cuts 4,500 jobs", "Dow to cut dividend in half", "Dow slashes its dividend", "Dow Slashes Dividend in Half",
                          "Dow posts Q4 loss, will cut 4,500 jobs", "Fitch downgrades Dow\u2019s credit rating",
                          "Dow dividend yield hits 7% - is it safe?", "Fire at the Dow plant in Texas",
                          "Dow closing some European operations - Plastics News", "Dow scraps plan for plant with Mura - S&P Global",
                          "Dow weighs exit from $20 billion partnership with Aramco", "Dow to Shut Down 94,000 (t/yr) Polyols Plant"),
     ("Dow cuts losses as Nvidia rebounds", "Dow stock futures slide 500 points", "Dow falls 400 points", "Dow to close lower as yields jump",
      "Dow cuts its losses; Nasdaq rises", "Dow closes sharply lower as oil surge fuels fears", "Could Nike get booted from the Dow?",
      "Dow Slips; Oracle Shares Rally", "Strong Earnings Power Dow to Another Record - WSJ", "Dow Jones Today: What to watch")),
    ("Nasdaq, Inc.", "NDAQ", ("Nasdaq to cut hundreds of jobs", "D-Wave partners with Nasdaq Verafin", "Nasdaq stock jumps after earnings beat",
                               "Why Nasdaq Stock Is Down Today", "Nasdaq (NDAQ) Beats Q3 Earnings"),
     ("Dow, S&P 500, Nasdaq slip as Nvidia leads chip stocks lower", "Baidu reports share repurchase - Nasdaq", "Micron (NASDAQ:MU) beats",
      "Moderna to join the Nasdaq-100 Index", "Nasdaq jumps 1.6% on CoreWeave", "Delisted from the Nasdaq")),
    ("S&P Global", "SPGI", ("S&P Global raises outlook - Reuters",), ("Cement plant opens in France - S&P Global",)),
    ("Fox Corporation (Class A)", "FOXA", ("Fox wins World Cup rights",), ("Wall Street rallies - Fox Business",)),
    ("The New York Times Company", "NYT", ("New York Times adds subscribers",), ("New York stocks turn lower - New York Post",)),
    ("Paramount Skydance Corporation", "SKYD", ("Paramount wins the bid",), ("Cyber hygiene is of paramount importance",)),
    ("Norsk Hydro ASA", "NHY.OL", ("Hydro raises aluminium output", "Norsk Hydro kutter"),
     ("Hydro One raises dividend", "Hydro-Quebec signs with Newfoundland")),
    ("Motorola Solutions, Inc.", "MSI", ("Motorola Solutions wins a contract", "Motorola wins police radio order",
                                        "Motorola Solutions shares edge higher after earnings beat", "Motorola Solutions stock to watch this week"),
     ("Motorola unveils new Razr foldable phone", "Motorola Edge 70 review")),
    ("CoStar Group", "CSGP", ("CoStar sues a rival", "CoStar Group beats estimates - CoStar"),
     ("Justin Timberlake cheated with costar", "Tribute to Late Costar Richard Portnow", "News | Surrey cancels arena - CoStar")),
    ("HP Inc", "HPQ", ("HP raises outlook", "HP brings the OmniBook 5 to Korea", "HP shares fall 5%"), ("HP government pays pension arrears", "The supercar with 1,100 HP")),
    ("Tapestry", "TPR", ("Tapestry's momentum builds",), ("It is not the Bayeux Tapestry",)),
    ("Maximus", "MMS", ("Maximus wins a contract",), ("Financing of CSV Normand Maximus", "Circus Maximus Villa wins an award")),
    ("Robinhood Markets", "HOOD", ("Robinhood shares jump",), ("XRP price at Dec 23, 2026 at 1am - Robinhood",)),
    ("Atmos Energy Corporation", "ATO", ("Atmos Energy raises guidance",), ("Dolby Atmos comes to more cars",)),
    ("Southwest Airlines Co.", "LUV", ("Southwest cuts flights", "Southwest Airlines falls"), ("Southwest Gas shares jump",)),
])
def test_another_that_bears_the_name_is_not_the_company(name, ticker, lines, not_about):
    """Found by the reviewer on 2026-12-23, trying to break round 47."""
    assert all(H.names_company(x, name, ticker) for x in lines)
    assert not [x for x in not_about if H.names_company(x, name, ticker)]


def test_a_first_word_that_is_anything_is_not_asked_for_alone():
    for name in ("Motorola Solutions, Inc.", "Atmos Energy Corporation", "Hewlett Packard Enterprise Company", "Southwest Airlines Co.",
                 "Dell Technologies", "Lennox International", "Bristol-Myers Squibb", "Casey's General Stores", "Moody's Corporation", "Lowe's",
                 "McDonald's", "Becton Dickinson", "Colgate-Palmolive", "Mettler Toledo"):
        assert " OR " not in H.asked(name, "X"), name
