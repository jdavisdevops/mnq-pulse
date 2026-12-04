#!/usr/bin/env python3
"""Render three session-structure SVGs from the pinned MNQ trades archive."""

from __future__ import annotations

import argparse
import hashlib
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median, quantiles

import pyarrow
import pyarrow.parquet as pq

from render import INPUT, CORAL, CYAN, INK, finish, rect, svg_start, text

SOURCE_SHA256 = "6796ff3bccaf585d242a21604943331f072b2362d2e98b4ec0b05eb402bf6f61"
SOURCE_ROWS = 320_485
MINUTES = 16 * 60
MIDPOINT = 8 * 60
RETURN_START = MIDPOINT + 30
GRID = "#344658"
GOLD = "#f1c982"


def complete_days(rows):
    """Keep the same complete weekday clock blocks for prices and volume."""
    by_date = defaultdict(dict)
    timestamps = set()
    invalid = 0
    for ts, buy, sell, vwap in rows:
        if ts is None or ts.tzinfo or ts.second or ts.microsecond or ts in timestamps:
            raise ValueError(f"expected a unique, naive minute timestamp: {ts!r}")
        timestamps.add(ts)
        if (buy is None or sell is None or buy < 0 or sell < 0 or buy + sell <= 0
                or vwap is None or not math.isfinite(vwap) or vwap <= 0):
            invalid += 1
            continue
        minute = ts.hour * 60 + ts.minute
        if ts.weekday() < 5 and minute < MINUTES:
            by_date[ts.date()][minute] = (buy + sell, vwap)
    return {
        day: [minutes[i] for i in range(MINUTES)]
        for day, minutes in sorted(by_date.items())
        if len(minutes) == MINUTES
    }, invalid


def path(points, *, fill="none", stroke="none", width=1):
    coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    return f'<polyline points="{coords}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'


def volume_shape(days, subtitle):
    shares = []
    for day in days:
        total = sum(volume for volume, _ in day)
        shares.append([
            100 * sum(volume for volume, _ in day[i:i + 60]) / total
            for i in range(0, MINUTES, 60)
        ])
    hours = list(zip(*shares))
    bands = [quantiles(values, n=4, method="inclusive") for values in hours]
    ceiling = 5 * math.ceil(max(q3 for _, _, q3 in bands) / 5)
    x = lambda hour: 96 + 50 * (hour + 0.5)
    y = lambda percent: 400 - 260 * percent / ceiling
    parts = svg_start(960, 500, "MNQ / The shape of recorded volume", subtitle)
    parts.append(text(40, 108, "Share of each day's 00:00–16:00 recorded buy + sell volume (%)", 13, INK))
    for percent in range(0, ceiling + 1, 5):
        parts.append(path([(96, y(percent)), (896, y(percent))], stroke=GRID))
        parts.append(text(82, y(percent) + 4, str(percent), anchor="end"))
    top = [(x(i), y(q3)) for i, (_, _, q3) in enumerate(bands)]
    bottom = [(x(i), y(q1)) for i, (q1, _, _) in enumerate(bands)]
    parts.append(path(top + bottom[::-1] + top[:1], fill="#274a59"))
    centers = [(x(i), y(q2)) for i, (_, q2, _) in enumerate(bands)]
    parts.append(path(centers, stroke=CYAN, width=3))
    for i, (cx, cy) in enumerate(centers):
        parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="3" fill="{CYAN}"/>')
        parts.append(text(cx, 426, f"{i:02d}:00", anchor="middle"))
    parts.append(text(40, 472, "Line: median share  ·  Band: middle 50% of days  ·  Labels mark the start of each hour", 13))
    return parts


def range_pairs(days, subtitle):
    pairs = []
    for day in days:
        scale = 10_000 / day[0][1]
        ranges = []
        for block in (day[:MIDPOINT], day[MIDPOINT:]):
            prices = [price for _, price in block]
            ranges.append((max(prices) - min(prices)) * scale)
        pairs.append(tuple(ranges))
    tick = 25 * max(1, math.ceil(max(max(pair) for pair in pairs) / 150))
    ceiling = 6 * tick
    plot = 400
    x = lambda value: 104 + plot * value / ceiling
    y = lambda value: 540 - plot * value / ceiling
    parts = svg_start(960, 645, "MNQ / Two halves of the source day", subtitle)
    parts.append(text(40, 108, "08:00–16:00 minute VWAP span (bp)", 13, INK))
    for value in range(0, ceiling + 1, tick):
        parts.append(path([(x(0), y(value)), (x(ceiling), y(value))], stroke=GRID))
        parts.append(path([(x(value), y(0)), (x(value), y(ceiling))], stroke=GRID))
        parts.append(text(90, y(value) + 4, str(value), anchor="end"))
        parts.append(text(x(value), 563, str(value), anchor="middle"))
    parts.append(path([(x(0), y(0)), (x(ceiling), y(ceiling))], stroke=INK))
    for early, late in pairs:
        parts.append(f'<circle cx="{x(early):.2f}" cy="{y(late):.2f}" r="3.4" fill="{GOLD}" fill-opacity=".64"/>')
    parts.append(text(104, 598, "00:00–08:00 minute VWAP span (bp)", 13, INK))
    parts.append(text(559, 205, "The diagonal marks equal spans.", 15, INK))
    parts.append(text(559, 235, "Each dot represents one weekday.", 13))
    parts.append(text(559, 282, f"Median, 00:00–08:00: {median(a for a, _ in pairs):.1f} bp", 13))
    parts.append(text(559, 309, f"Median, 08:00–16:00: {median(b for _, b in pairs):.1f} bp", 13))
    parts.append(text(559, 356, "Both spans use that day's 00:00 VWAP", 13))
    parts.append(text(559, 377, "as the basis-point reference.", 13))
    return parts


def return_curve(days):
    hits = Counter()
    for day in days:
        reference = day[MIDPOINT][1]
        low, high = reference * 0.9999, reference * 1.0001
        for minute in range(RETURN_START, MINUTES):
            if low <= day[minute][1] <= high:
                hits[minute] += 1
                break
    count = 0
    series = []
    for minute in range(RETURN_START, MINUTES):
        count += hits[minute]
        series.append(count)
    return series


def return_timing(days, subtitle):
    counts = return_curve(days)
    x = lambda minute: 96 + (minute - RETURN_START) * 800 / (MINUTES - RETURN_START)
    y = lambda share: 400 - 260 * share / 100
    parts = svg_start(960, 530, "MNQ / Returning to the 08:00 reference", subtitle)
    parts.append(text(40, 108, "Cumulative share of days within 1 bp of the 08:00 minute VWAP (%)", 13, INK))
    for share in range(0, 101, 20):
        parts.append(path([(96, y(share)), (896, y(share))], stroke=GRID))
        parts.append(text(82, y(share) + 4, str(share), anchor="end"))
    points = [(x(RETURN_START), y(0))]
    previous = 0
    for minute, count in enumerate(counts, RETURN_START):
        if count != previous:
            points.extend([(x(minute), y(100 * previous / len(days))),
                           (x(minute), y(100 * count / len(days)))])
            previous = count
    points.append((x(MINUTES), y(100 * previous / len(days))))
    parts.append(path(points + [(x(MINUTES), y(0))], fill="#493139"))
    parts.append(path(points, stroke=CORAL, width=3))
    for minute in (RETURN_START, *range(9 * 60, MINUTES + 1, 60)):
        parts.append(text(x(minute), 426, f"{minute // 60:02d}:{minute % 60:02d}", anchor="middle"))
    parts.append(text(40, 469, f"{counts[-1]:,} of {len(days):,} days had a match from 08:30 through 15:59.", 14, INK))
    parts.append(text(40, 496, "Every eligible day stays in the denominator. Minutes before 08:30 are outside the search.", 13))
    return parts


def digest(file):
    return hashlib.file_digest(file, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent / "round-3")
    args = parser.parse_args()

    if pyarrow.__version__ != "24.0.0":
        raise ValueError(f"expected PyArrow 24.0.0, got {pyarrow.__version__}")
    with args.input.open("rb") as source:
        if digest(source) != SOURCE_SHA256:
            raise ValueError("input SHA-256 differs from the archive pin")
        source.seek(0)
        columns = ["timestamp", "buy_volume", "sell_volume", "vwap_trade"]
        table = pq.read_table(source, columns=columns)
        source.seek(0)
        if digest(source) != SOURCE_SHA256 or table.num_rows != SOURCE_ROWS:
            raise ValueError("input changed during the read or has an unexpected row count")

    timestamps = table["timestamp"].to_pylist()
    sessions, invalid = complete_days(zip(timestamps, *(table[c].to_pylist() for c in columns[1:])))
    if len(sessions) < 2:
        raise ValueError("at least two complete sessions are required")
    days = list(sessions.values())
    subtitle = (f"{len(days):,} complete weekdays · {min(sessions)} to {max(sessions)} "
                "· source clock, zone unspecified")
    print(f"archive_rows={table.num_rows} sha256={SOURCE_SHA256} "
          f"archive_window={min(timestamps)} to {max(timestamps)} invalid_rows={invalid}")
    print(f"observed_weekdays={len({ts.date() for ts in timestamps if ts.weekday() < 5})} "
          f"eligible_days={len(days)} eligible_rows={len(days) * MINUTES} "
          f"eligible_window={min(sessions)} to {max(sessions)} "
          f"matched_days={return_curve(days)[-1]}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, render in (
        ("hourly-volume-share.svg", volume_shape),
        ("paired-vwap-ranges.svg", range_pairs),
        ("vwap-return-timing.svg", return_timing),
    ):
        output = args.output_dir / name
        finish(render(days, subtitle), output)
        with output.open("rb") as file:
            print(f"{output.name} {output.stat().st_size} bytes sha256={digest(file)}")


if __name__ == "__main__":
    main()
