# MNQ session structure

These three historical views use the same 192 complete archive weekdays. The clocks printed on the images are the archive's source clock.

| Image | What it shows |
|---|---|
| `hourly-volume-share.svg` | Where recorded volume concentrates within each day. Divide each hour's recorded buy plus sell volume by its day's 00:00–16:00 total. Plot the median and 25th–75th percentiles across dates, giving each date equal weight. Round 1's heat strip averaged absolute volume per observed minute by weekday and hour. |
| `paired-vwap-ranges.svg` | How much minute VWAP varied in each of two equal eight-hour blocks on the same date. Each span is maximum minus minimum minute VWAP divided by that date's 00:00 VWAP, in basis points. The diagonal marks equal spans. Median spans were 56.6 bp and 108.2 bp, respectively. The earlier art did not measure within-day price spans. |
| `vwap-return-timing.svg` | When minute VWAP first came within ±1 bp of the same day's 08:00 minute VWAP during the 08:30–15:59 scan. The curve accumulates first matches minute by minute, keeping all eligible dates in its denominator. There were 132 matches out of 192 dates. Round 2 mapped row availability. This view measures the timing of observed prices relative to a reference. |

## Source and filters

The same Tradeguide archived MNQ trades Parquet used in [round 1](/DAV/issues/DAV-289#document-data-art) was read in place on BatTop. [Round 2](/DAV/issues/DAV-320#document-data-art) established that the smaller OHLCV archive is sparse. The [MNQ data audit](/DAV/issues/DAV-382#document-mnq-minute-aggs-quality-audit) documents missing minutes and contract seams in the separate SuperTop continuous series. This run uses only the round 1 archive.

- Input path on BatTop: `/home/jdavis/hyperion-backups/tg-archive-2026-06-03/mnq_trades_1m.parquet`
- SHA-256: `6796ff3bccaf585d242a21604943331f072b2362d2e98b4ec0b05eb402bf6f61`
- Full archive: 320,485 rows, April 30, 2025 at 19:00 through June 1, 2026 at 08:32, source clock.
- Read `timestamp`, `buy_volume`, `sell_volume`, and `vwap_trade`. Require unique timestamps on the minute grid, nonnegative buy and sell volumes with positive combined volume, and finite positive minute VWAP. The validation excluded 17,468 rows, all with null VWAP.
- Keep weekdays with all 960 valid minute rows from 00:00 through 15:59. Of 266 weekdays with any raw rows, 192 qualify. That gives 184,320 minute rows and eligible dates from May 1, 2025 through March 5, 2026. There is no fill-forward or imputation.

## Caveats

The archive has no documented time zone or contract ID. The two clock blocks are analytical windows, so exchange session boundaries, holidays, daylight saving adjustments, and contract rolls are unverified for this file. A within-day roll or feed seam could still widen a span. Complete-day selection favors dates with dense capture, and the results describe that retained cohort. Minute VWAP compresses trades into one average per minute. The span and match are properties of those averages. Use these charts for historical description only.

## Reproduce on BatTop

From the checkout root, with the existing CPython 3.13.16 and PyArrow 24.0.0 environment:

```bash
/home/jdavis/hyperion/.venv/bin/python -B data-art/render_session.py
```

The renderer reuses the round 1 SVG helpers, checks the input hash before and after reading, and writes the three files to `data-art/round-3/`. It uses all qualifying dates in sorted order and has no random sampling.

| Output | Bytes | SHA-256 |
|---|---:|---|
| `hourly-volume-share.svg` | 5,615 | `53a7c6942d291bbe99446dda716aaea9ab398ed918fd528035feb953a2ca282c` |
| `paired-vwap-ranges.svg` | 19,194 | `93092b18f178d057d827bc4598dc2bb4a0992a4947086976967a347ea01528f9` |
| `vwap-return-timing.svg` | 7,224 | `41a78a06cf6bfa069797c441416d33818e422db7217919603e226998587c460a` |
