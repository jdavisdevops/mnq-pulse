# Trading datasets: where they live and how to use them

Read-only survey from `battop`, 2 Dec 2026 (night, LA time). Nothing was moved, copied or deleted.
Sizes are `du -sh` on `battop`; data on other boxes was not measured from here.

## Rules that bind this layout

- Kalshi is collected on `supertop`. `battop` keeps only the typed websocket archive that `supertop` trimmed.
- Equities vendor files (Massive) live on `batcomputer`. Do not copy them, Kalshi data, Hyperion signals or Brain raw onto `battop`.
- Paperclip stays on `battop` (`~/.paperclip/instances/default`).
- Subscription-only: no paid data plans. The Massive key is the free Stocks Basic tier.

## Massive (formerly Polygon) equities data

| Item | Where | Format | Size | Owner box |
|---|---|---|---|---|
| Grouped daily bars, one file per day | `batcomputer:~/equities/data/massive/days/YYYY-MM-DD.json` | JSON (adjusted, plus `unadjusted` block) | not measured | `batcomputer` |
| Common-stock universe | `batcomputer:~/equities/data/massive/cs/` | per `load_universe` in `research/s15-daytrade-scanner/scan.py` | not measured | `batcomputer` |
| Per-ticker adjusted bars (CS + 30 ETFs) | `batcomputer:~/equities/data/massive/bars/` | Parquet: `date, open, close, dollar_volume, close_unadj` | not measured | `batcomputer` |
| Reference data | `batcomputer:~/equities/data/massive/reference/` | — | not measured | `batcomputer` |

**Export check result (Step 1).** There is no Massive export on `battop`: `~/equities/data/` does not exist here (it is gitignored), and the older path `~/hyperion/signals/data/massive_daily_stocks/` named in `~/equities/docs/plans/2026-10-11-edge-research-plan.md` line 434 is gone. No Hyperion findings on Massive expiry or inventory had been posted to the Hyperion review inbox when this was written. Measuring the export on `batcomputer` needs a session on that box.

**Expiry (from the record, not measured today).** The free key only reaches back a rolling ~2 years. The 10-09 probe found the first entitled date was 2024-10-09 (edge-research plan, line 434–438). Days older than the window cannot be pulled again, so the `days/` files already on `batcomputer` are the only copy of the oldest dates. Joseph declined paid tiers on 10-12: "no I'm not spending $200 on data right now".

**How to use.** Rebuild bars from days: `bin/massive-bars` in `~/equities`, run as a capped job on `batcomputer` (`docs/procedures.md`). Studies pass the dirs as `--data data/massive/cs --data data/massive/bars --data data/massive/reference`.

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
| Hyperion backups | `~/hyperion-backups` | 7.9 GB | dated Aug |

## mnq-pulse (this repo)

No stored dataset. In-memory only. Live news + economic calendar come from Finnhub's free tier. Agents read it with:

```
curl -s https://mnq-pulse.vercel.app/api/feed
```

Shape `{ generatedAt, count, hasApiKey, news[], calendar[] }`, up to 100 items, CDN-cached 60 s. Do not read `/api/news`.

## Open items

1. Measure `batcomputer:~/equities/data/massive/*` (file counts, first/last day, size) from a `batcomputer` session; fill the "not measured" cells.
2. Kalshi owner confirms which `battop` copies beyond `ws_typed` stay.
