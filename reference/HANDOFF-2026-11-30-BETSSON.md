# HANDOFF 2026-11-30 -- Betsson full strike -- DONE (ddae3cf)

**DONE 2026-11-30 (second session):** base 12.48 EUR = 139.85 SEK, bear 68.58,
bull 202.27 at 97.35 SEK (0.70 of base, bear -30 %). PIPELINE under E141;
next is the owner's `/review BETS-B.ST`. Growth view -3/-9/+1.5 % carries the
case (level reset). Steps below are history.

Owner 2026-11-30: "kör fullständing värdering på bettsson" (and "finns det pengar
att tjäna och det FUNGERAR gör vi det"). Started in a long session; handed to a
fresh one because the rest is careful figure work.

## Why Betsson
- Back on the Nordic screen after c307b6a (vendor debt fix): machine [kept private], but
  that is the 8 % growth cap. By hand ~1.2x (TTM FCF, 0 % growth) to ~1.7x
  (2023-25 mean). Sift: reference/screens/SCREENED-2026-11-30.yaml (CONDITIONAL).
- Watchlist entry (config/watchlist.yaml, BETS-B.ST, line ~1653) is DROPPED
  2026-08-25 on Gate 3's gross-margin band -- a rule struck by E163. Its notes
  hold the August read: gaming-tax share 59 -> 75.5 % of regulated revenue; B2B
  licence revenue 90 -> 51 -> 49m EUR (Turkey enforcement, customer unnamed);
  net cash 136m; Spelinspektionen AML penalty 6.5m SEK upheld 2026-07-02.
- Q3 2026 (2026-10-22): revenue 326.5m EUR (+10 %, organic +8 %), EBIT 46.1
  (66.9), margin 14.1 % (22.6 %); B2B licence income down again.

## Done (this session)
- Sources downloaded via `vss nordic` (Oslo/Nasdaq feed, ids in the manifest):
  FY2025 ESEF zip + PDF, FY2024 ESEF zip, FY2022 ESEF zip (a1), FY2020 AR PDF,
  Q3 2026 interim. (BETS-B.ST_2023-FY ..._a0.pdf is 84 kB = the press release,
  not the AR; FY2024 zip carries 2023 comparatives.)
- LEI 549300W61XW8OFGBG077 added to config/mfn_entities.yaml, checked against
  GLEIF (Betsson AB, SE, 556090-4251).
- `vss esef --ticker BETS-B.ST --draft` -> config/manual/drafts/BETS-B.ST.esef-ixbrl.yaml
  (FY2021-25). NOT merged.

## Next steps (the EVO.ST 2026-11-17 pattern, memory full-valuations-2026-11-17)
1. `vss manual --merge-draft --ticker BETS-B.ST` (backup first; store has
   2025-Q3..2026-Q2 quarters, VERIFIED in August). Annual FY legs are enough
   plus a `roll_forward:` block at 2026-09-30 (Q3 interim).
2. DATA MISSING in the draft, to read off the PDFs with page cites (E149
   re-cite, source: the pdf): FY2025 revenue; SBC, lease liabilities, diluted
   weighted shares and shares point-in-time for FY2023-25; FY2025
   acquisitions_paid. Shares: 142,729,838 total incl. C-shares; treasury
   C 2,747,433 + B ~2.3m (store comments). Betsson reports in EUR, quotes in
   SEK -> E24 `fx:` block in the watchlist as for EVO.
3. History for E143/E144 (six organic years): FY2020 AR PDF + FY2022 zip.
4. Growth view: the OWNER's bear/base/bull, asked before any implied number.
5. `vss strike --ticker BETS-B.ST --dry-run`, show the waterfall; then the
   session writes under E141 (status from DROPPED to WATCH-PRICED / PIPELINE,
   or stays DROPPED with the new reason) and rebuilds `vss queue`.
6. News search before strike (memory news-search-before-strike): Turkey/B2B,
   Latam tax changes, any 2026 acquisitions.
