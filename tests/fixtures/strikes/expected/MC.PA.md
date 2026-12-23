# MC.PA -- struck 2026-10-27

*Struck by `vss strike` off `config/manual/MC.PA.yaml` on the growth DERIVED from the issuer's history (E144) 4.00% / 3.22% / 4.00%, carried from MC.PA-2026-11-08-e154-1.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** 2025-FY
- **fv_base:** 311.85 -> **311.85** (bear 188.89, bull 317.79)
- **FCF0:** 9,615
- **net debt:** 8,924 on the balance sheet of 2026-06-30
- **E140 FCF0:** mean of annual FY2023 7,987; annual FY2024 10,287; 2025-FY 11,168 = 9,814; acquisitions mean 386 NOT deducted -- valued as the deal programme (E142); + interest after tax 215 at 0.258 (FR); - minority dividends 414
- **bridge rolled (E140.1(3)):** 2025-12-31 -> 2026-06-30; year-to-date working capital -2,446 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt 8,924 on the balance sheet + deals 0 + working capital neutralised -2,446 = 6,478
- **growth (E144):** E144: organic 9.53%/yr over 5 years, last five 9.53% (2016-2025, 2 of them PROXY from deal-free years); owner earnings per share not derivable; cap 4%; worst 3-year 3.22%, best 5-year 9.53%
- **cycle and level (E143):** CYCLICAL (revenue fell -17% in a year): owner-earnings margin median 15.7%, last three 15.4%, lowest 10.3% -> base level x1.000, bear x0.670
- **deal programme (E142):** repeat buyer, A = 386/yr; ROIIC base 0.00% -- ROIIC NOT DERIVABLE (the history has no profit and capital pair); struck at ZERO, the conservative end: the programme at zero moves the value 1.9%, inside E106's 3.5% (E142(6)); bear 0.00% -- ROIIC NOT DERIVABLE (the history has no profit and capital pair); struck at ZERO, the conservative end: the programme at zero moves the value 1.9%, inside E106's 3.5% (E142(6))
- **bear:** flow 9,615 x level 0.670 x (1 + 3.22%) = FCF0 6,648; programme -2,832 (-5.72/sh); deals 0 credited back 0 at ROIIC 0.00% (+0.00/sh); pension deficit after tax (E146) +165 (+0.33/sh) -> **188.89**
- **base:** flow 9,615 x level 1.000 x (1 + 4.00%) = FCF0 10,000; programme -2,942 (-5.94/sh); deals 0 credited back 0 at ROIIC 0.00% (+0.00/sh); pension deficit after tax (E146) +165 (+0.33/sh) -> **311.85**
- **bull:** flow 9,615 x level 1.000 x (1 + 4.00%) = FCF0 10,000; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh); pension deficit after tax (E146) +165 (+0.33/sh) -> **317.79**
- **events ledger** `tests/fixtures/strikes/events/MC.PA.yaml` dated 2026-10-27, cut at 2026-06-30: Divestments pending at the 2026-06-30 cut (DFS Greater China completed March 2026 and is in the H1 balance sheet): DFS LA/SF concessions and DFS Okinawa (completion planned H2 2026, H1 report p.28), Marc Jacobs to WHP (agreement May 2026; ~USD 850-925m press), DFS Japan/Indonesia stakes -- proceeds NOT VERIFIED; credited only at the low end -1,200..0; already in the balance sheet: Minority-interest purchases (H1 2026)
- **divisor:** 494,957,592
- **lease:** RENT IS AN OPERATING COST (E117): the IFRS 16 lease cash outflow 2,974 is DEDUCTED -- principal 2,974 + lease interest 0; the lease liability 16,261 LEFT net debt
- **close 2026-12-22:** 100.00; g* -8.77%
- **store's newest period:** 2026-06-30
- **anchors:** g* -8.77%; the base case returns ~21.7% a year at today's price against r 9.5%; tangible ROIC no profit and capital years
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **n/a** -- no profit and capital years
  - Q2 stability: **PASS** -- owner earnings negative in no year; adjusted operating profit at most 28% below its running peak
  - Q3 debt: **PASS** -- net debt 0.6x FCF0 against 3.0x
  - Q4 capital allocation: **FAIL** -- ROIIC 0.0% against r 9.5%
  - Q5 understandable: **PASS** -- LVMH is a luxury group with six business groups: wines and spirits, fashion and leather goods, perfumes and cosmetics, watches and jewelry, selective retailing, and other.
- **fv at ROIIC +-5 pp (the programme is an estimate):** base ROIIC 0.0% -> 311.85; -5.0% -> 311.85; 5.0% -> 314.97
- **working capital (E154):** consumed cash in all three years -- KEPT in FCF0 (what the growth needs); the year-to-date swing neutralised (E154.1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics the sort on fv/price DID NOT HOLD on 2010-2021 once the deals were read (ATTEMPTS #30) and was NOT CONFIRMED on 2022-23. Size accordingly.

```
MC.PA — strike 2026-10-27   against MC.PA-2026-11-08-e154-1.json

                                               before           after     move
fv_base                                        311.85          311.85    +0.0%
  bear                                         188.89          188.89    +0.0%
  bull                                         317.79          317.79    +0.0%
MBP (E90)  tier 2 -> --                        233.88              --         
g*                                                             -8.77%         
  fv_base, deals at LOW end (E140(3))                          314.27         

WHICH LEG MOVED
  unchanged: FCF0, net debt, divisor (shares), basis, growth view, discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2025-12-31 -> 2025-12-31
  settled close           2026-10-26 -> 2026-12-22  (100.00)
  store's newest period, today: 2026-06-30   <- NEWER THAN THE BASIS: a quarter has landed that this strike did not read (E19 chooses ONE window)
```

Record: `reference/run-records/MC.PA-frozen.json`
