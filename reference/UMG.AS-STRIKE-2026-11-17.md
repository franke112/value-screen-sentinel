# UMG.AS -- struck 2026-11-17

*Struck by `vss strike` off `config/manual/UMG.AS.yaml` on the growth DERIVED from the issuer's history (E144) 4.00% / 4.00% / 4.00% (first strike, from the entry). Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** 2025-FY
- **fv_base:** -- -> **5.15** (bear 4.58, bull 5.59)
- **FCF0:** 823
- **net debt:** 4,133 on the balance sheet of 2026-06-30
- **E140 FCF0:** mean of annual FY2023 767; annual FY2024 880; 2025-FY 841 = 829; acquisitions mean 107 NOT deducted -- valued as the deal programme (E142); + interest after tax 0 at 0.258 (NL); - minority dividends 6
- **bridge rolled (E140.1(3)):** 2025-12-31 -> 2026-06-30; year-to-date working capital -452 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt 4,133 on the balance sheet + deals 0 + working capital neutralised -452 = 3,681
- **growth (E144):** E144: organic 11.55%/yr over 5 years, last five 11.55% (2021-2025); owner earnings per share not derivable; cap 4%; worst 3-year 9.12%, best 5-year 11.55%
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.925: the weakest E140 year 767 over the mean 829 (E143(4))
- **deal programme (E142):** repeat buyer, A = 107/yr; ROIIC base -6.15% -- operating profit 1,408,000,000 (2020-2022 mean) -> 1,730,333,333 (2023-2025 mean); organic x1.358; after tax 25.8%: -134,860,135 on capital added 2,191,666,667 = -6.15%; bear 0.00% -- operating profit 1,230,000,000 (2020) -> 1,998,000,000 (2025); organic x1.727; after tax 25.8%: -93,748,462 on capital added 3,456,000,000 = -2.71%
- **bear:** flow 823 x level 0.925 x (1 + 4.00%) = FCF0 792; programme -817 (-0.44/sh); deals 0 credited back 0 at ROIIC 0.00% (+0.00/sh) -> **4.58**
- **base:** flow 823 x level 1.000 x (1 + 4.00%) = FCF0 856; programme -817 (-0.44/sh); deals 0 credited back 0 at ROIIC -6.15% (+0.00/sh) -> **5.15**
- **bull:** flow 823 x level 1.000 x (1 + 4.00%) = FCF0 856; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh) -> **5.59**
- **events ledger** `reference/events/UMG.AS.yaml` dated 2026-11-17, cut at 2026-06-30: no deal in the bridge; already in the balance sheet: Downtown Music Holdings (EU approval 2026-02-13)
- **divisor:** 1,846
- **lease:** RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 93 is DEDUCTED -- principal 72 + lease interest 21; the lease liability 938 LEFT net debt
- **close 2026-11-16:** 17.49; g* 15.76%
- **store's newest period:** 2026-06-30
- **anchors:** g* 15.76%; the base case returns ~5.2% a year at today's price against r 9.5%; tangible ROIC median 37.5% over 6 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 37.5% over 6 years (goodwill taken out) against 15%
  - Q2 stability: **FAIL** -- owner earnings negative in [2020]; operating profit at most 11% below its running peak
  - Q3 debt: **PASS** -- net debt 4.3x FCF0 against 4.5x (stable class)
  - Q4 capital allocation: **FAIL** -- ROIIC -6.2% against r 9.5%
  - Q5 understandable: **PASS** -- Universal Music Group records, publishes and licenses music (Republic, Interscope, Island, Def Jam, Universal Music Publishing) to streaming services, labels and media; the services keep paying because listeners keep streaming its catalogue and new artists.
- **fv at ROIIC +-5 pp (the programme is an estimate):** base ROIIC -6.2% -> 5.15; -11.2% -> 5.15; -1.2% -> 5.15
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
UMG.AS — strike 2026-11-17   (first strike: no prior record)

                                  before           after     move
fv_base                               --            5.15         
  bear                                --            4.58         
  bull                                --            5.59         
MBP (E90)  tier -- -> --              --              --         
g*                                                15.76%         

WHICH LEG MOVED
  FCF0                                   -- -> 823,333,333                   
  net debt                               -- -> 4,133                         
  divisor (shares)                       -- -> 1,846                         
  basis                                  -- -> 2025-FY                       
  growth view                            -- -> 4.00% / 4.00% / 4.00%            E144: derived from the issuer's history
  discount rate                          -- -> 0                             
  lease treatment                        -- -> RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 93 is DEDUCTED -- princip        

WHAT THE TWO SIDES STAND ON
  basis window end        -- -> 2025-12-31
  settled close           -- -> 2026-11-16  (17.49)
  store's newest period, today: 2026-06-30   <- NEWER THAN THE BASIS: a quarter has landed that this strike did not read (E19 chooses ONE window)
```

Record: `reference/run-records/UMG.AS-2026-11-17.json`
