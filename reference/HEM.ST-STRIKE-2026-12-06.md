# HEM.ST -- struck 2026-12-06

*Struck by `vss strike` off `config/manual/HEM.ST.yaml` on the pre-registered growth view -2.00% / -9.00% / 3.40% (first strike, from the entry). Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2025
- **fv_base:** -- -> **46.85** (bear 14.25, bull 78.71)
- **FCF0:** 492
- **net debt:** 704 on the balance sheet of 2026-09-30
- **E140 FCF0:** mean of annual FY2023 347; annual FY2024 530; annual FY2025 554 = 477; acquisitions mean 0 NOT deducted -- valued as the deal programme (E142); + interest after tax 15 at 0.206 (SE); - minority dividends 0
- **bridge rolled (E140.1(3)):** 2025-12-31 -> 2026-09-30; year-to-date working capital 51 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt 704 on the balance sheet + deals 37 + working capital neutralised 51 = 792
- **growth (E144):** VIEW, NOT DERIVED (E144(4)): fewer than five organic years in config/history/HEM.ST.yaml; the registered view reference/growth-views/HEM.ST.md
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.727: the weakest E140 year 347 over the mean 477 (E143(4))
- **deal programme (E142):** not a repeat buyer: no programme
- **bear:** flow 492 x level 0.727 x (1 + -9.00%) = FCF0 325; programme 0 (+0.00/sh); deals 37 credited back 0 at ROIIC -- (+0.00/sh) -> **14.25**
- **base:** flow 492 x level 1.000 x (1 + -2.00%) = FCF0 482; programme 0 (+0.00/sh); deals 37 credited back 0 at ROIIC -- (+0.00/sh) -> **46.85**
- **bull:** flow 492 x level 1.000 x (1 + 3.40%) = FCF0 509; programme 0 (+0.00/sh); deals 37 credited back 37 at ROIIC 9.50% (+0.40/sh) -> **78.71**
- **events ledger** `reference/events/HEM.ST.yaml` dated 2026-12-06, cut at 2026-09-30: Restructuring charges announced 2026-09-29 (not a deal; a known cash cost after the basis) 30..37
- **divisor:** 91,600,173
- **lease:** RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 14 is DEDUCTED -- principal 12 + lease interest 1; the lease liability 13 LEFT net debt
- **close 2026-12-04:** 50.00; g* -1.33%
- **store's newest period:** --
- **anchors:** g* -1.33%; the base case returns ~9.1% a year at today's price against r 9.5%; tangible ROIC median 59.5% over 4 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 59.5% over 4 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 0% below its running peak
  - Q3 debt: **PASS** -- net debt 1.6x FCF0 against 4.5x (stable class)
  - Q4 capital allocation: **PASS** -- not a repeat buyer
  - Q5 understandable: **PASS** -- Hemnet runs Sweden's dominant property-listing site: sellers, through their agents, pay per listing for exposure to the largest audience of buyers, and the audience comes because nearly every home for sale is there.
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
HEM.ST — strike 2026-12-06   (first strike: no prior record)

                                               before           after     move
fv_base                                            --           46.85         
  bear                                             --           14.25         
  bull                                             --           78.71         
MBP (E90)  tier -- -> --                           --              --         
g*                                                             -1.33%         
  fv_base, deals at LOW end (E140(3))                           46.93         

WHICH LEG MOVED
  FCF0                                   -- -> 492,232,067                   
  net debt                               -- -> 704                           
  divisor (shares)                       -- -> 91,600,173                    
  basis                                  -- -> annual FY2025                 
  growth view                            -- -> -2.00% / -9.00% / 3.40%           E28: the view is the prior record's, unchanged by a strike
  discount rate                          -- -> 0                             
  lease treatment                        -- -> RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 14 is DEDUCTED -- princip        

WHAT THE TWO SIDES STAND ON
  basis window end        -- -> 2025-12-31
  settled close           -- -> 2026-12-04  (50.00)
  store's newest period, today: --
```

Record: `reference/run-records/HEM.ST-2026-12-06.json`
