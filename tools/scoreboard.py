"""The improvement loop's scoreboard: is the tool better than it was?

    .venv/bin/python tools/scoreboard.py                       # the table
    .venv/bin/python tools/scoreboard.py --save before.json    # keep it
    .venv/bin/python tools/scoreboard.py --against before.json # what moved; exit 1 if anything got worse
    .venv/bin/python tools/scoreboard.py --final               # also the names the loop never sees

The owner, 2026-12-22: a loop without an answer key finds faults for ever.
This is the key. It measures five things, on inputs frozen that day, so a
number that moves was moved by the code:

  1. FIGURES   the machine's value of a US name against the value we struck
               by hand, on the filings known the day we struck it.
  2. REACH     how many of a frozen sample of filers it can value at all.
  3. GATES     faults planted in our own stores: how many the gate stops.
  4. SILENCE   `except` blocks that catch everything and leave no trace.
  5. SAFETY    libraries without a pinned version; calls that should not be
               in the code.

THE LOOP MAY NOT EDIT THIS FILE OR `reference/forbattring/facit.json`. The
table prints both hashes and the log carries them. A third of the hand
valuations are HELD OUT: the ordinary table says only that they exist, and
`--final` opens them once, when the loop is over.
"""
from __future__ import annotations

import argparse
import ast
import copy
import gzip
import hashlib
import json
import re
import statistics
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

FACIT = ROOT / "reference" / "forbattring" / "facit.json"
FROZEN_DAY = date(2026, 12, 22)
SAMPLE = 60
#: hand valuations on filers whose machine value is another thing by ruling
NOT_COMPARABLE = {"GM": "E171: the automotive business alone"}
EXTRA_CIK = {"PEP": 77476, "TPR": 1116132, "ZTS": 1555280}

#: (key, what it is, unit, +1 where more is better and -1 where less is)
MEASURES = (
    ("figures_error", "typical error against our own valuations", "%", -1),
    ("figures_worst", "worst error against our own valuations", "%", -1),
    ("figures_valued", "our own names the machine can value", "", +1),
    ("reach_valued", f"of {SAMPLE} frozen filers it can value", "", +1),
    ("gates_caught", "planted faults the gate stops", "%", +1),
    ("gates_open", "our own stores it lets through untouched", "", +1),
    ("silent_handlers", "catch-all blocks that leave no trace", "", -1),
    ("unpinned", "libraries without a pinned version", "", -1),
    ("unsafe_calls", "calls that should not be in the code", "", -1),
    ("seconds", "CPU seconds to value them all", "s", 0),
)


def main_checkout() -> Path:
    """The checkout that holds `data/`: a worktree has none of its own."""
    out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    return Path(out).parent


def frozen_dir() -> Path:
    return main_checkout() / "data" / "scoreboard"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# --- freezing the key, once -------------------------------------------------

def freeze() -> None:
    if FACIT.exists():
        raise SystemExit(f"{FACIT} exists: the key is written once and never again")
    from vss.newsdrop import _sec_get
    from vss.queue import load_queue
    out, cache = frozen_dir(), main_checkout() / "data" / "sec-cache"
    out.mkdir(parents=True, exist_ok=True)
    ciks = {e["ticker"]: e.get("cik") for e in
            yaml.safe_load((ROOT / "config" / "watchlist.yaml").read_text())["tickers"]} | EXTRA_CIK

    def keep(cik: int) -> tuple[str, int | None]:
        p = cache / f"{cik}.json"
        raw = p.read_bytes() if p.exists() else _sec_get(
            f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
        sub = json.loads(_sec_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
        (out / f"{cik}.json.gz").write_bytes(gzip.compress(raw, mtime=0))
        time.sleep(0.15)
        sic = str(sub.get("sic") or "")
        return _sha(raw), int(sic) if sic.isdigit() else None

    names = []
    for r in load_queue():
        cik, day = ciks.get(r.ticker), re.search(r"\d{4}-\d{2}-\d{2}", str(r.source))
        if (r.kind != "strike" or not cik or not day or r.ticker in NOT_COMPARABLE
                or "." in r.ticker or not r.base):
            continue
        sha, sic = keep(int(cik))
        names.append({"ticker": r.ticker, "cik": int(cik), "sic": sic, "as_of": day[0],
                      "ours": r.base, "facts_sha256": sha})
    names.sort(key=lambda n: _sha(n["ticker"].encode()))
    for i, n in enumerate(names):
        n["set"] = "held-out" if i % 3 == 0 else "open"
    names.sort(key=lambda n: n["ticker"])
    have = {n["cik"] for n in names}
    pool = sorted((int(p.stem) for p in cache.glob("*.json") if int(p.stem) not in have),
                  key=lambda c: _sha(str(c).encode()))[:SAMPLE]
    sample = []
    for cik in pool:
        sha, sic = keep(cik)
        sample.append({"cik": cik, "sic": sic, "facts_sha256": sha})
    FACIT.write_text(json.dumps({"frozen": FROZEN_DAY.isoformat(), "names": names,
                                 "sample": sample}, indent=1) + "\n")
    print(f"{len(names)} valuations and {len(sample)} filers frozen")


def facts_of(row: dict) -> dict:
    raw = gzip.decompress((frozen_dir() / f"{row['cik']}.json.gz").read_bytes())
    if _sha(raw) != row["facts_sha256"]:
        raise SystemExit(f"CIK {row['cik']}: the frozen filings are not the ones the key was made on")
    return json.loads(raw)


# --- 1 and 2: figures and reach ---------------------------------------------

def value(row: dict, as_of: date) -> tuple[float | None, str]:
    from tools.backtest import method as ME
    from vss.newsdrop import unreadable_kind
    kind = unreadable_kind(row["sic"])
    if kind:
        return None, kind
    try:
        r = ME.evaluate(facts_of(row), as_of, ticker=row.get("ticker", str(row["cik"])),
                        cik=row["cik"], sic=row["sic"])
    except Exception as exc:  # noqa: BLE001 -- a crash is a result, and is printed
        return None, f"CRASH {type(exc).__name__}: {exc}"[:120]
    return (r["fv_base"], "ok") if r["status"] == "ok" else (None, r["status"][:120])


def figures(key: dict, final: bool) -> tuple[dict, list[dict]]:
    rows = []
    for n in key["names"]:
        if n["set"] == "held-out" and not final:
            continue
        v, why = value(n, date.fromisoformat(n["as_of"]))
        rows.append({"ticker": n["ticker"], "set": n["set"], "ours": n["ours"], "machine": v,
                     "why": why, "error": abs(v / n["ours"] - 1) if v is not None else None})
    err = [r["error"] for r in rows if r["set"] == "open" and r["error"] is not None]
    out = {"figures_error": round(100 * statistics.median(err), 1),
           "figures_worst": round(100 * max(err), 1), "figures_valued": len(err)}
    if final:
        held = [r["error"] for r in rows if r["set"] == "held-out" and r["error"] is not None]
        out |= {"held_out_error": round(100 * statistics.median(held), 1),
                "held_out_valued": len(held)}
    return out, rows


def reach(key: dict) -> tuple[dict, list[dict]]:
    rows = [dict(zip(("machine", "why"), value(n, FROZEN_DAY)), cik=n["cik"]) for n in key["sample"]]
    return {"reach_valued": sum(r["machine"] is not None for r in rows)}, rows


# --- 3: faults planted in our own stores ------------------------------------

def _figures(doc: dict, where: str) -> dict | None:
    """The figures of the newest balance sheet or of the newest year."""
    if where == "latest" and (doc.get("roll_forward") or {}).get("figures"):
        return doc["roll_forward"]["figures"]
    rows = [r for r in (doc.get("annual") or []) + (doc.get("periods") or [])
            if "cash_and_equivalents" in (r.get("figures") or {})]
    return max(rows, key=lambda r: str(r["period_end"]))["figures"] if rows else None


def _field(figures: dict, field: str) -> str:
    """`capex` is one line in some stores and two in others."""
    return next((f for f in ("capex_combined", "capex_ppe") if f in figures), field) \
        if field == "capex" else field


def _scale(where: str, field: str, by: float):
    def plant(doc: dict) -> bool:
        figures = _figures(doc, where) or {}
        f = figures.get(_field(figures, field))
        if not isinstance(f, dict) or not f.get("value"):
            return False
        f["value"] = type(f["value"])(f["value"] * by) if by >= 1 or by < 0 else f["value"] * by
        return True
    return plant


def _drop(where: str, field: str):
    def plant(doc: dict) -> bool:
        figures = _figures(doc, where) or {}
        return figures.pop(_field(figures, field), None) is not None
    return plant


def _currency(doc: dict) -> bool:
    was = doc.get("reporting_currency")
    doc["reporting_currency"] = "JPY" if was != "JPY" else "USD"
    return bool(was)


def _money_unit(doc: dict) -> bool:
    was = doc.get("money_unit")
    doc["money_unit"] = {"whole": "millions", "millions": "whole", "thousands": "millions"}.get(was, was)
    return was in ("whole", "millions", "thousands")


def _unverified(doc: dict) -> bool:
    f = (_figures(doc, "year") or {}).get("operating_cash_flow")
    if not isinstance(f, dict) or "status" not in f:
        return False
    f["status"] = "UNVERIFIED"
    return True


FAULTS = {
    "cash x 1,000, latest balance sheet": _scale("latest", "cash_and_equivalents", 1000),
    "cash x 1,000, year end": _scale("year", "cash_and_equivalents", 1000),
    "cash / 1,000, year end": _scale("year", "cash_and_equivalents", 0.001),
    "cash turned negative": _scale("year", "cash_and_equivalents", -1),
    "long debt x 1,000, latest": _scale("latest", "financial_liabilities_noncurrent", 1000),
    "long debt x 10, latest": _scale("latest", "financial_liabilities_noncurrent", 10),
    "long debt missing, latest": _drop("latest", "financial_liabilities_noncurrent"),
    "long debt missing, year end": _drop("year", "financial_liabilities_noncurrent"),
    "shares x 1,000": _scale("year", "diluted_weighted_average_shares", 1000),
    "shares / 1,000": _scale("year", "diluted_weighted_average_shares", 0.001),
    "shares x 10": _scale("year", "diluted_weighted_average_shares", 10),
    "cash flow x 1,000": _scale("year", "operating_cash_flow", 1000),
    "cash flow x 10": _scale("year", "operating_cash_flow", 10),
    "cash flow turned negative": _scale("year", "operating_cash_flow", -1),
    "capital spend turned positive": _scale("year", "capex", -1),
    "capital spend x 1,000": _scale("year", "capex", 1000),
    "capital spend missing": _drop("year", "capex"),
    "revenue x 1,000": _scale("year", "revenue", 1000),
    "operating profit x 1,000": _scale("year", "operating_income", 1000),
    "currency changed": _currency,
    "money unit changed": _money_unit,
    "a figure nobody checked": _unverified,
}


def gate(doc: dict, path: Path) -> tuple[bool, set[str]]:
    """(may section 5 run, what it flagged). A file that does not parse is stopped."""
    from vss import manual as M
    try:
        g = M.section5_gate(M.parse_manual(doc, path=path), as_of=FROZEN_DAY)
    except Exception as exc:  # noqa: BLE001 -- refused at the door is refused
        return False, {type(exc).__name__}
    return not g.refusals, {f"{f.kind} {f.subject}" for f in g.flags}


def gates() -> tuple[dict, dict]:
    from vss import yamlio
    out = {name: [0, 0, 0] for name in FAULTS}     # stopped, flagged only, planted
    through = 0     # a gate that refuses everything stops every fault too
    for p in sorted((ROOT / "config" / "manual").glob("*.yaml")):
        doc = yamlio.load(p.read_text())
        runs, flags = gate(copy.deepcopy(doc), p)
        if not runs:
            continue
        through += 1
        for name, plant in FAULTS.items():
            bad = copy.deepcopy(doc)
            if not plant(bad):
                continue
            ok, now = gate(bad, p)
            out[name][0] += not ok
            out[name][1] += ok and bool(now - flags)
            out[name][2] += 1
    stopped, total = sum(v[0] for v in out.values()), sum(v[2] for v in out.values())
    return {"gates_caught": round(100 * stopped / total, 1), "gates_open": through}, out


# --- 4 and 5: silence and safety --------------------------------------------

def _broad(h: ast.ExceptHandler) -> bool:
    names = h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]
    return any(n is None or (isinstance(n, ast.Name) and n.id in ("Exception", "BaseException"))
               for n in names)


def code_files() -> list[Path]:
    return sorted((ROOT / "vss").glob("*.py")) + sorted((ROOT / "tools").rglob("*.py"))


def silence() -> tuple[dict, list[str]]:
    """A catch-all whose body neither calls anything, raises, nor uses the
    exception: nobody will ever know it fired."""
    found = []
    for p in code_files():
        for h in ast.walk(ast.parse(p.read_text())):
            if not isinstance(h, ast.ExceptHandler) or not _broad(h):
                continue
            inside = [y for b in h.body for y in ast.walk(b)]
            told = any(isinstance(y, (ast.Call, ast.Raise)) for y in inside)
            used = h.name and any(isinstance(y, ast.Name) and y.id == h.name for y in inside)
            if not told and not used:
                found.append(f"{p.relative_to(ROOT)}:{h.lineno}")
    return {"silent_handlers": len(found)}, found


def safety() -> tuple[dict, list[str]]:
    found = []
    for p in code_files():
        for c in ast.walk(ast.parse(p.read_text())):
            if not isinstance(c, ast.Call):
                continue
            fn, kw = ast.unparse(c.func), {k.arg: ast.unparse(k.value) for k in c.keywords}
            bad = ("shell" if kw.get("shell") == "True" else
                   "verify off" if kw.get("verify") == "False" else
                   fn if fn in ("eval", "exec", "os.system", "pickle.load", "pickle.loads",
                                "yaml.unsafe_load", "yaml.full_load", "tempfile.mktemp") else
                   "no timeout" if fn.rsplit(".", 1)[-1] == "urlopen" and "timeout" not in kw
                   and len(c.args) < 3 else None)
            if bad:
                found.append(f"{p.relative_to(ROOT)}:{c.lineno} {bad}")
    req = [ln.split("#")[0].strip() for ln in (ROOT / "requirements.txt").read_text().splitlines()]
    loose = [r for r in req if r and "==" not in r]
    return {"unpinned": len(loose), "unsafe_calls": len(found)}, found


# --- the table --------------------------------------------------------------

def measure(final: bool = False) -> dict:
    key, t0 = json.loads(FACIT.read_text()), time.process_time()
    f, frows = figures(key, final)
    r, rrows = reach(key)
    seconds = round(time.process_time() - t0, 1)
    g, grows = gates()
    s, srows = silence()
    u, urows = safety()
    return {"measures": f | r | g | s | u | {"seconds": seconds},
            "hash": {"scoreboard": _sha(Path(__file__).read_bytes())[:12],
                     "facit": _sha(FACIT.read_bytes())[:12]},
            "held_out": sum(n["set"] == "held-out" for n in key["names"]),
            "figures": frows, "reach": rrows, "gates": grows, "silent": srows, "unsafe": urows}


def table(now: dict, before: dict | None = None) -> tuple[list[str], list[str]]:
    lines = ["| Measure | " + ("Before | Now | |" if before else "Now |"),
             "|---|" + ("---:|---:|---|" if before else "---:|")]
    worse = []
    for key, words, unit, sign in MEASURES:
        b = now["measures"][key]
        if before is None:
            lines.append(f"| {words} | {b}{unit} |")
            continue
        a = before["measures"][key]
        mark = "" if a == b or not sign else "better" if (b - a) * sign > 0 else "WORSE"
        if mark == "WORSE":
            worse.append(key)
        lines.append(f"| {words} | {a}{unit} | {b}{unit} | {mark} |")
    return lines, worse


def details(now: dict) -> list[str]:
    L = ["", "Against our own valuations, worst first:"]
    for r in sorted(now["figures"], key=lambda r: -(r["error"] if r["error"] is not None else 9e9)):
        m = f"{r['machine']:,.2f} ({r['machine'] / r['ours']:.2f}x)" if r["machine"] is not None else r["why"]
        L.append(f"- {r['ticker']} [{r['set']}]: ours {r['ours']:,.2f}, machine {m}")
    L += ["", "Planted faults (stopped / flagged only / planted):"]
    L += [f"- {k}: {v[0]} / {v[1]} / {v[2]}" for k, v in now["gates"].items()]
    L += ["", "Not valued in the sample:"]
    L += [f"- {r['cik']}: {r['why']}" for r in now["reach"] if r["machine"] is None]
    if now["unsafe"]:
        L += ["", "Calls:"] + [f"- {x}" for x in now["unsafe"]]
    return L


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--save", type=Path, help="write the measurement to this file")
    ap.add_argument("--against", type=Path,
                    help="compare with a saved measurement; exit 1 if a measure got worse")
    ap.add_argument("--final", action="store_true",
                    help="open the held-out valuations: once, when the loop is over")
    ap.add_argument("--details", action="store_true", help="every name, fault and refusal")
    ap.add_argument("--freeze", action="store_true",
                    help="write the answer key; refuses if there is one")
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    if a.freeze:
        freeze()
        return 0
    now = measure(final=a.final)
    before = json.loads(a.against.read_text()) if a.against else None
    lines, worse = table(now, before)
    if before and before["hash"] != now["hash"]:
        lines.append("\n**THE SCOREBOARD OR THE KEY HAS CHANGED since the saved measurement.**")
        worse.append("hash")
    print("\n".join(lines))
    print(f"\nscoreboard {now['hash']['scoreboard']}, key {now['hash']['facit']}; "
          f"{now['held_out']} valuations held out")
    if a.final:
        print(f"held out: typical error {now['measures']['held_out_error']}% "
              f"on {now['measures']['held_out_valued']} valued")
    if a.details:
        print("\n".join(details(now)))
    if a.save:
        a.save.write_text(json.dumps(now, indent=1))
    return 1 if worse else 0


if __name__ == "__main__":
    raise SystemExit(main())
