# DECK -- struck 2026-12-10

*Struck by `vss strike` off `config/manual/DECK.yaml` on the growth DERIVED from the issuer's history (E144) 8.00% / 2.52% / 8.00%, carried from DECK-2026-12-10.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2026
- **fv_base:** 160.03 -> **160.03** (bear 87.32, bull 160.03)
- **FCF0:** 860,201,083
- **net debt:** -1,565,799,000 on the balance sheet of 2026-06-30
- **E140 FCF0:** mean of annual FY2024 728,388,000; annual FY2025 895,690,000; annual FY2026 1,093,962,000 = 906,013,333; acquisitions mean 0 NOT deducted -- valued as the deal programme (E142); + interest after tax -45,812,250 at 0.25 (US); - minority dividends 0
- **bridge rolled (E140.1(3)):** 2026-03-31 -> 2026-06-30; year-to-date working capital -138,667,000 neutralised (added to net debt)
- **bridge (E140(3), deals at the HIGH end):** net debt -1,565,799,000 on the balance sheet + deals 0 + working capital neutralised -138,667,000 = -1,704,466,000
- **growth (E144):** E144: organic 11.30%/yr over 10 years, last five 16.54% (2017-2026, 10 of them PROXY from deal-free years); owner earnings per share 28.79%/yr; cap 8%; worst 3-year 2.52%, best 5-year 18.51%
- **cycle and level (E143):** not cyclical (E143(3)); FY2017 forgiven as one repaired year (E148, B7); bear level x0.804: the weakest E140 year 728,388,000 over the mean 906,013,333 (E143(4))
- **deal programme (E142):** not a repeat buyer: no programme
- **bear:** flow 860,201,083 x level 0.804 x (1 + 2.52%) = FCF0 708,969,659; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 56.53% (+0.00/sh) -> **87.32**
- **base:** flow 860,201,083 x level 1.000 x (1 + 8.00%) = FCF0 929,017,170; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC -- (+0.00/sh) -> **160.03**
- **bull:** flow 860,201,083 x level 1.000 x (1 + 8.00%) = FCF0 929,017,170; programme 0 (+0.00/sh); deals 0 credited back 0 at ROIIC 9.50% (+0.00/sh) -> **160.03**
- **events ledger** `tests/fixtures/strikes/events/DECK.yaml` dated 2026-12-10, cut at 2026-06-30: no deal in the bridge
- **divisor:** 138,559,000
- **lease:** RENT IS AN OPERATING COST (E117): the operating cash flow bears the operating lease payments (ASC 842-20-45-5(a)) and NOTHING is added back; the lease liability 472,334,000 LEFT net debt; finance leases stay in net debt
- **close 2026-12-22:** 100.00; g* 1.77%
- **store's newest period:** 2026-09-30
- **anchors:** g* 1.77%; the base case returns ~13.7% a year at today's price against r 9.5%; tangible ROIC median 62.2% over 11 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 62.2% over 11 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 101% below its running peak, regained within three years
  - Q3 debt: **PASS** -- net debt -1.8x FCF0 against 3.0x
  - Q4 capital allocation: **PASS** -- not a repeat buyer
  - Q5 understandable: **PASS** -- Deckers sells HOKA, UGG and Teva footwear and apparel through retailers and directly to consumers; brand strength brings repeat purchases.
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics the sort on fv/price DID NOT HOLD on 2010-2021 once the deals were read (ATTEMPTS #30) and was NOT CONFIRMED on 2022-23. Size accordingly.

```
DECK — strike 2026-12-10   against DECK-2026-12-10.json

                                 before           after     move
fv_base                          160.03          160.03    +0.0%
  bear                            87.32           87.32    +0.0%
  bull                           160.03          160.03    +0.0%
MBP (E90)  tier 2 -> --          120.02              --         
g*                                                1.77%         

WHICH LEG MOVED
  unchanged: FCF0, net debt, divisor (shares), basis, growth view, discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2026-03-31 -> 2026-03-31
  settled close           2026-12-09 -> 2026-12-22  (100.00)
  store's newest period, today: 2026-09-30   <- NEWER THAN THE BASIS: a quarter has landed that this strike did not read (E19 chooses ONE window)
```

Record: `reference/run-records/DECK-frozen.json`
