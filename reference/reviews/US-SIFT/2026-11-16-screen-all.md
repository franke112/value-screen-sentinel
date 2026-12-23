# The valued screen of 2026-11-14, every name sifted, 2026-11-16

The owner asked for this: "sålla fram alla i den här listan och få fram bear base o bull för alla och kör igenom dem som måste göras för hand också fixa allt". The list is the value pass of the 2026-11-14 ranking on the current machine (e1c1a64 plus the insurer refusal of 2fd7037): 9 at or over 1.18, the next 10 under it, 3 for a hand reading. Nine of the 22 already carry our own values (below). This file sifts the other 13.

Rough values, by hand: `vss.valuation.equity_value_per_share`, r 9.5 %, terminal 2.5 %, ten years. The flow is E140's (after SBC and capex, after-tax interest added back, net debt deducted) unless stated. Figures come from each company's latest release and 10-Q on EDGAR, read 2026-11-16 (the accession folders are in the chat's reading notes; every release is the 8-K exhibit 99.1 of the dates given).

## The machine fix that came out of this

**Share count, multi-class filers.** A filer with two share classes tags each class's cover count in a dimension, and companyfacts drops dimensioned facts. The newest undimensioned count was then years old: UPS's of 2010 (714m against 852m today), Comcast's of 2010 (2.06bn against 3.55bn), Fox's Form-10 placeholder of **1 share** (hence the base of 34.9bn per share). `tools/backtest/method.evaluate` now takes the quarter's diluted weighted average when the cover count is older than 400 days, and says so in the notes; with neither, it refuses ("no current share count"). After the fix: UPS 0.97x -> 0.82x, CMCSA 4.0x -> 2.3x, FOXA absurd -> 1.19x.

**Spin-offs the machine cannot see.** CTVA (Seed spun off as Vylor 2026-10-01), APTV (EDS spun off as Versigent 2026-04-01) and CMCSA (Versant 2026-01-02) are valued by the machine on histories that still hold the spun-off business. The 3x guard caught CTVA; APTV (2.29x) and CMCSA (2.3x) got through. Not fixed in code (no tag says "spun off"); each is valued by hand below on the remaining company's own figures.

## The 13, by hand

| Ticker | Price | Bear | Base | Bull | Base/price | Verdict |
|---|---:|---:|---:|---:|---:|---|
| CMCSA | 25.16 | 23.1 | 41.0 | 51.1 | 1.63 | CANDIDATE |
| GM | 86.00 | 88.9 | 125.7 | 168.7 | 1.46 | CANDIDATE |
| BLDR | 60.68 | 30.9 | 88.4 | 140.8 | 1.46 | CONDITIONAL |
| MGM | 33.49 | 29.6 | 39.3 | 56.8 | 1.17 | OUT |
| DVA | 174.56 | 127.5 | 202.8 | 231.0 | 1.16 | OUT |
| CF | 125.09 | 69.0 | 142.9 | 197.9 | 1.14 | OUT |
| CTVA | 9.43 | 8.2 | 10.6 | 13.5 | 1.12 | OUT |
| FICO | 720.19 | 426.7 | 730.8 | 1065.1 | 1.01 | OUT |
| FOXA | 68.42 | 50.0 | 68.0 | 79.7 | 0.99 | OUT |
| APTV | 38.75 | 22.6 | 36.1 | 51.9 | 0.93 | OUT |
| WYNN | 85.06 | 27.4 | 78.3 | 107.2 | 0.92 | OUT |
| UPS | 112.40 | 63.3 | 91.3 | 109.4 | 0.81 | OUT |
| GIS | 34.32 | 14.8 | 20.9 | 24.4 | 0.61 | OUT |

### CMCSA -- Comcast: CANDIDATE (1.63x at 0 % growth)
- Versant spun off 2026-01-02 (1 for 25), so 2026 is the first clean year. Nine months 2026: OCF 22.9bn, capex 8.3bn, software and intangibles 1.9bn, Comcast's FCF 12.7bn (14.9bn in 2025 with Versant). FY2026 about 16.7bn; less SBC 1.3bn, plus after-tax interest ~3.1bn: **FCFF ~18.5bn**.
- Net debt 79.8bn (debt 87.4 less cash 7.6, 2026-09-30). Shares 3.551bn (cover 2026-10-15).
- Bear 16.5bn at -3 %: 23.1 (0.92x). Base 18.5bn at 0 %: 41.0. Bull 18.5bn at 2 %: 51.1.
- The question is broadband: subscribers falling, the flow down in 2026. Even at -3 % a year for ten years it is ~1x. A second split is proposed (NBCUniversal and Sky out, mid-2027); buybacks paused until then.
- Next: a full strike (store + section 5); the broadband trend in the Q4 release (~2027-01).

### GM -- General Motors: CANDIDATE (1.46x at 0 %)
- The machine took GM Financial's 113bn of debt as GM's net debt (and the 2025-12-31 balance sheet). Valued on automotive alone: cash and securities 23.1bn, debt 16.1bn, **net cash 7.0bn**; less pension (4.5bn tagged) and OPEB, ~10bn together (rough): **net debt ~3bn**. Shares 849m (2026-09-30), falling fast (904m at end-2025; a new 20bn authorisation).
- 2026 guidance raised: adjusted automotive FCF 11.5-12.5bn, which excludes the EV realignment cash (4.2bn in nine months). Bear 8bn at -3 %: 88.9 (1.03x). Base 9bn at 0 %: 125.7. Bull 12bn at 0 %: 168.7.
- Cyclical (E143) and the auto cycle is the risk; GM Financial's equity beyond its dividends is not counted. The 4.5bn supplier prepayment programme (8-K 2026-08-11) is debt-like once drawn.
- Next: a full strike; the FY2026 10-K (~2027-01/02).

### BLDR -- Builders FirstSource: CONDITIONAL (1.46x on a mid-cycle flow, 0.51-0.70x on 2026's)
- 2026 is a down year: FCF guidance 400-450m, plus after-tax interest ~0.23bn, ~0.65bn. Net debt 4.60bn, 4.1x EBITDA (2.3x a year ago). Shares 107.6m.
- Trough 0.65bn at 0 %: 30.9 (bear). Mid-cycle ~1.0bn (EBITDA ~1.6bn) at 2 %: 88.4 (base). 1.3bn at 3 %: 140.8 (bull).
- Cheap only if housing returns to mid-cycle; at today's flow it is worth half the price. Single-family starts guided down mid-to-high single digits.
- Next: FY2026 10-K (~2027-02) and starts.

### MGM -- MGM Resorts: OUT (1.17x at -1 %)
- Nine months OCF 1.66bn, capex 0.62bn; ~1.6bn a year with after-tax interest back. Net debt 3.3bn, plus MGM China's 44 % public stake (~2.8bn, rough) and Osaka's ~2.1bn still to fund: **~8.2bn**. Leases 23.7bn (VICI, BREIT) are paid in the flow, with escalators.
- Q3 adjusted EBITDA 403m (506m), Strip ADR -8 %. The machine's own growth is -3 %: 29.6 (bear). At -1 %: 39.3 (base). At +2 %: 56.8 (bull).
- Next: a look under ~33.3 (1.18x on 39.3); the Strip trend.

### DVA -- DaVita: OUT (1.16x at 3 %)
- 2026 FCF guidance 1.0-1.25bn (after distributions to minorities), plus after-tax interest ~0.4bn. Net debt 10.34bn (3.38x). Shares 62.9m, shrinking (Berkshire sales, 1.2bn left).
- Bear 1.4bn at 1 %: 127.5. Base 1.52bn at 3 % (2027 ESRD rate +2.7 %, buybacks): 202.8. Bull at 4 %: 231.0.
- Next: a look under ~172 (1.18x on 202.8), 1.5 % below the price.

### CF -- CF Industries: OUT (1.14x on mid-cycle at 2 %)
- TTM FCF 2.03bn after minority distributions, incl. a 306m tax deposit. Nitrogen is high in the cycle. Net debt 0.9bn plus CF's unspent part of Blue Point (~1.2bn): ~2.1bn. Shares 146.3m.
- Bear 1.0bn at 0 %: 69.0. Base mid-cycle 1.63bn at 2 %: 142.9. Bull today's 2.2bn at 2 %: 197.9.
- Next: a look under ~121 (1.18x on 142.9).

### CTVA -- Corteva (crop protection after the Vylor spin): OUT (rough ~1.1x)
- The price of 9.43 is real: Seed went out 1 for 1 on 2026-10-01. The 10-Q is still the combined company. New Corteva pro forma: net cash ~0.8bn against pensions/OPEB 0.8bn; 2026 operating EBITDA 1.10-1.125bn, cut (Brazil); operating EPS 0.76-0.80. No standalone cash flow published; FCF ~0.45-0.55bn by hand.
- Bear 0.45bn at 0 %: 8.2. Base 0.5bn at 2 %: 10.6. Bull 0.55bn at 4 %: 13.5.
- Next: the first standalone year (FY2027 releases).

### FICO -- Fair Isaac: OUT (1.01x at 4 %)
- FY2026 (Sept) FCF 1.03bn, plus after-tax interest ~0.23bn. Net debt 5.0bn. Shares 21.38m.
- No FY2027 guidance: Fannie, Freddie and the FHA now accept VantageScore; mortgage pricing is being reset. Bear 1.0bn at 2 %: 426.7. Base 1.26bn at 4 %: 730.8. Bull at 8 % (its record): 1065.1.
- Next: a look under ~619 (1.18x on 730.8), or when the mortgage pricing shows in two quarters.

### FOXA -- Fox Corporation: OUT (0.99x at 2 %)
- The machine's 1 share fixed (421.8m at the cover). Three-year mean 2.18bn with interest back (FY2025 had the Super Bowl and the election). Net debt 2.07bn.
- Bear 1.9bn at 0 %: 50.0. Base 2.18bn at 2 %: 68.0. Bull at 4 %: 79.7 (the machine's 1.19x needs the 4 % cap).
- Roku is being bought for 96 USD cash plus 0.9693 Fox A shares per Roku share (approved; antitrust pending). After the close it is a different, levered company.
- Next: the Roku close.

### APTV -- Aptiv after the EDS spin: OUT (0.93x)
- The machine's history holds EDS. New Aptiv's 2026 guide: FCF 625-675m (cut), OCF 1.15-1.20bn, adjusted EBITDA 2.31-2.37bn. Net debt 4.69bn. Shares 202.4m.
- Bear 0.76bn (2026 with interest) at 0 %: 22.6. Base 0.85bn at 2 %: 36.1. Bull 1.0bn at 3 %: 51.9.
- Next: the first standalone year in the FY2026 10-K (~2027-02).

### WYNN -- Wynn Resorts: OUT (0.92x)
- Net debt 8.9bn (debt 10.73 less cash 1.79), plus Wynn Macau's 28 % public stake (~1.1bn, rough) and Al Marjan's remaining 0.47-0.59bn: ~10.6bn. Growth capex heavy (Macau 0.75-0.8bn in 2027).
- Bear the 2026 flow (~1.1bn) at 0 %: 27.4. Base the machine's 1.32bn at 2 %: 78.3. Bull at 4 %: 107.2. Q1-Q3 fail.
- Next: Al Marjan opening (September 2027).

### UPS -- OUT (0.81x)
- Adjusted FCF 2026 ~6.1bn (raised) plus after-tax interest ~0.77bn. Net debt 19.24bn. Shares 851.5m (A 99.8m + B 751.7m). Bear 6.0bn at 0 %: 63.3. Base 6.87bn at 2 %: 91.3. Bull at 4 %: 109.4.

### GIS -- General Mills: OUT (0.61x)
- FY2027 adjusted EPS 3.00-3.20, adjusted operating profit -8 to -13 %, FCF ~95 % of earnings: ~1.58bn plus after-tax interest ~0.43bn. Net debt 13.2bn. Bear at -2 %: 14.8. Base at 0 %: 20.9. Bull at 1 %: 24.4. New CEO 2027-01-01.

## The nine we had already valued (our own figures, unchanged)

| Ticker | Status | Price | Bear | Base | Bull | Base/price | Kind |
|---|---|---:|---:|---:|---:|---:|---|
| DHI | OFF-WATCHLIST | 145.55 | 81.61 | 174.93 | 174.93 | 1.20 | full |
| BKNG | WATCH-GATED | 159.58 | -8.55 | 168.5 | 219.18 | 1.06 | full |
| KHC | OUT | 25.11 | 20.2 | 25.5 | 29.1 | 1.02 | sift |
| AOS | INTAKE | 64.24 | 38.25 | 64.3 | 85.49 | 1.00 | full |
| ACN | INTAKE | 250.49 | 144.39 | 240.32 | 308.33 | 0.96 | full |
| CTSH | HELD | 63.01 | 39.08 | 58.03 | 68.61 | 0.92 | full |
| ULTA | INTAKE | 660.66 | 82.07 | 608.43 | 608.43 | 0.92 | full |
| TMUS | OUT | 169.95 | 150.3 | 186.7 | 223 | 1.10 | sift |
| PHM | DROPPED | 127.01 | 44 | 77 | 115 | 0.61 | rough |

DHI is 1.20x on our own full strike of 2026-10-28. It was not taken in then for Gate 1 and the 4.2.3 kill; the kills were struck in rounds 2-4 (E168), so what kept it out no longer binds. Its revisit line was 142.61.
