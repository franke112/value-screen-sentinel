# EVO.ST -- struck 2026-11-17

*Struck by `vss strike` off `config/manual/EVO.ST.yaml` on the pre-registered growth view 3.00% / -2.00% / 6.00% (first strike, from the entry). Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2025
- **fv_base:** -- -> **92.94** (bear 59.94, bull 118.63)
- **FCF0:** 1,086,140,121
- **net debt:** -652,637,000 on the balance sheet of 2026-09-30
- **E140 FCF0:** mean of annual FY2023 1,049,981,000; annual FY2024 1,140,426,000; annual FY2025 1,094,687,000 = 1,095,031,333; acquisitions mean 22,103,333 NOT deducted -- valued as the deal programme (E142); + interest after tax -8,891,212 at 0.206 (SE); - minority dividends 0
- **bridge rolled (E140.1(3)):** 2025-12-31 -> 2026-09-30; year-to-date working capital 77,138,000 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt -652,637,000 on the balance sheet + deals 53,731,000 + working capital neutralised 77,138,000 = -521,768,000
- **growth (E144):** VIEW, NOT DERIVED (E144(4)): fewer than five organic years in config/history/EVO.ST.yaml; the registered view reference/growth-views/EVO.ST.md
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.959: the weakest E140 year 1,049,981,000 over the mean 1,095,031,333 (E143(4))
- **deal programme (E142):** repeat buyer, A = 22,103,333/yr; ROIIC base 113.62% -- operating profit 620,588,667 (2020-2022 mean) -> 1,273,196,333 (2023-2025 mean); organic x1.093 (3 of 3 years at the view's 3.0%); after tax 20.6%: 472,479,499 on capital added 415,859,000 = 113.62%; bear 96.82% -- operating profit 299,700,000 (2020) -> 1,257,306,000 (2025); organic x1.127 (4 of 5 years at the view's 3.0%); after tax 20.6%: 730,024,336 on capital added 754,002,000 = 96.82%
- **bear:** flow 1,086,140,121 x level 0.959 x (1 + -2.00%) = FCF0 1,020,626,467; programme 0 (+0.00/sh); deals 53,731,000 credited back 53,731,000 at ROIIC 96.82% (+0.28/sh); pension deficit after tax (E146) +776,826 (+0.00/sh) -> **59.94**
- **base:** flow 1,086,140,121 x level 1.000 x (1 + 3.00%) = FCF0 1,118,724,325; programme 0 (+0.00/sh); deals 53,731,000 credited back 53,731,000 at ROIIC 113.62% (+0.28/sh); pension deficit after tax (E146) +776,826 (+0.00/sh) -> **92.94**
- **bull:** flow 1,086,140,121 x level 1.000 x (1 + 6.00%) = FCF0 1,151,308,529; programme 0 (+0.00/sh); deals 53,731,000 credited back 53,731,000 at ROIIC 9.50% (+0.28/sh); pension deficit after tax (E146) +776,826 (+0.00/sh) -> **118.63**
- **events ledger** `reference/events/EVO.ST.yaml` dated 2026-11-17, cut at 2026-09-30: Contingent consideration still due (Big Time Gaming to 2031, Nolimit City, Arcadia) 35,866,000..53,731,000; already in the balance sheet: Live casino studio operation in Argentina (bought from a competitor leaving the market)
- **divisor:** 189,082,752
- **lease:** RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 23,885,000 is DEDUCTED -- principal 19,452,000 + lease interest 4,433,000; the lease liability 109,306,000 LEFT net debt
- **close 2026-11-16:** 873.00; g* 30.69%
- **store's newest period:** --
- **anchors:** g* 30.69%; the base case returns ~3.2% a year at today's price against r 9.5%; tangible ROIC median 115.1% over 6 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 115.1% over 6 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 11% below its running peak
  - Q3 debt: **PASS** -- net debt -0.5x FCF0 against 4.5x (stable class)
  - Q4 capital allocation: **PASS** -- ROIIC 113.6% against r 9.5%
  - Q5 understandable: **PASS** -- Evolution develops and runs live-dealer casino tables and online slots (Evolution Live, NetEnt, Red Tiger, Big Time Gaming, Nolimit City) and licenses them business-to-business to licensed online casino operators, who return because players expect its tables and games in the lobby.
- **fv at ROIIC +-5 pp (the programme is an estimate):** base ROIIC 113.6% -> 92.94; 108.6% -> 92.94; 118.6% -> 92.94
- **working capital (E154):** consumed cash in all three years -- KEPT in FCF0 (what the growth needs); the year-to-date swing neutralised (E154.1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
EVO.ST — strike 2026-11-17   (first strike: no prior record)

                                               before           after     move
fv_base                                            --           92.94         
  bear                                             --           59.94         
  bull                                             --          118.63         
MBP (E90)  tier -- -> --                           --              --         
g*                                                             30.69%         
  fv_base, deals at LOW end (E140(3))                           92.94         

WHICH LEG MOVED
  FCF0                                   -- -> 1,086,140,121                 
  net debt                               -- -> -652,637,000                  
  divisor (shares)                       -- -> 189,082,752                   
  basis                                  -- -> annual FY2025                 
  growth view                            -- -> 3.00% / -2.00% / 6.00%           E28: the view is the prior record's, unchanged by a strike
  discount rate                          -- -> 0                             
  lease treatment                        -- -> RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 23,885,000 is DEDUCTED --        

WHAT THE TWO SIDES STAND ON
  basis window end        -- -> 2025-12-31
  settled close           -- -> 2026-11-16  (873.00)
  store's newest period, today: --
```

Record: `reference/run-records/EVO.ST-2026-11-17.json`
