# The ten names under "att granska", reviewed 2026-11-16

The owner: "kör granska dem alla" (after "kötta in de där att granska alla dem 10 st"). **Decided by the session under E141.** This is not the `/review` walk: no review file carries the owner's words, and `vss review --record` was not run. Every status below is the session's, written on the owner's instruction and recorded in each entry's comment.

Done for each name:
- `vss prepare` (`reports/prepare/<T>-2026-11-16.md`);
- a news and filings scan from 2026-10-20 to 2026-11-16 (EDGAR submissions, RNS/company releases);
- a dry re-strike on the refilled stores, with the ledger age check relaxed for the preview only, so nothing was written.

The new quarters moved no value. The bases are the run records behind `config/queue.yaml`. No ledger needed a new deal for a value, so no record was re-stamped. The ledgers stay dated 2026-10-27, and the next strike refreshes them (E140(4)).

| Name | Close | Base | Base/price | Decision | Why |
|---|---:|---:|---:|---|---|
| LOPE | 120.60 | 135.99 | 1.13 | WATCH-PRICED | Under the bar of 1.18; Q2 fails (information); the bear is floored at zero |
| MEKKO.HE | 9.58 | 9.64 | 1.01 | WATCH-PRICED | Priced at value; Q3 held the guidance; the old 4.2 gate was struck |
| AOS | 64.24 | 64.30 | 1.00 | WATCH-PRICED | China: 81 % sold to CPE (~400m USD, closes H1 2027); re-strike on what remains |
| ACN | 250.49 | 240.32 | 0.96 | WATCH-PRICED | A quality name over its base; catalyst resolved 2026-10-17 |
| ULTA | 660.66 | 608.43 | 0.92 | WATCH-PRICED | The price implies ~9 % growth; cyclical bear of 82 |
| LII | 352.02 | 307.66 | 0.87 | WATCH-PRICED | Q3 cut the 2026 adjusted EPS guide to 21.00-21.50 (from 23-24); the base likely falls on the 10-K |
| CPRT | 31.83 | 26.69 | 0.84 | WATCH-PRICED | ACV Auctions closed 2026-10-16, in the bridge |
| RMV.L | 582.2 GBX | 411 GBX | 0.71 | WATCH-PRICED | Trading update 2026-11-06: revenue growth narrowed to 6-7 %, operating profit at the bottom of 3-5 % |
| ALV | 120.42 | 71.14 | 0.59 | DROPPED | The re-strike stops on an absurd bear (-18.44); Q2 and Q3 fail |
| RKT.L | 5,702 GBX | 3,220 GBX | 0.56 | DROPPED | The store holds one fiscal year, so no E140 record forms; Q3 cut the like-for-like guide to 3.5-4.5 % |

What WATCH-PRICED means here:
- Every one of these entries has no tier, except MEKKO.HE, which keeps tier 2 from 2026-10-27. With no tier, the nightly queue gives a LOOK line at 0.85 x base, which is the sift's 1.18. That line fires only when the price is at least 15 % under the base.
- None of these is a buy today.

DHI is not in this batch. It waits for its FY2026 10-K, then a re-strike, then the review.

Sources: the two subagent reads of 2026-11-16 (EDGAR submissions and 8-K exhibits for LOPE, AOS, ACN, ULTA, LII, CPRT and ALV; company and RNS coverage for MEKKO.HE, RMV.L and RKT.L, from secondary sources where marked).
