# CMCSA -- struck 2026-11-16

*Struck by `vss strike` off `config/manual/CMCSA.yaml` on the pre-registered growth view 0.00% / -3.00% / 2.00% (first strike, from the entry). Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2025
- **fv_base:** -- -> **30.91** (bear 7.24, bull 40.55)
- **FCF0:** 15,548,083,333
- **net debt:** 79,770,000,000 on the balance sheet of 2026-09-30
- **E140 FCF0:** mean of annual FY2023 10,452,000,000; annual FY2024 16,488,000,000; annual FY2025 16,108,000,000 = 14,349,333,333; acquisitions mean 475,000,000 NOT deducted -- valued as the deal programme (E142); + interest after tax 3,306,750,000 at 0.25 (US); - minority dividends 0; + deals' filed FCF -2,108,000,000 (of it -2,108,000,000 from deals closed after the fiscal year-end, in the balance sheet but not in the years' flows, E140.2)
- **bridge rolled (E140.1(3)):** 2025-12-31 -> 2026-09-30; year-to-date working capital -388,000,000 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt 79,770,000,000 on the balance sheet + deals 0 + working capital neutralised -388,000,000 = 79,382,000,000
- **growth (E144):** VIEW, NOT DERIVED (E144(4)): fewer than five organic years in config/history/CMCSA.yaml; the registered view reference/growth-views/CMCSA.md
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.728: the weakest E140 year 10,452,000,000 over the mean 14,349,333,333 (E143(4))
- **deal programme (E142):** repeat buyer, A = 475,000,000/yr; ROIIC base 11.03% -- operating profit 16,949,000,000 (2015-2017 mean) -> 22,427,666,667 (2023-2025 mean); organic x0.969 (5 of 8 years at the view's 0.0%); after tax 25.0%: 4,507,234,179 on acquisitions 40,859,000,000 = 11.03%; bear 0.00% -- operating profit 18,018,000,000 (2017) -> 14,041,000,000 (2022); organic x0.951 (4 of 5 years at the view's 0.0%); after tax 25.0%: -2,315,646,376 on acquisitions 40,208,000,000 = -5.76%
- **bear:** flow 15,548,083,333 x level 0.728 x (1 + -3.00%) = FCF0 10,985,410,007; programme -2,589,189,797 (-0.73/sh); deals 0 credited back 0 at ROIIC 0.00% (+0.00/sh) -> **7.24**
- **base:** flow 15,548,083,333 x level 1.000 x (1 + 0.00%) = FCF0 15,548,083,333; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 11.03% (+0.00/sh) -> **30.91**
- **bull:** flow 15,548,083,333 x level 1.000 x (1 + 2.00%) = FCF0 15,859,045,000; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh) -> **40.55**
- **events ledger** `reference/events/CMCSA.yaml` dated 2026-11-16, cut at 2026-09-30: NBCUniversal and Sky spin-off (proposed) 0..0; already in the balance sheet: Versant Media Group spin-off (cable networks, Fandango, Rotten Tomatoes, GolfNow, SportsEngine)
- **divisor:** 3,562,000,000
- **lease:** RENT IS AN OPERATING COST (E117): the operating cash flow bears the operating lease payments (ASC 842-20-45-5(a)) and NOTHING is added back; the lease liability 6,097,000,000 LEFT net debt; finance leases stay in net debt
- **close 2026-11-13:** 25.16; g* -1.38%
- **store's newest period:** --
- **anchors:** g* -1.38%; the base case returns ~10.4% a year at today's price against r 9.5%; tangible ROIC median 70.1% over 11 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 70.1% over 11 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 34% below its running peak
  - Q3 debt: **FAIL** -- net debt 5.1x FCF0 against 3.0x
  - Q4 capital allocation: **PASS** -- ROIIC 11.0% against r 9.5%
  - Q5 understandable: **PASS** -- Comcast sells broadband, wireless and video to US homes and businesses (Xfinity, Comcast Business) and in Europe (Sky), and owns NBCUniversal (NBC, Peacock, Universal studios and theme parks); Versant's cable networks were spun off on 2026-01-02, and NBCUniversal and Sky are to be spun off in about a year.
- **fv at ROIIC +-5 pp (the programme is an estimate):** base ROIIC 11.0% -> 30.91; 6.0% -> 30.61; 16.0% -> 30.91
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
CMCSA — strike 2026-11-16   (first strike: no prior record)

                                               before           after     move
fv_base                                            --           30.91         
  bear                                             --            7.24         
  bull                                             --           40.55         
MBP (E90)  tier -- -> --                           --              --         
g*                                                             -1.38%         
  fv_base, deals at LOW end (E140(3))                           30.91         

WHICH LEG MOVED
  FCF0                                   -- -> 15,548,083,333                
  net debt                               -- -> 79,770,000,000                
  divisor (shares)                       -- -> 3,562,000,000                 
  basis                                  -- -> annual FY2025                 
  growth view                            -- -> 0.00% / -3.00% / 2.00%           E28: the view is the prior record's, unchanged by a strike
  discount rate                          -- -> 0                             
  lease treatment                        -- -> RENT IS AN OPERATING COST (E117): the operating cash flow bears the operating lease paymen        

WHAT THE TWO SIDES STAND ON
  basis window end        -- -> 2025-12-31
  settled close           -- -> 2026-11-13  (25.16)
  store's newest period, today: --
```

Record: `reference/run-records/CMCSA-2026-11-16.json`
