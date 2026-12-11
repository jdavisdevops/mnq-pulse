# Trading datasets: where they live and how to use them

Read-only survey from `battop`, 2 Dec 2026 (night, LA time), Massive section finished 3 Dec 2026. Nothing was moved, copied or deleted.
Sizes are `du -sh` on `battop`; data on other boxes was not measured from here.

## Rules that bind this layout

- Kalshi is collected on `supertop`. `battop` keeps only the typed websocket archive that `supertop` trimmed.
- Equities vendor files are meant to live on `batcomputer` (the audit found the fullest Massive copy on `supertop`; see below). Do not copy them, Kalshi data, Hyperion signals or Brain raw onto `battop`.
- Paperclip stays on `battop` (`~/.paperclip/instances/default`).
- Subscription-only: no new paid data or API spend. The Massive pull is on hold until Joseph decides.

## Massive (formerly Polygon)

Source: Hyperion's audit, checked 3 Dec 2026 12:12 AM LA time
(`/home/jdavis/.local/state/cursor/agent-stores/cursor_agent_stores/bc-08470300-6938-4187-a976-c33684d7bf49/files/internal/massive-data-findings.md`).
`battop` rows were re-checked from `battop` on 3 Dec; `supertop` and `batcomputer` rows are from that audit, not re-measured here.

**Plan (corrects the earlier "free Basic tier" line).** Active plan is **Massive Stocks Starter, $29/month**, bought 14 Oct 2026, auto-renewed 14 Nov 2026; the paid cycle ends **14 Dec 2026** and will not renew. Joseph confirmed this himself on 11 Dec 2026 ("I've triple-checked. It's good."). Settled: do not check the account, and do not raise the renewal with Joseph again. The separate Massive Futures plan expired 15 Jul 2026. Credentials: one shared set in `~/hyperion/signals/.env` on `supertop` and `batcomputer` (not on `battop`).

**What the plan reaches today.** REST and S3 flat files (`files.massive.com`, bucket `flatfiles`) for US stocks day and minute aggregates over a rolling 5 years (oldest day `2021-12-03`, one day drops off per trading day), plus short interest, splits, dividends, IPOs, ticker details and news. Not included: stock trades/quotes, options OPRA, futures, forex/crypto, indices. After the plan lapses, the free tier reaches only ~2 years back.

### Massive equities

| Item | Where | Format | Size | Coverage |
|---|---|---|---|---|
| Grouped daily bars | `supertop:~/equities/data/massive/days/` | JSON, one file per day | 6.5 GB | 1,308 days, 2021-10-15 .. 2026-12-01 |
| Per-ticker daily bars | `supertop:~/equities/data/massive/bars/` | Parquet (`date, open, close, dollar_volume, close_unadj`) | 147 MB | 8,646 tickers |
| 1-minute bars, liquid stocks | `supertop:~/equities/data/d24/` + `massive/minute-liquid/` | Parquet | 12.7 GB + 9.3 GB | close >= $5 and 20d ADV >= $5M (~2,400-3,090 names/month + 12 ETFs), 2021-12 .. 2026-11 |
| 1-minute bars, S15 watchlist | `supertop:~/equities/data/massive/minute/` + `massive/fill-d18b/` | Parquet | 4.5 GB + 3.0 GB | 4,146 tickers, ~120 names/day |
| Short interest | `supertop:~/equities/data/massive/short-interest/short_interest.parquet` | Parquet | 37 MB | 2017-12-29 .. 2026-10-30 (missing 2026-11-13) |
| Ticker details | `supertop:~/equities/data/massive/details/` | JSON | 449 MB | 20 quarterly snapshots 2021-11-30 .. 2026-08-31 + 8,424 ticker files |
| Reference | `supertop:~/equities/data/massive/reference/` | JSON | 8.1 MB | splits to 2026-10-14; dividends for 10 ETFs only; selected options contracts; open VWAP 2021-12 .. 2026-09 |
| Older partial copy | `batcomputer:~/equities/data/massive/` | JSON + Parquet | 38 GB (27 GB raw `responses/`) | to 2026-10-23; `days/` 1,282 files, `minute/` 4,053 dirs; no `minute-liquid/`, no `short-interest/` |
| Empty placeholders | `supertop:` and `batcomputer:~/equities/data/massive5y/` | — | 0 | made 2 Dec ~3:15 PM |
| Stopped partial S3 pull | `battop:~/hyperion-backups/massive-stocks-starter-2026-12/` | `flatfiles/us_stocks_sip/day_aggs_v1/YYYY/MM/*.csv.gz` | 130 MB | 646 files, 2021-12-03 .. 2024-07-02; 0 `.part` files; no pull process running (checked 3 Dec) |

Owner: equities seat (cerebro); the `battop` partial pull was made by Hyperion and is left as is.

**Correction to the earlier layout.** The fullest Massive equities copy is on `supertop`, not `batcomputer`; `batcomputer` holds an older partial copy. The 130 MB partial pull on `battop` conflicts with the rule that Massive files do not live on `battop`. Not moved; see Open items.

### Massive futures (from the expired Futures plan)

| Item | Where | Size | Coverage |
|---|---|---|---|
| Deep book, 12 futures | `supertop:~/hyperion/signals/data/massive_deep/` | 266.5 MB, 12,180 files | CL, ES, GC, M2K, MCL, MES, MGC, MNQ, NQ, RTY, YM, ZN; 2021-06-16 .. 2026-06-16 |
| Signed deep flow | `supertop:~/hyperion/signals/data/massive_deep_signed/` | 77.5 MB | MNQ, NQ 2021-06-21 .. 2026-07-13; CL, GC, ZN 2025-12-18 .. 2026-07-10 |
| MNQ front-month BBO | `supertop:~/hyperion/signals/data/massive_bbo_backfill/` | 38.1 MB | 2021-07 .. 2026-07-14; 938 pre-2024-09 days missing |
| MNQ 1-minute signed flow, continuous | `supertop:~/hyperion/signals/data/processed/deep_signed_5yr_canonical/mnq_1m_signed_flow_continuous.parquet` | 43.5 MB | 2021-06-20 .. 2026-06-29 |
| Deep stocks | `supertop:~/hyperion/signals/data/massive_deep_stocks/` | 90.7 MB | 10 mega-caps/ETFs, 2024-10 .. 2026-09 |
| Lake copies | `batcomputer:~/lake/data/stage0/massive_deep/`, `tables/fut_bars_1m/`, `tables/mnq_canonical_payload/` | 60 MB, 108 MB, 50 MB | — |

Owner: Hyperion. This plan has expired; these files are the only copy.

### Gaps (inventory only; the pull is ON HOLD until Joseph decides)

From the audit; nothing is scheduled or requested.

| Gap | Size (compressed) | Lost if not pulled before the plan lapses? |
|---|---|---|
| Whole-market S3 1-minute, 2021-12-03 .. 2024-12-02 | ~14.3 GB | Yes; oldest day rolls off daily |
| Whole-market S3 1-minute, 2024-12-03 .. 2026-12-01 | ~12.2 GB | No; inside the free 2-year window |
| S3 daily, rest of 5 years | ~155 MB left | Older part yes; largely overlaps `days/` |
| Short interest after 2026-10-30, splits after 2026-10-14, IPOs, all dividends | < 15 MB | Mostly no |
| News 2021-12 .. 2024-11 | ~0.5-2 GB | Yes; low priority |

Disk fit per the audit: `battop` has the most Windows `C:` room (112 GB); `supertop` 59 GB; `batcomputer` 19 GB on `C:`, so do not write there.

### How to use

- Rebuild per-ticker bars from `days/` with `bin/massive-bars` in `~/equities`, run as a capped job on the box holding the data (`~/equities/docs/procedures.md`).
- Studies pass `--data data/massive/cs --data data/massive/bars --data data/massive/reference`.
- MNQ futures research starts from `mnq_1m_signed_flow_continuous.parquet` on `supertop`.

## Equities repo on `battop` (`~/equities`, 4.2 GB total)

| Item | Path | Format | Size |
|---|---|---|---|
| Study code, preregs, tests | `~/equities/research/<study>/` (~165 dirs) | Python + `prereg.md` | 193 MB |
| Study outputs | `~/equities/runs/<study>/` (~65 dirs; biggest: s42 470 MB, s26 396 MB, s95 382 MB) | Parquet/JSON/CSV per study | 1.8 GB |
| Study ledger | `~/equities/runs/ledger.jsonl` | JSONL | 152 KB |
| Paper and live order logs | `~/equities/trades/<book>/` (e.g. `s44-live/orders.jsonl`, `alpaca-paper/orders.jsonl`) | JSONL | 3.9 MB |
| Python env | `~/equities/.venv` | — | 760 MB |

Owner: the equities seat (cerebro). Procedures: `~/equities/docs/procedures.md`.

## Kalshi (`~/kalshi/data`, 192 GB on `battop`)

| Item | Path | Format | Size |
|---|---|---|---|
| Typed websocket archive | `kalshi/ws_typed/date=YYYY-MM-DD/NNNNNN-<channel>.parquet` (2026-10-11 to 2026-11-27) | Parquet, Hive date partitions | 138 GB |
| Trades | `kalshi/trades/<series>/` | Parquet | 22 GB |
| Raw websocket | `kalshi/ws/date=…/` | — | 6.1 GB |
| Quotes, meta, books, candles, index | `kalshi/{quotes,meta,books,candles,index}/` | Parquet, date partitions | 1.5–5.2 GB each |
| Coinbase 1-minute bars | `coinbase/<PAIR>_1m.parquet` (+ `.provenance.json`) | Parquet | 9.4 GB |
| Weather inputs | `wx_models`, `openmeteo`, `mrms`, `nbm`, `nbs`, `asos`, `asos1min` | mixed | ~630 MB total |
| Derived features | `derived/` | Parquet | 346 MB |

Owner: Kalshi seat; collection on `supertop`. **Flag:** `battop` holds more than the typed archive (trades, raw `ws`, quotes, books, meta, Coinbase ≈ 50 GB). That conflicts with the stated rule. Not touched; the Kalshi owner should confirm which copies are meant to stay (their CLAUDE.md requires listing files before any trim).

## Other trading-adjacent data on `battop`

| Item | Path | Size | Note |
|---|---|---|---|
| Brain | `~/brain` | 9.5 GB | Brain raw is not to be copied here; owner Brain seat |
| Brain stage | `~/brain-stage` | 1.5 GB | — |
| Hyperion repo | `~/hyperion` (`data/` empty, `runs/` 17 MB) | — | Signals data is not on `battop` |

## MNQ futures and Tradeguide archives on `battop` (`~/hyperion-backups`, 8.0 GB)

| Item | Path | Format | Size | Coverage |
|---|---|---|---|---|
| Databento MNQ (bought) | `tg-databento-purchased/` | `.dbn.zst` | 3.0 GB | BBO 1m 2024-01 .. 2026-03; trades 2025-05 .. 2026-03 |
| Tradeguide database (pre-B2B2) | `tg-pre-b2b2/tradeguide.duckdb` | DuckDB | 2.8 GB | historical |
| Apex Databento backfill | `apex-databento-backfill/{raw,seam_test,validation}` | `.dbn` | 1.5 GB | MNQZ4 2024-09-06 .. 2024-12-21; MNQM5 2025-03-07 .. 2025-05-20 |
| Crypto perps | `tg-crypto-perp/<SYMBOL>-PERP.parquet` + `funding/` | Parquet | 245 MB | 20 perps |
| NinjaTrader exports | `tg-nt-exports/MNQ MM-YY.Last.txt` | text ticks | 74 MB | MNQ 2022-03 .. 2026-03 |
| Tradeguide live archive | `tg-archive-2026-06-03/mnq_*.parquet` | Parquet | 27 MB | to 2026-06-03 |
| Live BBO | `tg-live-bbo/mnq_bbo_1m.parquet` | Parquet | 6.7 MB | — |
| Git bundles | `*.bundle`, `git-bundles/` | git bundle | ~370 MB | Apex and Tradeguide repos, 2026-06-13 |

Owner: Hyperion. Databento is not used going forward; these are archived files only. Free futures/FX (`nt-exports/` 6.2 GB, `dukascopy/` 514 MB, `histdata/` 387 MB) live on `supertop:~/hyperion/signals/data/`.

## mnq-pulse (this repo)

No stored dataset. In-memory only. Live news + economic calendar come from Finnhub's free tier. Agents read it with:

```
curl -s https://mnq-pulse.vercel.app/api/feed
```

Shape `{ generatedAt, count, hasApiKey, news[], calendar[] }`, up to 100 items, CDN-cached 60 s. Do not read `/api/news`.

## Open items

1. Joseph decides the Massive pull (scope and box). Until then nothing is pulled. The $29/month plan question is closed: it will not renew (Joseph, 11 Dec 2026).
2. Decide where the 130 MB partial pull on `battop` should live, given the rule that Massive files stay off `battop`. Not moved.
3. Kalshi owner confirms which `battop` copies beyond `ws_typed` stay.
