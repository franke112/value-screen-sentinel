"""Take the owner's amounts out of the public copy, and stop it if one is left.

    python tools/mask_amounts.py --src ~/stocks --dst ~/vss-public          # mask, then check
    python tools/mask_amounts.py --src ~/stocks --dst ~/vss-public --check  # only check

Run by tools/mirror_public.sh after the copying. What goes: how many shares he
holds or traded, what that came to in kronor, and the size of the portfolio.
What stays: the names, the prices per share, the values and the rulings.

Two readings, because either alone lets something through. The WORDS: a count
before "shares" or "aktier", an amount before "SEK" or "kr", in the files that
hold his trades. The NUMBERS: every amount those files hold is collected from
the private copy and looked for in every text file of the public one. The
second also runs as the check, and the check decides: exit 1, and nothing of
it should be committed.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

#: the files his trades are written in: every line is read
MONEY = ("config/watchlist.yaml", "config/queue.yaml", "config/sales_reconciled.yaml")
#: where he is written about in passing: only a line that is about him
PASSING = ("reference/**/*.md", "reference/reviews/**/*.yaml", "tools/**/*.py", "tests/*.py", "docs/*.md", "README.md", "CLAUDE.md")
TEXT = {".md", ".yaml", ".yml", ".py", ".csv", ".json", ".html", ".txt", ".sh", ".service", ".toml"}
#: companies' own figures, where the same digits are a coincidence
COMPANIES = ("config/manual/", "config/history/", "config/universe/", "reference/run-records/", "reference/events/", "tests/fixtures/")

HEAD = ("# PUBLIC COPY: the owner's share counts are written NN and his amounts NNN\n"
        "# (tools/mask_amounts.py). Prices, values and rulings are as they stand.\n")

_NUM = r"\d{1,3}(?:[ ,\u00a0\u202f]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
_THOUSANDS = r"\d{1,3}(?:[ ,\u00a0\u202f]\d{3})+(?:\.\d{1,2})?"
_COMPANY = r"(?! ?(?:/|m\b|mn\b|bn\b|million|thousand|diluted|outstanding|repurchased|a share|max-buy))"
_AMOUNT = re.compile(rf"(?<![\w.,])({_NUM}) ?(SEK|kr|kronor)\b{_COMPANY}")
_COUNT = re.compile(rf"(?<![\w.,-])(\d{{1,3}})(?:(\s+of\s+(?:the\s+)?)(\d{{1,3}}))?(\s+(?:further\s+)?(?:shares|SHARES|share|aktier|aktie|st|(?:centa|academedia)\s+aktier)\b){_COMPANY}")
_TIMES = re.compile(r"(?<![\w.,-])(\d{1,3})( ?(?:x|×) ?| at | @ )(?=\d+[.,]\d)")
_LOTS = re.compile(r"(?<=\s)x(\d{1,3})(?=\s)")
#: said of him without a unit: "(-1,234.50)", "123,444", "the 222 added", "11k"
_BARE = re.compile(rf"(?<![\w.,/-])-?(?:{_THOUSANDS})(?![\w,.]\d|\d|%){_COMPANY}|(?<=[(,; ])-\d+[.,]\d\d(?=[);,])|(?<![\w.,-])\d{{1,3}} ?k\b"
                   r"|(?<![\w.,-])\d{1,3}(?= (?:added|held|kept|left|CRUS|sold in all)\b)")
_UNITS = re.compile(r"(?<![\w.,])\d+\.\d{3,}(?= (?:at|units|\+)|,)")
#: a price per share says so itself; any other kronor are a sum
_PER_SHARE = re.compile(r"(?:\bat|\bGAV|entry(?: basis)?|MBP|[Ss]top|base|bear|bull|value|against|close|closed|price|from|to|the|på|=|->|FV_base|max-buy|high|low|for)\s*:?\s*~?$")
_HIS = re.compile(r"Avanza|avanza|E157|§ ?7\b|\b(?:BOUGHT|SOLD|ADDED|HELD|SALES|bought|sold|köpt|sålt|såld|äger|ägs|innehav\w*|proceeds|position\w*|holding|buffer|portfolio|portfölj\w*|shares held)\b|-positionen|\baktier\b|the owner set aside|i det bolaget|account \d{7}|account (?:ACCOUNT|BUFFER)|gain \+")
#: the stricter one, for texts that are mostly about the companies
_HIM = re.compile(r"Avanza|avanza|E157|\b(?:BOUGHT|SOLD|HELD)\b|shares held|(?:whole|entire) (?:position|holding)|[Dd]u (?:har|äger)|[Jj]ag har|som nu ägs|ÄGD|aktier\b.*(?:portfölj|ägar|position)|position på \d+ aktier|§7-taket|ACAD-positionen|det är \d+ aktier", re.I)
_VALUES = re.compile(r"^\s*-?\s*(?:fv_base|fv_bear|fv_bull|base|bear|bull|base_cap|bear_cap|bull_cap|price|entry|mbp|stop_price)\s*:\s*(\d[\d.]*)", re.M)
_FIELDS = re.compile(r"^(\s*)(shares|proceeds_sek|portfolio_sek)(\s*:\s*)(-?[\d.]+)([ \t]*#.*)?$", re.M)
_PARKED = re.compile(r"(value_sek:? +|Avanza (?:Zero|USA|Global): *)(\d{4,})")


def _value(text: str) -> float:
    t = re.sub(r"[ \u00a0\u202f-]", "", text)
    t = re.sub(r",(?=\d{3}(?:\D|$))", "", t).replace(",", ".")
    return float(t)


def _is_sum(line: str, m: re.Match, prices: set[float]) -> bool:
    """Kronor that are a sum and not a price: four figures and up, or, on a
    line about him, a smaller one that no word calls a price."""
    v = _value(m[1])
    if v in prices:
        return False
    return v >= 1000 or bool(v >= 100 or re.search(r"[.,]\d\d$", m[1])) and bool(_HIS.search(line)) \
        and not _PER_SHARE.search(line[max(0, m.start() - 24):m.start()])


def company_values(src: Path) -> set[float]:
    """The prices and values of the names, which stay: Evolution's base is
    1,032.95 kronor and is nobody's position."""
    return {float(m[1].rstrip(".")) for name in MONEY[:2] if (src / name).exists()
            for m in _VALUES.finditer((src / name).read_text(encoding="utf-8"))}


def private_numbers(src: Path, prices: set[float]) -> set[float]:
    """Every amount of five figures, or of four to the öre, that his own files hold."""
    out: set[float] = set()
    for name in MONEY:
        text = (src / name).read_text(encoding="utf-8") if (src / name).exists() else ""
        out |= {float(m[4]) for m in _FIELDS.finditer(text) if m[2] != "shares"} | {float(m[2]) for m in _PARKED.finditer(text)}
        for line in text.splitlines():
            out |= {_value(m[1]) for m in _AMOUNT.finditer(line) if _is_sum(line, m, prices)}
            if "Avanza" in line:
                out |= {_value(m[0]) for m in _BARE.finditer(line) if re.search(r"\d{3}$|[.,]\d\d$", m[0])}
    # a round thousand is anybody's figure; 1,234.56 is his
    return {abs(v) for v in out if v and abs(v) not in prices and (abs(v) >= 10_000 and v % 1000 or abs(v) >= 1000 and v % 1)}


def private_counts(src: Path) -> re.Pattern | None:
    """His share counts of three figures, for the texts that repeat them bare."""
    told: set[str] = set()
    for name in MONEY[:2]:
        text = (src / name).read_text(encoding="utf-8") if (src / name).exists() else ""
        told |= {m[k] for m in _COUNT.finditer(text) for k in (1, 3) if m[k]} | {m[4] for m in _FIELDS.finditer(text) if m[2] == "shares"}
    told = {t for t in told if t.isdigit() and int(t) > 100}
    return re.compile(r"(?<![\w.,/:#$-])(?<!\d[ \u00a0])(?:" + "|".join(sorted(told)) + r")(?![\w%/-]|[.,:]\d| ?(?:%|USD|EUR|SEK|m\b))") if told else None


def _spelled(numbers: set[float]) -> re.Pattern | None:
    """Any of the numbers however it is written: 345,444  345 444  345_444."""
    each = []
    for n in sorted(numbers, reverse=True):
        whole, ore = f"{n:,.2f}".split(".")
        each.append(whole.replace(",", "[ ,._\u00a0\u202f]?") + ("" if ore == "00" else f"[.,]{ore.rstrip('0')}0?"))
    return re.compile(r"(?<![\d.,_-])-?(?:" + "|".join(each) + r")(?!\d|[.,_]\d)") if each else None


def _line(line: str, prices: set[float], bare: bool = True) -> str:
    line = _PARKED.sub(r"\1NNN", line)
    line = _AMOUNT.sub(lambda m: f"NNN {m[2]}" if _is_sum(m.string, m, prices) else m[0], line)
    if _HIS.search(line):
        line = _LOTS.sub("xNN", _TIMES.sub(r"NN\2", line))
    if bare and _HIS.search(line):
        line = _BARE.sub(lambda m: m[0] if m[0][-1].isdigit() and _value(m[0]) in prices else
                         "NNN" if re.search(r"\d{3},|,\d{3}|[ \u00a0]\d{3}|-|k$", m[0]) else "NN", line)
        if re.search(r"Avanza (?:Zero|USA|Global)", line):
            line = _UNITS.sub("NNN", line)
    return line


def _counts(text: str) -> str:
    return _COUNT.sub(lambda m: "NN" + (f"{m[2]}NN" if m[2] else "") + m[4], text)


def _fields(name: str, text: str) -> str:
    """The fields the program reads: a count of 1 where one is required (a sale),
    otherwise nothing, which it knows how to call missing."""
    def put(m: re.Match) -> str:
        if m[2] == "shares" and name == MONEY[0]:
            return f"{m[1]}shares: 1               # NN, not published"
        return f"{m[1]}{m[2]}: null      # not published"
    return _FIELDS.sub(put, text)


def _told_again(text: str, prices: set[float]) -> str:
    """A count or a small amount told once with its unit comes again bare ("111
    of 444", "not 434", "555 / 55.50"), and halved ("halve (222)"): inside the
    same company's block it goes there too."""
    blocks = re.split(r"(?m)^(?=\s*- ticker:)", text)
    for i, block in enumerate(blocks):
        told = {m[k] for m in _COUNT.finditer(block) for k in (1, 3) if m[k]} | {m[4] for m in _FIELDS.finditer(block) if m[2] == "shares"}
        for line in block.splitlines():
            if _HIS.search(line):
                told |= {m[1] for m in _TIMES.finditer(line)} | {m[1] for m in _AMOUNT.finditer(line) if m[1].isdigit() and _is_sum(line, m, prices)}
        told |= {str(int(t) // 2) for t in told if t.isdigit() and int(t) >= 40 and not int(t) % 2}
        told = {t for t in told if t.isdigit() and int(t) >= 20 and float(t) not in prices}
        def bare(which: set[str]) -> re.Pattern:
            return re.compile(r"(?<![\w.,/:#$-])(?<!\d[ \u00a0])(?:" + ("|".join(sorted(which, key=len, reverse=True)) or "(?!)")
                              + r")(?![\w%/:-]|[.,]\d| ?(?:%|USD|EUR|SEK|days|dagar))")
        # a count of three figures is his wherever it stands in the block; a smaller one only on a line about him
        every, large = bare(told), bare({t for t in told if int(t) >= 100})
        blocks[i] = "\n".join((every if _HIS.search(line) or "action:" in line else large).sub("NN", line) for line in block.split("\n"))
    return "".join(blocks)


def _money(name: str, text: str, prices: set[float], counts: re.Pattern | None) -> str:
    text = _counts(_told_again(_fields(name, text), prices))
    return "\n".join(_line(counts.sub("NN", x) if counts and _HIS.search(x) else x, prices) for x in text.split("\n"))


def _is_comment(name: str, line: str) -> bool:
    return not name.endswith(".py") or line.lstrip().startswith("#")


def masked(name: str, text: str, numbers: re.Pattern | None, prices: set[float],
           counts: re.Pattern | None = None) -> str:
    """One file as it may be published. In a program only the comments are
    touched: an amount in the code itself is left for the check to stop on."""
    if name in MONEY:
        return HEAD + _money(name, text.removeprefix(HEAD), prices, counts)
    if name.startswith(COMPANIES):
        return text
    passing = any(Path(name).full_match(p) for p in PASSING)
    out = []
    for line in text.split("\n"):
        if _is_comment(name, line):
            if passing and (_HIM.search(line) or numbers and numbers.search(line)):
                line = _line(_counts(line), prices, bare=bool(re.search("avanza|E157", line, re.I)))
                line = counts.sub("NN", line) if counts else line
            line = numbers.sub("NNN", line) if numbers else line
        out.append(line)
    return "\n".join(out)


def files(dst: Path) -> list[Path]:
    return [p for p in sorted(dst.rglob("*")) if p.is_file() and p.suffix in TEXT
            and not {".git", ".venv", "data", "__pycache__", "node_modules"} & set(p.relative_to(dst).parts)]


def left(dst: Path, numbers: re.Pattern | None, prices: set[float], counts: re.Pattern | None) -> list[str]:
    """What the check still finds, as file:line. The number itself is not said."""
    out = []
    for path in files(dst):
        name = str(path.relative_to(dst))
        if name.startswith(COMPANIES):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        again = masked(name, text, numbers, prices, counts) if name in MONEY else ""
        again = (again if text.startswith(HEAD) else again.removeprefix(HEAD)).split("\n") if again else []      # line for line
        for i, line in enumerate(text.split("\n")):
            if numbers and numbers.search(line):
                out.append(f"{name}:{i + 1}: an amount that stands in the private files")
            elif again and (i >= len(again) or again[i] != line):
                out.append(f"{name}:{i + 1}: a count or an amount")
    return out


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", type=Path, required=True, help="the private copy the amounts are read from")
    ap.add_argument("--dst", type=Path, required=True, help="the public copy they are taken out of")
    ap.add_argument("--check", action="store_true", help="change nothing, only say what is left")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.src.resolve() == args.dst.resolve():
        print("--src and --dst are the same folder: this would mask the real files", file=sys.stderr)
        return 2
    prices = company_values(args.src)
    known = private_numbers(args.src, prices)
    if not known:
        print(f"no amounts read from {args.src}: nothing to mask by, so nothing is said to be clean", file=sys.stderr)
        return 2
    numbers, counts, changed = _spelled(known), private_counts(args.src), 0
    if not args.check:
        for path in files(args.dst):
            old = path.read_text(encoding="utf-8", errors="surrogateescape")
            new = masked(str(path.relative_to(args.dst)), old, numbers, prices, counts)
            if new != old:
                path.write_text(new, encoding="utf-8", errors="surrogateescape")
                changed += 1
    found = left(args.dst, numbers, prices, counts)
    print(f"amounts: {len(known)} known, {changed} files masked, {len(found)} left")
    print("\n".join(found[:40]))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
