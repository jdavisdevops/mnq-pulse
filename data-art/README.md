# MNQ data art, archived trades

Three small visual prototypes from one read-only archived MNQ trades file on `battop`. These describe the archive, not a trading signal. Source timestamps are naive in the Parquet schema; the source time zone is not documented, so hour and weekday labels are not converted to Los Angeles time.

## Pinned input

| Input | Rows | Source timestamp range | SHA-256 |
|---|---:|---|---|
| `/home/jdavis/hyperion-backups/tg-archive-2026-06-03/mnq_trades_1m.parquet` | 320,485 | 2025-04-30 19:00 to 2026-06-01 08:32, zone unspecified | `6796ff3bccaf585d242a21604943331f072b2362d2e98b4ec0b05eb402bf6f61` |

The columns used are `timestamp`, `buy_volume`, `sell_volume`, and `vwap_trade`. No source file is changed or copied. The input location and layout come from `/home/jdavis/mnq-pulse/docs/DATASETS.md`, checked against the file on 4 Dec 2026.

## Reproduce

The existing `/home/jdavis/hyperion/.venv/bin/python` has `pyarrow 24.0.0`. From any directory:

```bash
/home/jdavis/hyperion/.venv/bin/python /home/jdavis/mnq-pulse/data-art/render.py --input /home/jdavis/hyperion-backups/tg-archive-2026-06-03/mnq_trades_1m.parquet --output-dir /home/jdavis/mnq-pulse/data-art
```

`render.py` is the script for each prototype and writes all three outputs in one run:

| Output | What it shows | SHA-256 |
|---|---|---|
| `session-heat.svg` | Mean contracts per observed minute by source weekday and hour, logarithmic color | `643bc04af537694892c447f46e08ba818812b81217073f9200b7630bc42c05ac` |
| `price-flow.svg` | Buy and sell contracts in 54 equal-width one-minute VWAP price bins | `dd7d90dd28fbeb412673e32c8c807aff160acc6b9b6d872dc8de129131a231f7` |
| `weekly-texture.svg` | Daily buy/sell volume imbalance by calendar week and source weekday | `420326d3508b6129bea7f8432202c543eb43dfcc9a5981dd7fdeee23b6f83fce` |

The chart code uses fixed colors, dimensions, ordering, and SVG text; it has no network calls or randomness. All rows are used. Blank calendar cells mean the file has no row for that date. The output file sizes are 17,438, 11,310, and 31,086 bytes, respectively.
