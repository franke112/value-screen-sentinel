# PNDORA.CO -- struck 2026-10-27

*Struck by `vss strike` off `config/manual/PNDORA.CO.yaml` on the growth DERIVED from the issuer's history (E144) 4.00% / -3.00% / 4.00%, carried from PNDORA.CO-2026-10-27-check.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** TTM 2025-Q3+2025-Q4+2026-Q1+2026-Q2
- **fv_base:** 903.81 -> **903.81** (bear 222.68, bull 933.93)
- **FCF0:** 4,742
- **net debt:** 9,764 on the balance sheet of 2026-06-30
- **E140 FCF0:** mean of annual FY2023 3,694; annual FY2024 4,421; annual FY2025 4,095 = 4,070; acquisitions mean 305 NOT deducted -- valued as the deal programme (E142); + interest after tax 672 at 0.22 (DK); - minority dividends 0
- **bridge rolled (E140.1(3)):** 2025-12-31 -> 2026-06-30; year-to-date working capital -1,133 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt 9,764 on the balance sheet + deals 0 + working capital neutralised -1,133 = 8,631
- **growth (E144):** E144: organic 4.73%/yr over 9 years, last five 11.23% (2017-2025); owner earnings per share not derivable; cap 4%; worst 3-year -7.07%, best 5-year 11.23%
- **cycle and level (E143):** CYCLICAL (revenue fell -13% in a year; operating margin fell from 36.5% to 14.1%): owner-earnings margin median 23.4%, last three 19.5%, lowest 11.9% -> base level x1.000, bear x0.608
- **deal programme (E142):** repeat buyer, A = 305/yr; ROIIC base -22.01% -- operating profit 7,206,333,333 (2016-2018 mean) -> 7,598,666,667 (2023-2025 mean); organic x1.289; after tax 22.0%: -1,317,465,445 on capital added 5,986,666,667 = -22.01%; bear 0.00% -- operating profit 7,404,000,000 (2016) -> 5,839,000,000 (2021); organic x1.096; after tax 22.0%: -1,772,509,755 on capital added 642,000,000 = -276.09%
- **bear:** flow 4,742 x level 0.608 x (1 + -3.00%) = FCF0 2,798; programme -1,664 (-21.56/sh); deals 0 credited back 0 at ROIIC 0.00% (+0.00/sh); pension deficit after tax (E146) +41 (+0.53/sh) -> **222.68**
- **base:** flow 4,742 x level 1.000 x (1 + 4.00%) = FCF0 4,931; programme -2,325 (-30.12/sh); deals 0 credited back 0 at ROIIC -22.01% (+0.00/sh); pension deficit after tax (E146) +41 (+0.53/sh) -> **903.81**
- **bull:** flow 4,742 x level 1.000 x (1 + 4.00%) = FCF0 4,931; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh); pension deficit after tax (E146) +41 (+0.53/sh) -> **933.93**
- **events ledger** `tests/fixtures/strikes/events/PNDORA.CO.yaml` dated 2026-10-27, cut at 2026-06-30: no deal in the bridge
- **divisor:** 77,189,151
- **lease:** RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 1,764 is DEDUCTED -- principal 1,333 + lease interest 431; the lease liability 6,291 LEFT net debt
- **close 2026-12-22:** 100.00; g* -15.22%
- **store's newest period:** 2026-06-30
- **anchors:** g* -15.22%; the base case returns ~33.5% a year at today's price against r 9.5%; tangible ROIC median 37.7% over 10 years (no goodwill row: on all invested capital) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 37.7% over 10 years (no goodwill row: on all invested capital) against 15%
  - Q2 stability: **FAIL** -- owner earnings negative in no year; operating profit at most 66% below its running peak, not regained within three years after [2019, 2020]
  - Q3 debt: **PASS** -- net debt 1.8x FCF0 against 3.0x
  - Q4 capital allocation: **FAIL** -- ROIIC -22.0% against r 9.5%
  - Q5 understandable: **PASS** -- Pandora designs, makes and sells jewellery, sold mainly through its own and partner stores worldwide.
- **fv at ROIIC +-5 pp (the programme is an estimate):** base ROIIC -22.0% -> 903.81; -27.0% -> 903.81; -17.0% -> 903.81
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics the sort on fv/price DID NOT HOLD on 2010-2021 once the deals were read (ATTEMPTS #30) and was NOT CONFIRMED on 2022-23. Size accordingly.

```
PNDORA.CO — strike 2026-10-27   against PNDORA.CO-2026-10-27-check.json

                                 before           after     move
fv_base                          903.81          903.81    +0.0%
  bear                           222.68          222.68    +0.0%
  bull                           933.93          933.93    +0.0%
MBP (E90)  tier 2 -> --          677.86              --         
g*                                              -15.22%         

WHICH LEG MOVED
  unchanged: FCF0, net debt, divisor (shares), basis, growth view, discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2026-06-30 -> 2026-06-30
  settled close           2026-10-26 -> 2026-12-22  (100.00)
  store's newest period, today: 2026-06-30
```

Record: `reference/run-records/PNDORA.CO-frozen.json`
