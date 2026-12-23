# AUTO.L -- struck 2026-12-21

*Struck by `vss strike` off `config/manual/AUTO.L.yaml` on the pre-registered growth view 3.00% / 0.00% / 6.00%, carried from AUTO.L-2026-11-07-e154.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** 2026-FY
- **fv_base:** 4.94 -> **5.14** (bear 3.74, bull 6.73)
- **FCF0:** 282
- **net debt:** 319 on the balance sheet of 2026-09-30
- **E140 FCF0:** mean of annual FY2024 274; annual FY2025 288; 2026-FY 284 = 282; acquisitions mean 0 NOT deducted -- valued as the deal programme (E142); + interest after tax 0 at 0.25 (GB); - minority dividends 0
- **bridge rolled (E140.1(3)):** 2026-03-31 -> 2026-09-30; year-to-date working capital 2 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt 319 on the balance sheet + deals 0 + working capital neutralised 2 = 321
- **growth (E144):** VIEW, NOT DERIVED (E144(4)): fewer than five organic years in config/history/AUTO.L.yaml; the registered view reference/growth-views/AUTO.L.md
- **cycle and level (E143):** CYCLICAL (revenue fell -29% in a year): owner-earnings margin median 52.8%, last three 49.0%, lowest 47.0% -> base level x1.000, bear x0.958
- **deal programme (E142):** not a repeat buyer: no programme
- **bear:** flow 282 x level 0.958 x (1 + 0.00%) = FCF0 270; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 107.05% (+0.00/sh) -> **3.74**
- **base:** flow 282 x level 1.000 x (1 + 3.00%) = FCF0 291; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 53.22% (+0.00/sh) -> **5.14**
- **bull:** flow 282 x level 1.000 x (1 + 6.00%) = FCF0 299; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh) -> **6.73**
- **events ledger** `reference/events/AUTO.L.yaml` dated 2026-12-21, cut at 2026-09-30: no deal in the bridge
- **divisor:** 795,734
- **lease:** RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 2 is DEDUCTED -- principal 2 + lease interest 0; the lease liability 43 LEFT net debt
- **MBP (E90, tier 3):** 3.21 -> 3.34
- **close 2026-12-21:** 5.81; g* 4.35%
- **store's newest period:** 2026-03-31
- **anchors:** g* 4.35%; the base case returns ~8.8% a year at today's price against r 9.5%; tangible ROIC median 48.7% over 6 years (no goodwill row: on all invested capital) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 48.7% over 6 years (no goodwill row: on all invested capital) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 38% below its running peak
  - Q3 debt: **PASS** -- net debt 1.1x FCF0 against 3.0x
  - Q4 capital allocation: **PASS** -- not a repeat buyer
  - Q5 understandable: **PASS** -- Auto Trader runs the UK's largest automotive marketplace, earning mostly subscription revenue from car retailers and manufacturers.
- **working capital (E154):** consumed cash in all three years -- KEPT in FCF0 (what the growth needs); the year-to-date swing neutralised (E154.1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
AUTO.L — strike 2026-12-21   against AUTO.L-2026-11-07-e154.json

                                before           after     move
fv_base                           4.94            5.14    +4.0%
  bear                            3.64            3.74    +2.5%
  bull                            6.41            6.73    +5.0%
MBP (E90)  tier 3 -> 3            3.21            3.34    +4.0%
g*                                               4.35%         

WHICH LEG MOVED
  net debt                              149 -> 319                    +114.0%
  divisor (shares)                  862,666 -> 795,734                  -7.8%
  unchanged: FCF0, basis, growth view, discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2026-03-31 -> 2026-03-31
  settled close           2026-10-26 -> 2026-12-21  (5.81)
  store's newest period, today: 2026-03-31
```

Record: `reference/run-records/AUTO.L-2026-12-21.json`
