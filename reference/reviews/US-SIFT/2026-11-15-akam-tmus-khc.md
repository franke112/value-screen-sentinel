# AKAM, TMUS, KHC -- sifted from the first valued weekly screen, 2026-11-15

The owner asked for this ("japp sålla igenom akamai och t mobile o kraft också"). The three were the cleanest names over 1.18 in the value pass of 3e42360, run on the ranking of 2026-11-14. **All three are OUT.** In two of them the machine's value rested on a net-debt reading that is wrong.

Rough values, by hand, on the issuers' own figures. They use `vss.valuation.equity_value_per_share` with r 9.5 %, terminal 2.5 % and ten years, on the machine's FCF0 (E140: the three-year mean, WC out, SBC and capex deducted, after-tax interest added back) unless stated otherwise.

## AKAM -- Akamai, price 85.40: OUT (0.69x at the 4 % cap)

- **The machine took net CASH of 5.886bn.** Its note reads "no long-term debt tag at the balance sheet: debt read as short-term only".
- The 10-Q of 2026-09-30 gives a different balance sheet:

  | Item | USD m |
  |---|---:|
  | Cash | 1,149 |
  | Marketable securities, current | 2,370 |
  | Marketable securities, noncurrent | 719 |
  | **Total cash and securities** | **4,238** |
  | Convertible notes, noncurrent | 6,419 |
  | Convertible notes, current | 1,148 |
  | **Total convertible notes** | **7,567** |
  | **Net DEBT** | **3,329** |

- Values on FCF0 724m and 144.2m shares:

  | Case | Value | Value / price |
  |---|---:|---:|
  | Growth 2 % | 47.78 | 0.56x |
  | Growth 4 % | 59.07 | 0.69x |
  | Growth 4 %, with 2 % warrant dilution | 57.91 | 0.68x |

- **News (8-Ks):**
  - 2026-09-24: a seven-year contract with Anthropic for $11.6bn, which can be expanded by up to $9bn. Akamai has issued a warrant to Anthropic for up to ~5 % of its shares, about 2 % vesting now.
  - 2026-11-09 and 2026-11-12: a further $2.2bn (up to $2.5bn) of convertibles due 2028 and 2031, after the May issue.
  - The business is turning into a capital-heavy AI cloud funded by convertibles. The three-year history cannot value that.
- Disclosed to the owner: Anthropic is the maker of the model that wrote this note.

## TMUS -- T-Mobile US, price 169.95: OUT (1.10x at the 4 % cap, Q1/Q2/Q4 fail)

- **The machine took net debt of 0.72bn.** The same note as Akamai: only short-term borrowings were read.
- The balance sheet:

  | Item | USD bn | Date |
  |---|---:|---|
  | Long-term debt | 86.3 | 2025-12-31, the last tagged |
  | Finance leases | 2.3 | |
  | Cash | -5.6 | 2026-09-30 |
  | **Net debt** | **~83.0** | |

  Tower obligations are not tagged and not added, which makes the values below generous.
- **Spectrum is left out of capex** (`PaymentsToAcquireIntangibleAssets`). It was 1,010m in 2023, 3,471m in 2024 and 2,568m in 2025, a mean of 2.35bn. For a carrier this is recurring investment, so it is deducted here.
- Values:

  | Case | Growth 2 % | Growth 4 % |
  |---|---:|---:|
  | Net debt 83bn | 181.59 (1.07x) | 223.00 (1.31x) |
  | Net debt 83bn, spectrum deducted | **150.29 (0.88x)** | **186.70 (1.10x)** |

- Q1 (median 8.5 % against 15 %), Q2 and Q4 (ROIIC 8.4 % against 9.5 %) fail. They are information under E168.
- **News:** executive changes (5.02 in March, July, September and October 2026), not read. The earnings and 10-Q of 2026-10-28 were not read either, because the values settle it.

## KHC -- Kraft Heinz, price 25.11: OUT (~1.0x on the 2026 level)

- The machine's net debt is 16.2bn. The debt tags are custom, so it was not verified. About 17.5bn is taken here, with cash of 1.888bn.
- **The Q3 2026 release (2026-11-04):**
  - Organic sales -1.1 % in the quarter.
  - Guidance for 2026:
    - Organic sales: -0.5 % to -1.25 %.
    - Adjusted operating income: **-16 % to -18 %**, as the new CEO, Cahillane, reinvests.
    - Adjusted EPS: 2.07-2.13.
    - FCF conversion: ~110 %.
  - So free cash flow to equity is about 2.7bn in 2026. To the firm it is about 3.4bn, against the machine's mean of 4.26bn for 2023-25.
  - **The separation into two companies is paused.**
- Values with net debt 17.5bn:

  | Level | Growth -1 % | Growth 0 % | Growth +1 % |
  |---|---:|---:|---:|
  | Mean 4.26bn (2023-25) | 26.01 | 29.10 (1.16x) | 33.12 |
  | 2026 level ~3.4bn | 17.76 | **20.22 (0.81x)** | 23.44 |

  At year end the 2026 year replaces 2023 in the mean (4.32, 4.01, ~3.4 → 3.91bn). At 0 % growth that gives about **25.5, or 1.01x**.
- Q2 fails, because operating profit is far below its peak after the impairments. Q3 fails, with net debt 3.8x FCF0. Both are information.
- Revisit at the FY2026 10-K (~February 2027), if the turnaround shows in the cash flow.

## For the machine (information, not a ruling)

In both AKAM and TMUS, "no long-term debt tag: debt read as short-term only" hid the debt. A value pass name that carries that note is not a value. The screen prints the machine's notes only through the status line; this note should go into the report's Note column. Spectrum and other licence purchases (`PaymentsToAcquireIntangibleAssets`) are not in the machine's capex.

**Done in the same pass:** the screen now flags **DEBT UNREAD** on such a line. Of the 28 names printed on 2026-11-14 (the 18 over the bar and the next 10), **8 carry the note**: GM 2.96x, TMUS 1.76x, NVR 1.55x, AKAM 1.44x, DHI 1.30x, PCAR 1.27x, OMC 1.20x and ULTA 0.91x. The fault is in the machine's net-debt read (`tools/backtest/method`), which the news-drop track and the backtests also use. Fixing it changes the backtest's counter, so it is a separate job, offered to the owner and not done here.

**Fixed the same day (owner: "fixa felet ... så att det alltid fungerar").** It was not a regression: the read has been the same since the machine was built for the backtest (2026-10-29). Four faults in `tools/backtest/method.balance_sheet` and one in `vss/history.py`:

1. **Investments were summed across overlapping tags.** AKAM's 2.37bn counted twice. They are now read first-present.
2. **Missing debt tags.** Convertibles (`ConvertibleLongTermNotesPayable` / `...Current`), `NotesPayable`, `LongTermNotesPayable`, `SeniorLongTermNotes` and `OtherLongTermDebtNoncurrent` were not read. They are now.
3. **Debt tagged only in the 10-K.** TMUS states the debt in its 10-Qs in its own elements. The debt is now read at the newest end that tags it, within 400 days, with the cash from that same end.
4. **A stale balance sheet.** PCAR has tagged its cash in its own elements since 2019. A balance sheet older than 400 days now gives no value.
5. **The interest check, which makes the rest hold for any filer.** Where the latest year's interest paid exceeds 8 % of the debt read plus 10m, the debt is UNREAD and no value is struck. GM, NVR, DE, MAR and others state their debt in their own elements.
6. **`vss/history.py` capex (E23 for us-gaap).** PP&E and `PaymentsToAcquireIntangibleAssets` are summed in a year whose PP&E line is tagged, as the engine and the ifrs path already do. TMUS's spectrum is now capex.

Re-valued on the same ranking:

| | Before | After |
|---|---:|---:|
| Valued | 243 | 230 |
| Over 1.18 | 18 | 11 |

- **13 lose their value:**
  - debt UNREAD: DE, NVR, MAR, STX, WDC, TPR, FSLR, EME, BAX;
  - stale balance sheet: MNST, PCAR;
  - the corrected capex turns the value negative: SNPS (FCF0 not positive), RVTY (base not above zero).
- **15 move more than 5 %:**

  | Name | Before | After |
  |---|---:|---:|
  | GM | 2.96 | 1.14 |
  | AKAM | 1.44 | 0.63 |
  | TMUS | 1.76 | 1.07 |
  | OMC | 1.20 | 0.79 |
  | DHI | 1.30 | 1.13 |
  | VST | 0.79 | 0.32 |

  The other 9 (RTX, CAT, TYL, DXCM, VRSN, ZBH, PM, NXPI, PANW) were all under the bar before and after.

The news-drop track and the backtests use the same counter. The backtests already run (BACKTEST-EODHD, NORDIC, A23-A25) used the old read. A rerun belongs on wrez-devour.
