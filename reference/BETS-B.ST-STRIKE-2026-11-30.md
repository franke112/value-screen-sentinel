# BETS-B.ST -- struck 2026-11-30

*Struck by `vss strike` off `config/manual/BETS-B.ST.yaml` on the pre-registered growth view -3.00% / -9.00% / 1.50% (first strike, from the entry). Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2025
- **fv_base:** -- -> **12.48** (bear 6.12, bull 18.05)
- **FCF0:** 181
- **net debt:** -62 on the balance sheet of 2026-09-30
- **E140 FCF0:** mean of annual FY2023 182; annual FY2024 215; annual FY2025 141 = 179; acquisitions mean 49 NOT deducted -- valued as the deal programme (E142); + interest after tax 10 at 0.206 (SE); - minority dividends 7
- **bridge rolled (E140.1(3)):** 2025-12-31 -> 2026-09-30; year-to-date working capital 42 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt -62 on the balance sheet + deals 8 + working capital neutralised 42 = -12
- **growth (E144):** VIEW, NOT DERIVED (E144(4)): fewer than five organic years in config/history/BETS-B.ST.yaml; the registered view reference/growth-views/BETS-B.ST.md
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.786: the weakest E140 year 141 over the mean 179 (E143(4))
- **deal programme (E142):** repeat buyer, A = 49/yr; ROIIC base 68.14% -- operating profit 117,600,000 (2021) -> 253,100,000 (2025); organic x0.885 (4 of 4 years at the view's -3.0%); after tax 20.6%: 118,297,715 on acquisitions 173,600,000 = 68.14%; bear 68.14% -- operating profit 117,600,000 (2021) -> 253,100,000 (2025); organic x0.885 (4 of 4 years at the view's -3.0%); after tax 20.6%: 118,297,715 on acquisitions 173,600,000 = 68.14%
- **bear:** flow 181 x level 0.786 x (1 + -9.00%) = FCF0 130; programme 0 (+0.00/sh); deals 8 credited back 8 at ROIIC 68.14% (+0.06/sh) -> **6.12**
- **base:** flow 181 x level 1.000 x (1 + -3.00%) = FCF0 176; programme 0 (+0.00/sh); deals 8 credited back 8 at ROIIC 68.14% (+0.06/sh) -> **12.48**
- **bull:** flow 181 x level 1.000 x (1 + 1.50%) = FCF0 184; programme 0 (+0.00/sh); deals 8 credited back 8 at ROIIC 9.50% (+0.06/sh) -> **18.05**
- **events ledger** `reference/events/BETS-B.ST.yaml` dated 2026-11-30, cut at 2026-09-30: Rhino Entertainment, purchase price still owed 8..8; already in the balance sheet: Rhino Entertainment Group (Ontario/Canada B2C, front-end and middleware technology)
- **divisor:** 139,656,744
- **lease:** RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 9 is DEDUCTED -- principal 8 + lease interest 1; the lease liability 28 LEFT net debt
- **close 2026-11-27:** 97.35; g* 21.85%
- **store's newest period:** --
- **anchors:** g* 21.85%; the base case returns ~3.3% a year at today's price against r 9.5%; tangible ROIC median 21.1% over 2 years (no goodwill row: on all invested capital) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 21.1% over 2 years (no goodwill row: on all invested capital) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 1% below its running peak
  - Q3 debt: **PASS** -- net debt -0.1x FCF0 against 4.5x (stable class)
  - Q4 capital allocation: **PASS** -- ROIIC 68.1% against r 9.5%
  - Q5 understandable: **PASS** -- Betsson runs online casino and sports betting sites under its own brands (Betsson, Betsafe, NordicBet and local brands) on its own platform and sportsbook, licensed in 24 countries, and licenses that platform B2B to other operators; players return for the brands, the sportsbook and the casino lobby, and partners for the technology.
- **fv at ROIIC +-5 pp (the programme is an estimate):** base ROIIC 68.1% -> 12.48; 63.1% -> 12.48; 73.1% -> 12.48
- **working capital (E154):** consumed cash in all three years -- KEPT in FCF0 (what the growth needs); the year-to-date swing neutralised (E154.1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
BETS-B.ST — strike 2026-11-30   (first strike: no prior record)

                                               before           after     move
fv_base                                            --           12.48         
  bear                                             --            6.12         
  bull                                             --           18.05         
MBP (E90)  tier -- -> --                           --              --         
g*                                                             21.85%         
  fv_base, deals at LOW end (E140(3))                           12.48         

WHICH LEG MOVED
  FCF0                                   -- -> 181,137,733                   
  net debt                               -- -> -62                           
  divisor (shares)                       -- -> 139,656,744                   
  basis                                  -- -> annual FY2025                 
  growth view                            -- -> -3.00% / -9.00% / 1.50%           E28: the view is the prior record's, unchanged by a strike
  discount rate                          -- -> 0                             
  lease treatment                        -- -> RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 9 is DEDUCTED -- principa        

WHAT THE TWO SIDES STAND ON
  basis window end        -- -> 2025-12-31
  settled close           -- -> 2026-11-27  (97.35)
  store's newest period, today: --
```

Record: `reference/run-records/BETS-B.ST-2026-11-30.json`
