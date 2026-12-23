"""The owner's amounts out of the public copy (2026-12-23). Every count and sum here is made up."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import mask_amounts as M  # noqa: E402

QUEUE = """portfolio_sek: 345444
names:
- ticker: AAA.ST
  status: HELD
  base: 1032.95
  sell_at:
  - price: 150
    action: halve (222 of 444) -- then the rest (222)
  shares: 444
  override:
    accounting: 444 aktier = 55 411 SEK = 16,0 % av 345 444; enligt E157 166 aktier; 278 (34 694 SEK)
"""
WATCHLIST = """tickers:
  # parked from old schema: value_sek 22123 | last_seen_price 482.34
  - ticker: AAA.ST
    fv_base: 158.74
    fv_bull: 1318.48
    status: HELD         # 444 SHARES HELD, GAV 117.75 SEK incl. courtage, 52,281.12 SEK in two buys. EARLIER: 434 SHARES HELD
    notes: |
      2026-11-08 BUYS BOOKED (source: Avanza transaktioner): 2026-10-28 33 at 112.20 (-3,702.60); 401 at 116.60 (-587.34). Sum 444
      shares, not 434. The blended entry covers the 434 only. MBP 103.18 SEK against 112.40.
      base 92.94 EUR (1,032.95 SEK), bull 118.63 (1,318.48 SEK) against 873.00 SEK.
      Revenue 5,664m against 5,415m; 28,024,000 diluted shares; net debt 1,050 SEK m.
    sales:
      - date: 2026-11-06
        price: 124.8
        shares: 278
        proceeds_sek: 34694.4   # booked from Avanza
"""


@pytest.fixture
def copies(tmp_path):
    for side in ("src", "dst"):
        for name, text in ((M.MONEY[0], WATCHLIST), (M.MONEY[1], QUEUE),
                           ("config/manual/BBB.yaml", "value: 345444\n"),
                           ("reference/NOTE.md", "Du äger 444 aktier.\nThe company sold 444 shares at auction, revenue 5,664 SEK m.\n"
                                                 "= 345,444 SEK, the whole of it\n")):
            (tmp_path / side / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / side / name).write_text(text)
    return tmp_path / "src", tmp_path / "dst"


def run(src, dst, *more):
    return M.main(["--src", str(src), "--dst", str(dst), *more])


def test_counts_and_amounts_go_and_prices_values_and_company_figures_stay(copies, capsys):
    src, dst = copies
    assert run(src, dst) == 0
    text = (dst / M.MONEY[0]).read_text() + (dst / M.MONEY[1]).read_text()
    for his in ("444", "434", "222", "401", "278", "166", "345", "55 411", "34694", "34 694", "52,281", "3,702", "587.34", "22123"):
        assert his not in text, his
    for stays in ("fv_base: 158.74", "base: 1032.95", "(1,032.95 SEK)", "(1,318.48 SEK)", "873.00 SEK", "GAV 117.75 SEK", "at 112.20",
                  "MBP 103.18 SEK against 112.40", "5,664m against 5,415m", "28,024,000 diluted shares", "1,050 SEK m", "16,0 %", "price: 150"):
        assert stays in text, stays
    note = (dst / "reference/NOTE.md").read_text().splitlines()
    assert note[0] == "Du äger NN aktier." and "5,664 SEK m" in note[1] and note[2] == "= NNN SEK, the whole of it"
    assert (dst / "config/manual/BBB.yaml").read_text() == "value: 345444\n"          # a company's figure, by chance the same
    assert "345" not in capsys.readouterr().out
    assert (src / M.MONEY[1]).read_text() == QUEUE                                     # the real files are only read


def test_the_program_reads_the_masked_files_and_calls_the_size_missing(copies):
    import yaml

    from vss.queue import portfolio_sek
    src, dst = copies
    run(src, dst)
    assert portfolio_sek(dst / M.MONEY[1]) is None
    sale = yaml.safe_load((dst / M.MONEY[0]).read_text())["tickers"][0]["sales"][0]
    assert sale["shares"] == 1 and sale["proceeds_sek"] is None and sale["price"] == 124.8


def test_a_second_run_changes_nothing(copies, capsys):
    src, dst = copies
    run(src, dst)
    once = {p: p.read_text() for p in M.files(dst)}
    assert run(src, dst) == 0 and {p: p.read_text() for p in M.files(dst)} == once
    assert " 0 files masked, 0 left" in capsys.readouterr().out.splitlines()[-2]


def test_an_amount_the_words_did_not_catch_stops_it_and_is_not_repeated(copies, capsys):
    src, dst = copies
    code = dst / "vss/thing.py"
    code.parent.mkdir()
    code.write_text("SIZE = 345_444\n# it was 345,444\n")
    assert run(src, dst) == 1
    out = capsys.readouterr().out
    assert "vss/thing.py:1" in out and "345" not in out
    assert code.read_text() == "SIZE = 345_444\n# it was NNN\n"          # a program is never rewritten into one that does not run


def test_check_alone_changes_nothing_and_finds_what_is_there(copies, capsys):
    src, dst = copies
    before = {p: p.read_text() for p in M.files(dst)}
    assert run(src, dst, "--check") == 1
    assert {p: p.read_text() for p in M.files(dst)} == before
    out = capsys.readouterr().out
    assert "reference/NOTE.md:3" in out
    said = [int(x.split(":")[1]) for x in out.splitlines() if x.startswith(M.MONEY[1])]
    assert said == [1, 8, 9, 11]             # the lines that hold one, and no other


def test_it_refuses_the_real_folder_and_a_source_without_amounts(copies, tmp_path, capsys):
    src, dst = copies
    assert run(src, src) == 2 and (src / M.MONEY[1]).read_text() == QUEUE
    assert run(tmp_path / "empty", dst) == 2 and (dst / M.MONEY[1]).read_text() == QUEUE
    assert "nothing is said to be clean" in capsys.readouterr().err
