"""THE MASTER LIST -- every company we have looked at, in four groups, on one
page, to read like the morning paper.

    .venv/bin/python tools/master_list.py           # write reports/HUVUDLISTA.md, print the short version
    .venv/bin/python tools/master_list.py --short   # print the short version only (the session-start hook)

Owner 2026-11-09: "det ska finnas som att läsa morgontidningen den listan" --
one list split into what we own, what we watch, what is valued and waits for
a review, and what we said no to (and why, and what would change it). It is
shown first in every session (a SessionStart hook runs `--short`) and
rebuilt every night after the queue (`vss queue` calls `build()`).

READ-ONLY: it reads config/watchlist.yaml, config/queue.yaml,
data/queue_state.json (the queue's last closes), config/shadow_book.csv and
the private sift verdicts reference/screens/*.yaml, and writes one file in
reports/ (gitignored). It decides nothing; a name moves between groups only
when its status moves in those files.

VALUE KINDS, because they are not equal: `strike` is the method's full
valuation from a hand-read store; `machine` (tools/warren.py) and `rough`
(tools/rough_fv.py) are screens; `sift` is the 2026-11-09 Nordic sift on the
issuer's own Q3 figures. Only a strike is a value to buy on.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vss import atomic, yamlio  # noqa: E402
from vss.valuation import absurd_cases  # noqa: E402

OUT = ROOT / "reports" / "HUVUDLISTA.md"
BAR = 1.18          # the sift's bar: price at most 85 % of base
KIND_SV = {"strike": "full värdering", "machine": "maskin", "rough": "grov", "sift": "sållning (grov)"}
#: 48 of 130 prices were from November on 23 December, and nothing said so
OLD_PRICE_DAYS = 7
GROUPS = ("ÄGDA", "KANDIDATER", "BEVAKAS", "ATT GRANSKA", "NEJ")


def _f(v):
    try:
        return None if v in (None, "", "None") else float(str(v).replace(",", ""))
    except ValueError:
        return None


def _short(s, n=150):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _last_dated(notes: str) -> str:
    """The newest dated sentence of a watchlist note, else its first sentence."""
    text = " ".join(str(notes or "").split())
    best = None
    for m in re.finditer(r"(20\d\d-\d\d-\d\d)[^.]{0,400}\.", text):
        if best is None or m.group(1) >= best.group(1):
            best = m
    if best:
        return best.group(0)
    return text.split(". ")[0]


def old_price(close_date: str | None, today: date | None = None) -> bool:
    """Whether the price is too old to stand without its day beside it."""
    return not close_date or close_date < ((today or date.today()) - timedelta(days=OLD_PRICE_DAYS)).isoformat()


def cached_close(ticker: str, close: float | None, close_date: str | None) -> tuple[float | None, str | None]:
    """The nightly run's last close where it is newer than the one given."""
    from vss.fetch import read_cache
    frame, _ = read_cache(ROOT / "data" / "cache", ticker)
    held = frame["Close"].dropna() if frame is not None else []
    day = str(held.index[-1])[:10] if len(held) else ""
    return (float(held.iloc[-1]), day) if day > (close_date or "") else (close, close_date)


def load() -> dict[str, dict]:
    wl = {n["ticker"]: n for n in yamlio.load((ROOT / "config/watchlist.yaml").read_text())["tickers"]}
    q = {n["ticker"]: n for n in yamlio.load((ROOT / "config/queue.yaml").read_text())["names"]}
    try:
        st = json.loads((ROOT / "data/queue_state.json").read_text())
    except (OSError, ValueError):
        st = {}
    shadow: dict[str, dict] = {}
    try:
        for r in csv.DictReader((ROOT / "config/shadow_book.csv").open()):
            if r["ticker"] not in shadow or r["verdict_date"] >= shadow[r["ticker"]]["verdict_date"]:
                shadow[r["ticker"]] = r
    except OSError:
        pass
    sift: dict[str, dict] = {}
    for f in sorted((ROOT / "reference/screens").glob("*.yaml")):
        d = yamlio.load(f.read_text()) or {}
        for t, v in (d.get("names") or {}).items():
            if v:
                sift[t] = dict(v, sift_date=str(d.get("date")), sift_source=d.get("source"))

    rows: dict[str, dict] = {}
    for t in set(wl) | set(q) | set(shadow) | set(sift):
        w, e, s, v = wl.get(t, {}), q.get(t, {}), shadow.get(t), sift.get(t)
        status = e.get("status") or w.get("status") or (s and s["verdict"]) or (v and v["verdict"])
        if status == "OFF-WATCHLIST" and v and not w:   # a sift name the queue watches: the sift's verdict
            status = v["verdict"]
        close = _f((st.get(t) or {}).get("close"))
        close_date = (st.get(t) or {}).get("close_date")
        if close is None and v:
            close, close_date = _f(v.get("price")), v.get("sift_date")
        if old_price(close_date):                  # the nightly run reads prices the queue does not carry
            close, close_date = cached_close(t, close, close_date)
        bear, base, bull = (_f(e.get(k)) for k in ("bear", "base", "bull"))
        if _f(e.get("base_cap")) is not None:      # a ruling's cap stands over the struck value (E166)
            bear = _f(e.get("bear_cap")) if _f(e.get("bear_cap")) is not None else bear
            base = _f(e.get("base_cap"))
            bull = _f(e.get("bull_cap")) if _f(e.get("bull_cap")) is not None else bull
        kind = e.get("kind")
        mach = (st.get(t) or {}).get("machine")
        if kind == "machine" and mach:             # valued again by the nightly queue
            bear, base, bull = _f(mach.get("bear")), _f(mach.get("base")), None
        if base is None and _f(w.get("fv_base")) is not None:
            base, kind = _f(w.get("fv_base")), "strike"
            bull = _f(w.get("fv_bull"))
        if base is None and v:
            bear, base, bull, kind = _f(v.get("bear")), _f(v.get("base")), _f(v.get("bull")), v.get("kind") or "sift"
        void = w.get("fv_void")
        if void:                                   # the queue reads no such value either (`vss.queue.apply_voids`)
            bear = base = bull = kind = None
        why = (void and f"VÄRDET UNDERKÄNT: {void}") or e.get("note") or (v and v.get("why")) or (s and s.get("decided_by")) or _last_dated(w.get("notes"))
        nxt = None
        if e.get("gate_until") or e.get("gate_event"):
            nxt = (str(e.get("gate_until") or ""), str(e.get("gate_event") or ""))
        elif w.get("catalyst_date") and not w.get("catalyst_resolved"):
            nxt = (str(w["catalyst_date"]), str(w.get("catalyst_event") or ""))
        elif v and v.get("next"):
            nxt = ("", v["next"])
        ratio = base / close if base and close and base > 0 else None
        # S-B6 / B7: a value the queue draws no line from is no reason to
        # review (INGR stood second in the list on a bear of -12.62)
        stopped = (absurd_cases(bear, base) or (e.get("bear_missing") and "bear DATA MISSING")
                   or ((st.get(t) or {}).get("zone") == "split" and "the share was divided after the value")) or None
        rows[t] = {"ticker": t, "stopped": stopped, "name": e.get("name") or w.get("name") or (v and v.get("name")) or t,
                   "status": status, "close": close, "close_date": close_date, "bear": bear,
                   "base": base, "bull": bull, "kind": kind, "ratio": ratio, "why": why, "next": nxt,
                   "shares": e.get("shares"), "tier": e.get("tier") or w.get("tier")}
    return rows


def group(r: dict) -> str:
    s = (r["status"] or "").upper()
    if s == "HELD":
        return "ÄGDA"
    if s in ("WATCH-PRICED", "WATCH-GATED", "WATCH"):
        return "BEVAKAS"
    if s == "CANDIDATE":                    # reviewed and worth buying, once struck
        return "KANDIDATER"
    if s in ("PIPELINE", "INTAKE", "CONDITIONAL"):
        return "ATT GRANSKA"
    if s == "OFF-WATCHLIST" and r["ratio"] and r["ratio"] >= BAR and not r.get("stopped"):
        return "ATT GRANSKA"
    return "NEJ"


def _n(v):
    if v is None:
        return "–"
    return f"{v:,.0f}".replace(",", " ") if abs(v) >= 1000 else f"{v:.2f}".rstrip("0").rstrip(".")


def _price(r: dict) -> str:
    """The price, with its day where it is not this week's."""
    old = r["close"] is not None and old_price(r["close_date"])
    return _n(r["close"]) + (f" ({r['close_date'] or 'okänd dag'})" if old else "")


def _of_day(r: dict) -> str:
    return f" (kurs {r['close_date'] or 'okänd dag'})" if old_price(r["close_date"]) else ""


def _row(r: dict) -> str:
    nxt = ("PASSERAT, ej läst: " if gate_passed(r) else "") + " ".join(x for x in (r["next"] or ()) if x)
    ratio = f"{r['ratio']:.2f}" if r["ratio"] else "–"
    kind = KIND_SV.get(r["kind"], "–") + (" STOPPAD" if r.get("stopped") else "")
    return (f"| {r['ticker']} | {_short(r['name'], 28)} | {r['status'] or '–'} | {_price(r)} | {_n(r['bear'])} | "
            f"{_n(r['base'])} | {_n(r['bull'])} | {ratio} | {kind} | {_short(r['why'])} | {_short(nxt, 60)} |")


def gate_passed(r: dict, today: date | None = None) -> bool:
    """A name we own or follow whose dated event has passed with no reading
    booked (the date is moved, or `catalyst_resolved` set, when it is read)."""
    m = re.search(r"20\d\d-\d\d-\d\d", (r["next"] or ("",))[0])
    return bool(m) and group(r) in ("ÄGDA", "KANDIDATER", "BEVAKAS", "ATT GRANSKA") \
        and date.fromisoformat(m.group(0)) < (today or date.today())


def upcoming(rows: dict, days: int = 21) -> list[tuple[str, dict]]:
    today, out = date.today(), []
    for r in rows.values():
        if not r["next"]:
            continue
        m = re.search(r"20\d\d-\d\d-\d\d", " ".join(r["next"]))
        if m and today <= date.fromisoformat(m.group(0)) <= today + timedelta(days=days):
            out.append((m.group(0), r))
    return sorted(out, key=lambda x: x[0])


def recent_releases(path: Path | None = None, days: int = 7,
                    today: date | None = None) -> list[tuple[str, str, bool]]:
    """The companies' own news the queue read in the last `days` days
    (`releases_recent` in data/queue_state.json, written by `vss queue`
    since 2026-12-04 -- Proact's Move deal went unseen on 2026-12-03),
    material first, newest first: (ticker, line, material)."""
    try:
        st = json.loads((path or ROOT / "data/queue_state.json").read_text())
    except (OSError, ValueError):
        return []
    cut = ((today or date.today()) - timedelta(days=days)).isoformat()
    out = [(t, x, bool(m)) for t, v in st.items() if isinstance(v, dict)
           for x, m in v.get("releases_recent", []) if x[:10] >= cut]
    out.sort(key=lambda e: e[1][:10], reverse=True)
    out.sort(key=lambda e: not e[2])
    return out


def render(rows: dict) -> tuple[str, str]:
    by = {g: [] for g in GROUPS}
    for r in rows.values():
        by[group(r)].append(r)
    for g in by:
        by[g].sort(key=lambda r: -(r["ratio"] or 0))
    today = date.today().isoformat()
    head = ("| Ticker | Namn | Status | Kurs | Bear | Base | Bull | Base/kurs | Värdering | Varför | Nästa |\n"
            "|---|---|---|---:|---:|---:|---:|---:|---|---|---|")
    full = [f"# Huvudlistan {today}", "",
            f"Alla bolag vi har tittat på: **{len(rows)}** -- ägda {len(by['ÄGDA'])}, bevakas {len(by['BEVAKAS'])}, "
            f"kandidater {len(by['KANDIDATER'])}, att granska {len(by['ATT GRANSKA'])}, nej {len(by['NEJ'])}. "
            "Base/kurs över 1,18 = kursen minst 15 % under base. **Bara 'full värdering' är ett värde att köpa på**; "
            "maskin, grov och sållning är skärmar.", ""]
    ev = upcoming(rows)
    if ev:
        full += ["## Kommande händelser (21 dagar)", ""] + [f"- {d} **{r['ticker']}** {r['next'][1]}" for d, r in ev] + [""]
    besked_all = recent_releases()
    if besked_all:
        full += ["## Bolagens egna besked (7 dagar; ! = MAR/väsentligt, skickat som notis)", ""] + [
            f"- **{t}**{' !' if m else ''} {x}" for t, x, m in besked_all] + [""]
    titles = {"ÄGDA": "Ägda", "KANDIDATER": "Kandidater (granskade, köpvärda -- strikas före köp)", "BEVAKAS": "Bevakas (värderade, väntar på pris eller händelse)",
              "ATT GRANSKA": "Att granska (värderade, inte genomgångna)", "NEJ": "Nej (och varför)"}
    for g in GROUPS:
        full += [f"## {titles[g]} ({len(by[g])})", "", head] + [_row(r) for r in by[g]] + [""]
    full += ["*Byggd av tools/master_list.py ur watchlist, kön, skuggboken och sållningarna. "
             "Ändrar ingenting. Notiser kommer från kön (vss queue) på köp/titta/sälj/spärr/rapport.*"]

    s = [f"HUVUDLISTAN {today}: {len(rows)} bolag -- ägda {len(by['ÄGDA'])}, kandidater {len(by['KANDIDATER'])}, bevakas {len(by['BEVAKAS'])}, "
         f"att granska {len(by['ATT GRANSKA'])}, nej {len(by['NEJ'])}  (hela: reports/HUVUDLISTA.md)"]
    s.append("ÄGDA: " + "; ".join(f"{r['ticker']} {_price(r)} (base {_n(r['base'])})" for r in by["ÄGDA"]))
    if by["KANDIDATER"]:
        s.append("KANDIDATER: " + "; ".join(
            f"{r['ticker']} {_price(r)} (bear {_n(r['bear'])} / base {_n(r['base'])})" for r in by["KANDIDATER"]))
    top = [r for r in by["ATT GRANSKA"] if r["ratio"]][:6]
    s.append("ATT GRANSKA, billigast: " + "; ".join(
        f"{r['ticker']} {r['ratio']:.2f}{_of_day(r)} [{KIND_SV.get(r['kind'], '–')}]" for r in top))
    near = [r for r in by["BEVAKAS"] if r["ratio"] and r["ratio"] >= BAR]
    if near:
        s.append("BEVAKAS under linjen: " + "; ".join(
            f"{r['ticker']} {r['ratio']:.2f}{_of_day(r)}" + (" (stoppad: bear saknas eller ≤0, eller aktien delad)" if r.get("stopped") else "")
            for r in near))
    passed = sorted((r for r in rows.values() if gate_passed(r)), key=lambda r: r["next"][0])
    if passed:
        s.append("PASSERADE HÄNDELSER, ej lästa: " + "; ".join(
            f"{r['ticker']} {r['next'][0]} {_short(r['next'][1], 40)}" for r in passed))
    besked = recent_releases()
    if besked:
        s.append("BESKED (7 dagar, ! = MAR/väsentligt): " + "; ".join(
            f"{t}{'!' if m else ''} {_short(x, 70)}" for t, x, m in besked[:8]))
    if ev:
        s.append("KOMMANDE: " + "; ".join(f"{d} {r['ticker']} {_short(r['next'][1], 40)}" for d, r in ev[:8]))
    return "\n".join(full) + "\n", "\n".join(s)


def build(write: bool = True) -> str:
    full, short = render(load())
    if write:
        OUT.parent.mkdir(exist_ok=True)
        atomic.write_text(OUT, full)
    return short


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="The master list: every company looked at -- owned, "
                    "candidates, watched, to review, no -- on one page. "
                    "Writes reports/HUVUDLISTA.md and prints the short version.")
    ap.add_argument("--short", action="store_true", help="print the short version, write nothing")
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    print(build(write=not a.short))
    return 0


if __name__ == "__main__":
    sys.exit(main())
