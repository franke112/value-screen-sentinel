# MUSA -- struck 2026-10-27

*Struck by `vss strike` off `config/manual/MUSA.yaml` on the pre-registered growth view 2.00% / 1.00% / 3.00%, carried from MUSA-2026-11-08-e166.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2025
- **fv_base:** 256.37 -> **256.37** (bear 174.92, bull 288.61)
- **FCF0:** 476,941,667
- **net debt:** 2,065,100,000 on the balance sheet of 2026-06-30
- **E140 FCF0:** mean of annual FY2023 468,700,000; annual FY2024 333,800,000; annual FY2025 378,800,000 = 393,766,667; acquisitions mean 0 NOT deducted -- valued as the deal programme (E142); + interest after tax 83,175,000 at 0.25 (US); - minority dividends 0
- **bridge rolled (E140.1(3)):** 2025-12-31 -> 2026-06-30; year-to-date working capital 44,400,000 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt 2,065,100,000 on the balance sheet + deals 0 + working capital neutralised 44,400,000 = 2,109,500,000
- **growth (E144):** VIEW, NOT DERIVED (E144(4)): fewer than five organic years in ./tests/fixtures/strikes/history/MUSA.yaml; the registered view reference/growth-views/MUSA.md
- **cycle and level (E143):** not cyclical on profit (revenue is a pass-through: E141 decision 2026-10-27: Murphy USA sells motor fuel at the pump price; its revenue moves with the price of gasoline (2020 -20%, 2022 +), not with how much business it does, so revenue growth and margin on revenue measure neither growth nor the cycle); bear level x0.848: the weakest E140 year 333,800,000 over the mean 393,766,667 (E143(4))
- **deal programme (E142):** not a repeat buyer: no programme
- **bear:** flow 476,941,667 x level 0.848 x (1 + 1.00%) = FCF0 408,351,375; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 6.58% (+0.00/sh) -> **174.92**
- **base:** flow 476,941,667 x level 1.000 x (1 + 2.00%) = FCF0 486,480,500; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 22.54% (+0.00/sh) -> **256.37**
- **bull:** flow 476,941,667 x level 1.000 x (1 + 3.00%) = FCF0 491,249,917; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh) -> **288.61**
- **events ledger** `tests/fixtures/strikes/events/MUSA.yaml` dated 2026-10-27, cut at 2026-06-30: no deal in the bridge
- **divisor:** 18,552,000
- **lease:** RENT IS AN OPERATING COST (E117): the operating cash flow bears the operating lease payments (ASC 842-20-45-5(a)) and NOTHING is added back; the lease liability 576,300,000 LEFT net debt; finance leases stay in net debt
- **close 2026-12-22:** 100.00; g* -4.65%
- **store's newest period:** --
- **anchors:** g* -4.65%; the base case returns ~14.7% a year at today's price against r 9.5%; tangible ROIC median 25.0% over 6 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 25.0% over 6 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 31% below its running peak
  - Q3 debt: **FAIL** -- net debt 4.3x FCF0 against 3.0x
  - Q4 capital allocation: **PASS** -- not a repeat buyer
  - Q5 understandable: **PASS** -- Murphy USA sells motor fuel and convenience merchandise to drivers at about 1,800 stores, often next to Walmart; low prices and convenience bring repeat visits.
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics the sort on fv/price DID NOT HOLD on 2010-2021 once the deals were read (ATTEMPTS #30) and was NOT CONFIRMED on 2022-23. Size accordingly.

```
MUSA — strike 2026-10-27   against MUSA-2026-11-08-e166.json

                                 before           after     move
fv_base                          256.37          256.37    +0.0%
  bear                           191.12          174.92    -8.5%
  bull                           288.61          288.61    +0.0%
MBP (E90)  tier 2 -> --          192.28              --         
g*                                               -4.65%         

WHICH LEG MOVED
  unchanged: FCF0, net debt, divisor (shares), basis, growth view, discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2025-12-31 -> 2025-12-31
  settled close           2026-10-26 -> 2026-12-22  (100.00)
  store's newest period, today: --
```

Record: `reference/run-records/MUSA-frozen.json`
