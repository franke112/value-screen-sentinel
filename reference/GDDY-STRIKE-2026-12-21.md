# GDDY -- struck 2026-12-21

*Struck by `vss strike` off `config/manual/GDDY.yaml` on the pre-registered growth view 3.00% / 1.00% / 8.00%, carried from GDDY-2026-11-08-e166.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2025
- **fv_base:** 92.72 -> **95.79** (bear 40.22, bull 157.47)
- **FCF0:** 951,683,333
- **net debt:** 2,651,500,000 on the balance sheet of 2026-09-30
- **E140 FCF0:** mean of annual FY2023 543,400,000; annual FY2024 900,000,000; annual FY2025 1,154,700,000 = 866,033,333; acquisitions mean 0 NOT deducted -- valued as the deal programme (E142); + interest after tax 85,650,000 at 0.25 (US); - minority dividends 0
- **bridge rolled (E140.1(3)):** 2025-12-31 -> 2026-09-30; year-to-date working capital 201,500,000 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt 2,651,500,000 on the balance sheet + deals 0 + working capital neutralised 201,500,000 = 2,853,000,000
- **growth (E144):** VIEW, NOT DERIVED (E144(4)): fewer than five organic years in config/history/GDDY.yaml; the registered view reference/growth-views/GDDY.md
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.627: the weakest E140 year 543,400,000 over the mean 866,033,333 (E143(4))
- **deal programme (E142):** not a repeat buyer: no programme
- **bear:** flow 951,683,333 x level 0.627 x (1 + 1.00%) = FCF0 603,113,241; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 8.51% (+0.00/sh) -> **40.22**
- **base:** flow 951,683,333 x level 1.000 x (1 + 3.00%) = FCF0 980,233,833; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 20.95% (+0.00/sh) -> **95.79**
- **bull:** flow 951,683,333 x level 1.000 x (1 + 8.00%) = FCF0 1,027,818,000; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh) -> **157.47**
- **events ledger** `reference/events/GDDY.yaml` dated 2026-12-21, cut at 2026-09-30: no deal in the bridge
- **divisor:** 125,696,000
- **lease:** RENT IS AN OPERATING COST (E117): the operating cash flow bears the operating lease payments (ASC 842-20-45-5(a)) and NOTHING is added back; the lease liability 82,300,000 LEFT net debt; finance leases stay in net debt
- **MBP (E90, tier 3):** 60.27 -> 62.26
- **close 2026-12-21:** 101.27; g* 3.54%
- **store's newest period:** 2026-06-30
- **anchors:** g* 3.54%; the base case returns ~9.2% a year at today's price against r 9.5%; tangible ROIC median above any rate (tangible capital at or below zero) over 11 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median above any rate (tangible capital at or below zero) over 11 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 0% below its running peak
  - Q3 debt: **PASS** -- net debt 2.9x FCF0 against 4.5x (stable class)
  - Q4 capital allocation: **PASS** -- not a repeat buyer
  - Q5 understandable: **PASS** -- GoDaddy sells domains, hosting, website and commerce tools to small businesses and individuals; subscriptions and switching costs keep them.
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
GDDY — strike 2026-12-21   against GDDY-2026-11-08-e166.json

                                before           after     move
fv_base                          92.72           95.79    +3.3%
  bear                           34.42           40.22   +16.9%
  bull                          151.90          157.47    +3.7%
MBP (E90)  tier 3 -> 3           60.27           62.26    +3.3%
g*                                               3.54%         

WHICH LEG MOVED
  net debt                    2,618,900,000 -> 2,651,500,000            +1.2%
  divisor (shares)              130,994,000 -> 125,696,000              -4.0%
  unchanged: FCF0, basis, growth view, discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2025-12-31 -> 2025-12-31
  settled close           2026-10-26 -> 2026-12-21  (101.27)
  store's newest period, today: 2026-06-30   <- NEWER THAN THE BASIS: a quarter has landed that this strike did not read (E19 chooses ONE window)
```

Record: `reference/run-records/GDDY-2026-12-21.json`
