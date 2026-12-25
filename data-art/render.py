#!/usr/bin/env python3
"""Render three deterministic SVG studies from the archived MNQ trades file."""

from __future__ import annotations

import argparse
import hashlib
import math
from collections import defaultdict
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

import pyarrow.parquet as pq


INPUT = Path("/home/jdavis/hyperion-backups/tg-archive-2026-06-03/mnq_trades_1m.parquet")
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
BG = "#101826"
INK = "#e9f0f4"
MUTED = "#91a3b3"
CYAN = "#65d3da"
CORAL = "#fa826b"


def svg_start(width: int, height: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'<title>{escape(title)}</title>',
        f'<rect width="100%" height="100%" fill="{BG}"/>',
        f'<text x="40" y="48" fill="{INK}" font-family="sans-serif" font-size="25" font-weight="bold">{escape(title)}</text>',
        f'<text x="40" y="74" fill="{MUTED}" font-family="sans-serif" font-size="12">{escape(subtitle)}</text>',
    ]


def text(x: float, y: float, value: str, size: int = 11, color: str = MUTED, anchor: str = "start") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{color}" font-family="sans-serif" font-size="{size}">{escape(value)}</text>'


def rect(x: float, y: float, width: float, height: float, color: str, opacity: float = 1) -> str:
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{height:.2f}" fill="{color}" opacity="{opacity:.3f}"/>'


def finish(parts: list[str], path: Path) -> None:
    path.write_text("\n".join(parts + ["</svg>", ""]), encoding="utf-8")


def session(rows: list[tuple], out: Path, subtitle: str) -> None:
    cells = defaultdict(lambda: [0, 0])
    for ts, buy, sell, _ in rows:
        cell = cells[(ts.weekday(), ts.hour)]
        cell[0] += buy + sell
        cell[1] += 1
    values = [math.log1p(v / n) for v, n in cells.values()]
    maximum = max(values)
    parts = svg_start(1000, 400, "MNQ / session heat", subtitle)
    x0, y0, dx, dy = 92, 108, 36, 35
    for day in range(7):
        parts.append(text(80, y0 + day * dy + 23, WEEKDAYS[day], anchor="end"))
        for hour in range(24):
            volume, count = cells.get((day, hour), (0, 0))
            strength = math.log1p(volume / count) / maximum if count else 0
            parts.append(rect(x0 + hour * dx, y0 + day * dy, 31, 29, CYAN, 0.08 + 0.92 * strength if count else 0.04))
    for hour in range(0, 24, 3):
        parts.append(text(x0 + hour * dx + 15, 370, f"{hour:02d}", anchor="middle"))
    parts.append(text(40, 394, "Mean contracts per observed minute · logarithmic color · source timestamp hour"))
    finish(parts, out)


def profile(rows: list[tuple], out: Path, subtitle: str) -> None:
    bins = 54
    prices = [price for _, _, _, price in rows if price is not None]
    low, high = min(prices), max(prices)
    step = (high - low) / bins
    buys = [0] * bins
    sells = [0] * bins
    for _, buy, sell, price in rows:
        if price is None:
            continue
        index = min(bins - 1, int((price - low) / step))
        buys[index] += buy
        sells[index] += sell
    scale = max(max(buys), max(sells))
    parts = svg_start(1000, 780, "MNQ / price and flow", subtitle)
    center, top, dy = 500, 106, 11
    for index in range(bins - 1, -1, -1):
        y = top + (bins - 1 - index) * dy
        left = 330 * buys[index] / scale
        right = 330 * sells[index] / scale
        parts.append(rect(center - left, y, left, 8, CYAN, 0.88))
        parts.append(rect(center, y, right, 8, CORAL, 0.88))
        if index % 9 == 0:
            parts.append(text(93, y + 7, f"{low + (index + 0.5) * step:,.0f}"))
    parts.append(rect(center - 0.5, top - 4, 1, bins * dy + 6, INK, 0.5))
    parts.append(text(42, 727, "BUY VOLUME", color=CYAN))
    parts.append(text(850, 727, "SELL VOLUME", color=CORAL))
    parts.append(text(40, 757, "Volume by one-minute VWAP price bin · 54 equal-width bins · all source rows"))
    finish(parts, out)


def texture(rows: list[tuple], out: Path, subtitle: str) -> None:
    by_day = defaultdict(lambda: [0, 0])
    for ts, buy, sell, _ in rows:
        day = by_day[ts.date()]
        day[0] += buy
        day[1] += sell
    first = min(by_day)
    monday = date.fromordinal(first.toordinal() - first.weekday())
    weeks = 1 + (max(by_day).toordinal() - monday.toordinal()) // 7
    cell = 12
    width = max(980, 100 + weeks * cell)
    parts = svg_start(width, 295, "MNQ / weekly flow texture", subtitle)
    x0, y0 = 78, 109
    for day, (buy, sell) in sorted(by_day.items()):
        week = (day.toordinal() - monday.toordinal()) // 7
        imbalance = (buy - sell) / (buy + sell)
        strength = min(1, abs(imbalance) * 7)
        parts.append(rect(x0 + week * cell, y0 + day.weekday() * 18, 10, 15, CYAN if imbalance >= 0 else CORAL, 0.15 + 0.85 * strength))
    for weekday in range(7):
        parts.append(text(66, y0 + weekday * 18 + 12, WEEKDAYS[weekday], anchor="end"))
    for week in range(0, weeks, 8):
        label_day = date.fromordinal(monday.toordinal() + 7 * week)
        parts.append(text(x0 + week * cell, 252, label_day.strftime("%Y-%m")))
    parts.append(text(40, 282, "Daily (buy - sell) / (buy + sell) · cyan buy-heavy · coral sell-heavy · blank days have no rows"))
    finish(parts, out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    table = pq.read_table(args.input, columns=["timestamp", "buy_volume", "sell_volume", "vwap_trade"])
    rows = list(zip(*(table[column].to_pylist() for column in table.column_names)))
    if not rows:
        raise ValueError("input has no rows")
    if any(ts is None or buy is None or sell is None for ts, buy, sell, _ in rows):
        raise ValueError("required columns contain nulls")
    digest = hashlib.sha256(args.input.read_bytes()).hexdigest()
    dates = [row[0] for row in rows]
    subtitle = f"{len(rows):,} archived one-minute rows · {min(dates):%Y-%m-%d} to {max(dates):%Y-%m-%d} · source time (zone unspecified)"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, render in (("session-heat.svg", session), ("price-flow.svg", profile), ("weekly-texture.svg", texture)):
        path = args.output_dir / name
        render(rows, path, subtitle)
        print(f"{path} {path.stat().st_size} bytes sha256={hashlib.sha256(path.read_bytes()).hexdigest()}")
    print(f"input_rows={len(rows)} input_sha256={digest}")


if __name__ == "__main__":
    main()
