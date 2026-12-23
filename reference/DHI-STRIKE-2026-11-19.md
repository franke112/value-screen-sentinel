# DHI -- struck 2026-11-19

*Struck by `vss strike` off `config/manual/DHI.yaml` on the growth DERIVED from the issuer's history (E144) 3.54% / -2.33% / 4.00%, carried from DHI-2026-11-08-e166.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2026
- **fv_base:** 174.93 -> **153.65** (bear 55.94, bull 160.62)
- **FCF0:** 2,932,583,333
- **net debt:** 3,993,500,000 on the balance sheet of 2026-09-30
- **E140 FCF0:** mean of annual FY2024 1,906,400,000; annual FY2025 3,152,500,000; annual FY2026 3,212,800,000 = 2,757,233,333; acquisitions mean 72,533,333 NOT deducted -- valued as the deal programme (E142); + interest after tax 175,350,000 at 0.25 (US); - minority dividends 0
- **bridge (E140(3), deals at the HIGH end):** net debt 3,993,500,000 on the balance sheet + deals 0 + working capital neutralised 0 = 3,993,500,000
- **growth (E144):** E144: organic 10.04%/yr over 8 years, last five 3.54% (2017-2026, 8 of them PROXY from deal-free years); owner earnings per share 29.51%/yr; cap 4%; worst 3-year -2.33%, best 5-year 18.20%
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.691: the weakest E140 year 1,906,400,000 over the mean 2,757,233,333 (E143(4))
- **deal programme (E142):** repeat buyer, A = 72,533,333/yr; ROIIC base 7.95% -- operating profit 1,671,866,667 (2016-2018 mean) -> 4,976,933,333 (2024-2026 mean); organic x2.061 (2 of 8 years at the view's 3.5%); after tax 25.0%: 1,148,105,703 on capital added 14,436,866,667 = 7.95%; bear 0.00% -- operating profit 5,356,300,000 (2021) -> 3,906,200,000 (2026); organic x1.190; after tax 25.0%: -1,849,705,393 on capital added 9,373,000,000 = -19.73%
- **bear:** flow 2,932,583,333 x level 0.691 x (1 + -2.33%) = FCF0 1,980,483,539; programme -408,036,286 (-1.43/sh); deals 0 credited back 0 at ROIIC 0.00% (+0.00/sh) -> **55.94**
- **base:** flow 2,932,583,333 x level 1.000 x (1 + 3.54%) = FCF0 3,036,260,263; programme -87,949,446 (-0.31/sh); deals 0 credited back 0 at ROIIC 7.95% (+0.00/sh) -> **153.65**
- **bull:** flow 2,932,583,333 x level 1.000 x (1 + 4.00%) = FCF0 3,049,886,667; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh) -> **160.62**
- **events ledger** `reference/events/DHI.yaml` dated 2026-11-19, cut at 2026-09-30: no deal in the bridge; already in the balance sheet: SK Builders (homebuilding operations, Greenville SC); Clearview Homes (homebuilding operations, Detroit MI)
- **divisor:** 285,800,000
- **lease:** RENT IS AN OPERATING COST (E117): the operating cash flow bears the operating lease payments (ASC 842-20-45-5(a)) and NOTHING is added back; the lease liability 68,100,000 LEFT net debt; finance leases stay in net debt
- **close 2026-11-18:** 144.39; g* 2.86%
- **store's newest period:** --
- **anchors:** g* 2.86%; the base case returns ~9.9% a year at today's price against r 9.5%; tangible ROIC median 21.9% over 10 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 21.9% over 10 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 49% below its running peak
  - Q3 debt: **PASS** -- net debt 1.3x FCF0 against 3.0x
  - Q4 capital allocation: **FAIL** -- ROIIC 8.0% against r 9.5%
  - Q5 understandable: **PASS** -- D.R. Horton builds and sells homes across the US, mostly entry-level, and develops lots (Forestar, 62% owned), with mortgage, title and rental operations.
- **fv at ROIIC +-5 pp (the programme is an estimate):** base ROIIC 8.0% -> 153.65; 3.0% -> 152.66; 13.0% -> 153.96
- **working capital (E154):** consumed cash in all three years -- KEPT in FCF0 (what the growth needs); the year-to-date swing neutralised (E154.1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
DHI — strike 2026-11-19   against DHI-2026-11-08-e166.json

                                  before           after     move
fv_base                           174.93          153.65   -12.2%
  bear                             59.19           55.94    -5.5%
  bull                            174.93          160.62    -8.2%
MBP (E90)  tier -- -> --              --              --         
g*                                                 2.86%         

WHICH LEG MOVED
  FCF0                        3,190,250,000 -> 2,932,583,333            -8.1%
  net debt                    5,033,900,000 -> 3,993,500,000           -20.7%
  divisor (shares)              283,000,000 -> 285,800,000              +1.0%
  basis                       annual FY2025 -> annual FY2026                 
  growth view         4.00% / 0.76% / 4.00% -> 3.54% / -2.33% / 4.00%           E144: derived from the issuer's history
  unchanged: discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2025-09-30 -> 2026-09-30
  settled close           2026-10-27 -> 2026-11-18  (144.39)
  store's newest period, today: --
```

Record: `reference/run-records/DHI-2026-11-19.json`
