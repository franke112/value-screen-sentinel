# PACT.ST -- Proact IT Group: struck by hand on the E140 basis, 2026-11-13

**Verdict: NOT A BUY at 144.4. OUT of the candidates.** On the framework's own cash flow (E140: the mean of the last three fiscal years), with the earn-out counted as debt, the values come out as:

| Case | Value |
|---|---|
| Bear | 133 |
| Base | 156 |
| Bull | 243 |

Against the close of 144.4, base / price is 1.08, under the sift's bar of 1.18. The price is above the bear. The sift's 189 (2026-11-09) rested on a taken flow of ~300 and the full net cash of 315. Both were too high.

Value kind: **rough, by hand on the issuer's audited statements**. The engine strike could not run. `vss pdfdraft`'s locator finds no statement page in Proact's annual reports, because the headings are not in the text layer: "Consolidated statement of comprehensive income" on page 78 of the 2025 report is drawn, not text, so `_score` reads 0 and the five-year summary on page 119 wins. The ESEF packages (FY2021-23) carry no revenue or operating cash flow on ifrs-full concepts. `config/manual/PACT.ST.yaml` therefore holds only the ESEF draft: 30 figures for FY2020-23, all UNVERIFIED. It is not enough for section 5.

## News (step 1)

MFN feed read 2026-11-13. Nothing after the CMD of 2026-11-11 ("new financial targets for 2030"). A web search found nothing new.

## The flow (E140), SEK m, from the cash flow statements

| Year | Before WC | Capex (PPE + intangibles) | Lease amortisation | FCF0 | Source |
|---|---:|---:|---:|---:|---|
| 2023 | 427.0 | 45.3 | 118.0 | **263.8** | AR 2024 p.53 (2023 column) |
| 2024 | 480.4 | 31.2 | 135.5 | **313.7** | AR 2024 p.53 / AR 2025 p.81 |
| 2025 | 344.5 | 42.4 | 126 | **176.1** | AR 2025 p.81; lease as restated in the Q3 2026 report p.22 |
| TTM Q3 2026 | 487 | 25 | 123 | 339 | Q3 2026 report p.22 (the sift's reading) |

- **Mean of the three years: 251.2.** Rolled one year forward at the case's growth (E143).
- **Interest** (paid 20-26 a year) and **interest earned** sit in financing, so nothing is added back.
- **SBC**: small and not separated; not deducted.
- **2025's lease line.** The audited 2025 statement prints the amortisation of lease liabilities as 165.1. The Q3 2026 report restates FY2025 as 126 and moves 39 into "other financing". The restated figure is taken. On the audited 165.1 the mean is 238.2 and the base 148.
- **2025 is the restructuring year.** It holds an items-affecting-comparability charge of -84 (48.9 still accrued at year end) and income tax paid of 102 against 15 expensed. The method does not normalise those. The TTM, which carries the cost programme's savings (~80 a year from mid-2026) and the memory-price cycle, is the bull's level.
- **Acquisitions (E142).** 289 paid in 2025 (BlakYaks, Consular), 8 in 2023, plus an earn-out of 41 paid in 2026. They leave both the flow and the growth. No deal is pending. Q4 (ROIIC of the deal programme) is not measured here; under E168 it is information only. The 2030 plan is to borrow 1-2x EBITDA for deals, with the return floor lowered from 20 % to 15 %.

## The bridge, 30 September 2026 (Q3 report p.15, p.20)

| Item | SEK m |
|---|---:|
| Cash | 542 |
| Bank loans | -227 |
| Net cash excluding financial leasing (the issuer's line) | **315** |
| Interest-bearing liabilities not explained by bank or leasing | **-105** |
| **Net cash taken** | **210** |

- The -105 is total interest-bearing debt (471 + 180 = 651) less the bank loans (227) and the financial leasing (319).
- The acquisition liabilities stood at 139 at 31 December 2025 (AR 2025 p.103, non-interest-bearing). After the 41 paid in 2026, about 98 would remain. The 105 is taken to be that earn-out. **If it is new debt and the earn-out still sits in non-interest-bearing liabilities, the net cash is ~112 and every value falls ~4.**
- **Leases are not subtracted.** Their cash is already in FCF0.
- **Shares:** 25,100,334 issued less 551,324 in treasury = 24,549,010.

## Growth (registered view, E144: fewer than five organic years read)

The organic history is weak:

| Period | Organic growth |
|---|---:|
| 2023 | about 0 % |
| 2024 | +0.4 % |
| 2025 | -3.8 % |
| Nine months to Q3 2026 | +6.7 % |
| Twelve months to Q3 2026 | +4.0 % (memory prices in it) |

The company's own target is about 5 % organic to 2030.

| Case | Growth | Level |
|---|---:|---|
| Base | 2 % | the three-year mean |
| Bear | 0 % | the three-year mean |
| Bull | 4 % | the TTM |

## Values (`vss.valuation.equity_value_per_share`, r 9.5 %, terminal 2.5 %, ten years)

| Level \ growth | 0 % | 2 % | 3 % | 4 % |
|---|---:|---:|---:|---:|
| 251 mean, net cash 210 | **133.3** | **155.9** | 168.7 | 182.7 |
| 251 mean, net cash 315 (the sift's bridge) | 137.5 | 160.1 | 173.0 | 186.9 |
| 238 mean (audited 2025 lease line), net cash 210 | 126.8 | 148.2 | 160.4 | 173.6 |
| 339 TTM, net cash 210 | 176.9 | 207.3 | 224.7 | **243.5** |

## What would make it a buy

- A price under ~133, the bear, which is about 1.17 on base.
- Or the year-end report (2027-02-16) showing the 2026 flow near the TTM's 339 with the memory cycle out of it. The 2026 year then replaces 2023's 264 in the three-year mean (about 2024 314, 2025 176, 2026 ~330 → mean ~273, base ~170).

## Not done

- The full store and engine strike. The pdfdraft locator would need to find statement pages whose headings are images, for example a page override or a scored row vocabulary. That is not built: it blocks no buy now.
- The friend's PDF (`2026-11-10-analys.html`) still states the sift's 189.
