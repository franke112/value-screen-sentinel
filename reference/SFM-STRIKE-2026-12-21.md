# SFM -- struck 2026-10-29

*Struck by `vss strike` off `config/manual/SFM.yaml` on the growth DERIVED from the issuer's history (E144) 6.36% / 1.86% / 8.00%, carried from SFM-2026-11-08-e166.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2025
- **fv_base:** 76.15 -> **66.57** (bear 29.56, bull 76.15)
- **FCF0:** 293,909,833
- **net debt:** -95,578,000 on the balance sheet of 2026-09-27
- **E140 FCF0:** mean of annual FY2023 186,011,000; annual FY2024 274,157,000; annual FY2025 427,470,000 = 295,879,333; acquisitions mean 4,344,000 NOT deducted -- valued as the deal programme (E142); + interest after tax -1,969,500 at 0.25 (US); - minority dividends 0
- **bridge rolled (E140.1(3)):** 2025-12-28 -> 2026-09-27; year-to-date working capital -43,012,000 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt -95,578,000 on the balance sheet + deals 0 + working capital neutralised -43,012,000 = -138,590,000
- **growth (E144):** E144: organic 9.38%/yr over 10 years, last five 6.36% (2016-2025, 10 of them PROXY from deal-free years); owner earnings per share 23.76%/yr; cap 8%; worst 3-year 1.86%, best 5-year 12.48%
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.629: the weakest E140 year 186,011,000 over the mean 295,879,333 (E143(4))
- **deal programme (E142):** not a repeat buyer: no programme
- **bear:** flow 293,909,833 x level 0.629 x (1 + 1.86%) = FCF0 188,217,982; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 19.97% (+0.00/sh) -> **29.56**
- **base:** flow 293,909,833 x level 1.000 x (1 + 6.36%) = FCF0 312,613,139; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 37.59% (+0.00/sh) -> **66.57**
- **bull:** flow 293,909,833 x level 1.000 x (1 + 8.00%) = FCF0 317,422,620; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh) -> **76.15**
- **events ledger** `reference/events/SFM.yaml` dated 2026-10-29, cut at 2026-09-27: no deal in the bridge
- **divisor:** 93,666,000
- **lease:** RENT IS AN OPERATING COST (E117): the operating cash flow bears the operating lease payments (ASC 842-20-45-5(a)) and NOTHING is added back; the lease liability 2,102,475,000 LEFT net debt; finance leases stay in net debt
- **close 2026-10-29:** 48.00; g* 2.35%
- **store's newest period:** --
- **anchors:** g* 2.35%; the base case returns ~12.1% a year at today's price against r 9.5%; tangible ROIC median 42.1% over 11 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 42.1% over 11 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 15% below its running peak
  - Q3 debt: **PASS** -- net debt -0.4x FCF0 against 4.5x (stable class)
  - Q4 capital allocation: **PASS** -- not a repeat buyer
  - Q5 understandable: **PASS** -- Sprouts runs specialty grocery stores selling fresh, natural and organic food to US shoppers.
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
SFM — strike 2026-10-29   against SFM-2026-11-08-e166.json

                                  before           after     move
fv_base                            76.15           66.57   -12.6%
  bear                             30.39           29.56    -2.7%
  bull                             76.15           76.15    +0.0%
MBP (E90)  tier -- -> --              --              --         
g*                                                 2.35%         

WHICH LEG MOVED
  growth view         8.00% / 4.44% / 8.00% -> 6.36% / 1.86% / 8.00%            E144: derived from the issuer's history
  unchanged: FCF0, net debt, divisor (shares), basis, discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2025-12-28 -> 2025-12-28
  settled close           2026-10-28 -> 2026-10-29  (48.00)
  store's newest period, today: --
```

Record: `reference/run-records/SFM-2026-12-21.json`
