# CPRT -- struck 2026-10-27

*Struck by `vss strike` off `config/manual/CPRT.yaml` on the growth DERIVED from the issuer's history (E144) 4.00% / 4.00% / 4.00%, carried from CPRT-2026-11-08-e166.json. Nothing here writes the watchlist: fv_base, tier, mbp and stop_price are the owner's.*

- **basis:** annual FY2026
- **fv_base:** 26.69 -> **23.30** (bear 20.42, bull 23.30)
- **FCF0:** 1,046,330,083
- **net debt:** -4,487,076,000 on the balance sheet of 2026-07-31
- **E140 FCF0:** mean of annual FY2024 1,089,659,000; annual FY2025 1,125,008,000; annual FY2026 1,333,650,000 = 1,182,772,333; acquisitions mean 2,075,667 NOT deducted -- valued as the deal programme (E142); + interest after tax -136,442,250 at 0.25 (US); - minority dividends 0
- **bridge (E140(3), deals at the HIGH end):** net debt -4,487,076,000 on the balance sheet + deals 1,950,000,000 + working capital neutralised 0 = -2,537,076,000
- **growth (E144):** E144: organic 10.27%/yr over 6 years, last five 9.72% (2019-2026, 6 of them PROXY from deal-free years); owner earnings per share 21.43%/yr; cap 4%; worst 3-year 6.44%, best 5-year 12.36%
- **cycle and level (E143):** not cyclical (E143(3)); bear level x0.921: the weakest E140 year 1,089,659,000 over the mean 1,182,772,333 (E143(4))
- **deal programme (E142):** repeat buyer, A = 2,075,667/yr; ROIIC base 9.90% -- operating profit 484,038,000 (2016-2018 mean) -> 1,640,442,333 (2024-2026 mean); organic x2.014 (3 of 8 years at the view's 4.0%); after tax 25.0%: 499,082,042 on capital added 5,041,036,667 = 9.90%; bear 2.97% -- operating profit 1,136,426,000 (2021) -> 1,652,590,000 (2026); organic x1.304 (2 of 5 years at the view's 4.0%); after tax 25.0%: 127,771,135 on capital added 4,308,453,000 = 2.97%
- **bear:** flow 1,046,330,083 x level 0.921 x (1 + 4.00%) = FCF0 1,002,516,443; programme -10,871,588 (-0.01/sh); deals 1,950,000,000 credited back 608,726,767 at ROIIC 2.97% (+0.64/sh) -> **20.42**
- **base:** flow 1,046,330,083 x level 1.000 x (1 + 4.00%) = FCF0 1,088,183,287; programme 0 (+0.00/sh); deals 1,950,000,000 credited back 1,950,000,000 at ROIIC 9.90% (+2.04/sh) -> **23.30**
- **bull:** flow 1,046,330,083 x level 1.000 x (1 + 4.00%) = FCF0 1,088,183,287; programme 0 (+0.00/sh); deals 1,950,000,000 credited back 1,950,000,000 at ROIIC 9.50% (+2.04/sh) -> **23.30**
- **events ledger** `reference/events/CPRT.yaml` dated 2026-10-27, cut at 2026-07-31: ACV Auctions ($10.50/share tender; aggregate per secondary sources ~1.9bn; low/high bound the share count) 1,800,000,000..1,950,000,000
- **divisor:** 956,860,000
- **lease:** RENT IS AN OPERATING COST (E117): the operating cash flow bears the operating lease payments (ASC 842-20-45-5(a)) and NOTHING is added back; the lease liability 85,641,000 LEFT net debt; finance leases stay in net debt
- **close 2026-10-27:** 28.92; g* 7.15%
- **store's newest period:** --
- **anchors:** g* 7.15%; the base case returns ~7.9% a year at today's price against r 9.5%; tangible ROIC median 29.6% over 11 years (goodwill taken out) against 15%
- **would Warren own it (E145):** Q1-Q4 are INFORMATION since E168 (attempt #25: they did not separate returns) -- they drop, sell and lower nothing; Q5 is the hand part that stays
  - Q1 tangible ROIC: **PASS** -- median 29.6% over 11 years (goodwill taken out) against 15%
  - Q2 stability: **PASS** -- owner earnings negative in no year; operating profit at most 3% below its running peak
  - Q3 debt: **PASS** -- net debt -2.3x FCF0 against 4.5x (stable class)
  - Q4 capital allocation: **PASS** -- ROIIC 9.9% against r 9.5%
  - Q5 understandable: **PASS** -- Copart runs online auctions of salvage and used vehicles for insurers and sellers, with buyers worldwide; its yard network and bidder base keep sellers coming.
- **fv at ROIIC +-5 pp (the programme is an estimate):** base ROIIC 9.9% -> 23.30; 4.9% -> 22.30; 14.9% -> 23.30
- **working capital (E154):** mixed or released -- stripped from FCF0 as E140(1)
- **evidence:** the buy rule is NOT evidenced: in the US backtest with delisted names (reference/BACKTEST-EODHD-2026-11-07.md) the <= 0.65 x fv portfolio trailed the S&P 500 over five years; in the Nordics fv/price sorted within 2010-2021 and was NOT CONFIRMED on 2022-23. Size accordingly.

```
CPRT — strike 2026-10-27   against CPRT-2026-11-08-e166.json

                                               before           after     move
fv_base                                         26.69           23.30   -12.7%
  bear                                          22.01           20.42    -7.2%
  bull                                          23.30           23.30    +0.0%
MBP (E90)  tier -- -> --                           --              --         
g*                                                              7.15%         
  fv_base, deals at LOW end (E140(3))                           23.30         

WHICH LEG MOVED
  growth view        6.00% / 1.00% / 10.00% -> 4.00% / 4.00% / 4.00%            E144: derived from the issuer's history
  unchanged: FCF0, net debt, divisor (shares), basis, discount rate, lease treatment

WHAT THE TWO SIDES STAND ON
  basis window end        2026-07-31 -> 2026-07-31
  settled close           2026-10-26 -> 2026-10-27  (28.92)
  store's newest period, today: --
```

Record: `reference/run-records/CPRT-2026-12-21.json`
