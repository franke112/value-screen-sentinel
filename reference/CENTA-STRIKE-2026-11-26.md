# CENTA -- struck 2026-11-26

*Struck by `vss strike` off `config/manual/CENTA.yaml` on the pre-registered growth view 2.00% / -1.00% / 3.50%, carried from CENTA-2026-11-08-b8.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2026
- **fv_base:** 42.24 -> **46.02** (bear 23.26, bull 61.22)
- **FCF0:** 238,715,750
- **net debt:** 101,285,000 on the balance sheet of 2026-09-26
- **E140 FCF0:** mean of annual FY2024 187,542,000; annual FY2025 219,406,000; annual FY2026 246,896,000 = 217,948,000; acquisitions mean 40,421,333 NOT deducted -- valued as the deal programme (E142); + interest after tax 21,906,750 at 0.25 (US); - minority dividends 1,139,000
- **bridge (E140(3), deals at the HIGH end):** net debt 101,285,000 on the balance sheet + deals 709,000,000 + working capital neutralised 0 = 810,285,000
- **growth (E144):** VIEW, NOT DERIVED (E144(4)): fewer than five organic years in config/history/CENTA.yaml; the registered view reference/growth-views/CENTA.md
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.860: the weakest E140 year 187,542,000 over the mean 217,948,000 (E143(4))
- **deal programme (E142):** repeat buyer, A = 40,421,333/yr; ROIIC base 4.85% -- operating profit 125,635,000 (2015-2017 mean) -> 215,358,333 (2023-2025 mean); organic x1.139 (7 of 8 years at the view's 2.0%); after tax 25.0%: 54,205,982 on acquisitions 1,116,964,000 = 4.85%; bear 1.89% -- operating profit 152,068,000 (2019) -> 185,387,000 (2024); organic x1.073 (4 of 5 years at the view's 2.0%); after tax 25.0%: 16,641,193 on acquisitions 880,679,000 = 1.89%
- **bear:** flow 238,715,750 x level 0.860 x (1 + -1.00%) = FCF0 203,358,310; programme -193,892,979 (-3.13/sh); deals 709,000,000 credited back 141,022,839 at ROIIC 1.89% (+2.28/sh) -> **23.26**
- **base:** flow 238,715,750 x level 1.000 x (1 + 2.00%) = FCF0 243,490,065; programme -136,636,249 (-2.20/sh); deals 709,000,000 credited back 362,185,177 at ROIIC 4.85% (+5.84/sh) -> **46.02**
- **bull:** flow 238,715,750 x level 1.000 x (1 + 3.50%) = FCF0 247,070,801; programme 0 (+0.00/sh); deals 709,000,000 credited back 709,000,000 at ROIIC 9.50% (+11.44/sh) -> **61.22**
- **events ledger** `reference/events/CENTA.yaml` dated 2026-11-26, cut at 2026-09-26: TRIXIE 80% (EUR 340m cash + earn-out max EUR 60m on 2026 performance + put/call on the Continuing Shareholders' ~20% after 3+ years, put price NOT stated, session estimate pro rata EUR 100m = EUR 500m at 1.16) 580,000,000..580,000,000; Burpee (W. Atlee Burpee Company), approximately $129m in cash 129,000,000..129,000,000; already in the balance sheet: Champion USA (acquired); Pet Distribution contributed to Phillips partnership (cash 31m + note 5m received; 20% stake 26.1m kept)
- **divisor:** 61,971,000
- **lease:** RENT IS AN OPERATING COST (E117): the operating cash flow bears the operating lease payments (ASC 842-20-45-5(a)) and NOTHING is added back; the lease liability 204,300,000 LEFT net debt; finance leases stay in net debt
- **close 2026-11-25:** 32.52; g* -1.45%
- **store's newest period:** --
- **anchors:** g* -1.45%; the base case returns ~11.5% a year at today's price against r 9.5%; tangible ROIC median 12.6% over 11 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **FAIL** -- median 12.6% over 11 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in [2022] (repaired within three years, E148); operating profit at most 29% below its running peak
  - Q3 debt: **FAIL** -- net debt 3.3x FCF0 against 3.0x
  - Q4 capital allocation: **FAIL** -- ROIIC 4.9% against r 9.5%
  - Q5 understandable: **PASS** -- Central Garden & Pet sells branded pet supplies and lawn and garden consumables to retailers and consumers; consumables and trusted brands drive repeat purchases.
- **fv at ROIIC +-5 pp (the programme is an estimate):** base ROIIC 4.9% -> 46.02; -0.1% -> 37.87; 9.9% -> 53.82
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
CENTA — strike 2026-11-26   against CENTA-2026-11-08-b8.json

                                               before           after     move
fv_base                                         42.24           46.02    +8.9%
  bear                                          23.62           23.26    -1.5%
  bull                                          54.70           61.22   +11.9%
MBP (E90)  tier -- -> --                           --              --         
g*                                                             -1.45%         
  fv_base, deals at LOW end (E140(3))                           46.02         

WHICH LEG MOVED
  FCF0                          216,612,667 -> 238,715,750             +10.2%
  net debt                      196,348,000 -> 101,285,000             -48.4%
  divisor (shares)               61,947,000 -> 61,971,000               +0.0%
  basis                       annual FY2025 -> annual FY2026                 
  unchanged: growth view, discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2025-09-27 -> 2026-09-26
  settled close           2026-10-26 -> 2026-11-25  (32.52)
  store's newest period, today: --
```

Record: `reference/run-records/CENTA-2026-11-26.json`
