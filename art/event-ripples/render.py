#!/usr/bin/env python3
"""World events as ripples in a flowing MNQ field.

The river is two years of Nasdaq-100 futures: value as luminance, signed
volume as warmth, volatility as torn edges. Public events are impulses.
Sentiment is the session's own return, not a headline's adjective.

Requires numpy, pandas, pyarrow, and ffmpeg on PATH.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PARQUET = (
    "/home/jdavis/hyperion/signals/data/processed/"
    "deep_signed_5yr_canonical/mnq_1m_signed_flow_continuous.parquet"
)

# Decision day is the second day of each meeting, from the Federal Reserve
# calendar (federalreserve.gov/monetarypolicy/fomccalendars.htm, read 2026-12-01).
# Other dates are public record; see README.
NAMED: list[tuple[str, str, str]] = [
    ("2024-11-06", "geopolitical", "US presidential election"),
    ("2024-11-07", "fomc", "FOMC decision"),
    ("2024-12-18", "fomc", "FOMC decision"),
    ("2025-01-20", "geopolitical", "US presidential inauguration"),
    ("2025-01-27", "sentiment", "DeepSeek risk shock"),
    ("2025-01-29", "fomc", "FOMC decision"),
    ("2025-03-19", "fomc", "FOMC decision"),
    ("2025-04-02", "geopolitical", "Liberation Day tariffs"),
    ("2025-04-09", "geopolitical", "90-day tariff pause"),
    ("2025-05-07", "fomc", "FOMC decision"),
    ("2025-05-12", "geopolitical", "US-China tariff truce"),
    ("2025-05-28", "geopolitical", "Trade court blocks IEEPA tariffs"),
    ("2025-06-18", "fomc", "FOMC decision"),
    ("2025-07-30", "fomc", "FOMC decision"),
    ("2025-08-29", "geopolitical", "Appeals court tariff ruling"),
    ("2025-09-17", "fomc", "FOMC decision"),
    ("2025-10-29", "fomc", "FOMC decision"),
    ("2025-12-10", "fomc", "FOMC decision"),
    ("2026-01-28", "fomc", "FOMC decision"),
    ("2026-02-20", "geopolitical", "Supreme Court strikes down IEEPA tariffs"),
    ("2026-03-18", "fomc", "FOMC decision"),
    ("2026-04-29", "fomc", "FOMC decision"),
    ("2026-06-17", "fomc", "FOMC decision"),
    ("2026-07-29", "fomc", "FOMC decision"),
    ("2026-09-16", "fomc", "FOMC decision"),
    ("2026-10-28", "fomc", "FOMC decision"),
]

WINDOW_START = "2024-11-05"
WINDOW_END = "2026-11-10"
POS = np.array([1.00, 0.74, 0.28], dtype=np.float32)
NEG = np.array([0.96, 0.16, 0.40], dtype=np.float32)
NEU = np.array([0.70, 0.80, 0.92], dtype=np.float32)


def robust_signed(values: np.ndarray) -> np.ndarray:
    scale = np.nanpercentile(np.abs(values), 90)
    if not np.isfinite(scale) or scale <= 0:
        return np.zeros_like(values, dtype=np.float32)
    return np.clip(values / scale, -1.0, 1.0).astype(np.float32)


def robust01(values: np.ndarray) -> np.ndarray:
    a, b = np.nanpercentile(values, [8, 92])
    if not np.isfinite(a) or b <= a:
        return np.zeros_like(values, dtype=np.float32)
    return np.clip((values - a) / (b - a), 0.0, 1.0).astype(np.float32)


def load_window(path: str) -> pd.DataFrame:
    columns = ["ts", "close", "volume", "buy_volume", "sell_volume", "delta"]
    frame = pd.read_parquet(path, columns=columns).set_index("ts").sort_index()
    grouped = frame.resample("1D")
    daily = pd.DataFrame(
        {
            "close": grouped["close"].last(),
            "volume": grouped["volume"].sum(),
            "buy": grouped["buy_volume"].sum(),
            "sell": grouped["sell_volume"].sum(),
            "delta": grouped["delta"].sum(),
            "n": grouped["close"].count(),
        }
    ).dropna(subset=["close"])
    daily = daily[daily["n"] >= 180]
    start = pd.Timestamp(WINDOW_START, tz="UTC")
    end = pd.Timestamp(WINDOW_END, tz="UTC")
    return daily[(daily.index >= start) & (daily.index <= end)].copy()


def session_on_or_after(index: pd.DatetimeIndex, day: str) -> int | None:
    stamp = pd.Timestamp(day, tz="UTC")
    pos = int(index.searchsorted(stamp))
    if pos >= len(index):
        return None
    return pos


def sentiment_word(ret: float) -> str:
    if ret >= 0.008:
        return "positive"
    if ret <= -0.008:
        return "negative"
    return "neutral"


def build_events(daily: pd.DataFrame) -> pd.DataFrame:
    close = daily["close"].to_numpy(dtype=np.float64)
    ret = np.zeros(len(daily), dtype=np.float64)
    ret[1:] = close[1:] / close[:-1] - 1.0
    rows: list[dict] = []
    used: set[int] = set()
    for day, kind, label in NAMED:
        pos = session_on_or_after(daily.index, day)
        if pos is None:
            continue
        # Keep the public date. The return is that session, or the next one
        # when the calendar day itself did not trade.
        session = daily.index[pos]
        move = float(ret[pos])
        rows.append(
            {
                "date": day,
                "type": kind,
                "sentiment": sentiment_word(move),
                "label": label,
                "ret": move,
                "pos": pos,
            }
        )
        for neighbor in range(pos - 3, pos + 4):
            if 0 <= neighbor < len(daily):
                used.add(neighbor)

    # Tape-derived sentiment shifts the named list does not already cover.
    order = np.argsort(-np.abs(ret))
    added = 0
    for pos in order:
        if added >= 8:
            break
        if pos in used or pos == 0:
            continue
        if abs(ret[pos]) < 0.035:
            break
        word = "positive" if ret[pos] > 0 else "negative"
        label = "Risk-on surge" if ret[pos] > 0 else "Risk-off break"
        rows.append(
            {
                "date": daily.index[pos].strftime("%Y-%m-%d"),
                "type": "sentiment",
                "sentiment": word,
                "label": label,
                "ret": float(ret[pos]),
                "pos": int(pos),
            }
        )
        for neighbor in range(pos - 3, pos + 4):
            if 0 <= neighbor < len(daily):
                used.add(neighbor)
        added += 1

    table = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    span = max(len(daily) - 1, 1)
    table["u"] = table["pos"] / span
    table["amp"] = np.clip(np.abs(table["ret"]) / 0.045, 0.22, 1.0)
    return table


def box_blur(image: np.ndarray, radius: int) -> np.ndarray:
    if radius < 1:
        return image
    pad = np.pad(image, ((radius, radius), (radius, radius), (0, 0)), mode="edge")
    cumulative = np.cumsum(pad, axis=0, dtype=np.float32)
    vertical = cumulative[2 * radius :] - cumulative[: -2 * radius]
    cumulative = np.cumsum(vertical, axis=1, dtype=np.float32)
    blurred = cumulative[:, 2 * radius :] - cumulative[:, : -2 * radius]
    return blurred / np.float32((2 * radius) ** 2)


class River:
    def __init__(self, daily: pd.DataFrame, events: pd.DataFrame, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.events = events
        close = daily["close"].to_numpy(dtype=np.float64)
        volume = daily["volume"].to_numpy(dtype=np.float64)
        delta = daily["delta"].to_numpy(dtype=np.float64)
        traded = np.maximum(volume, 1.0)
        ret = np.zeros_like(close)
        ret[1:] = np.log(close[1:] / close[:-1])
        realized = pd.Series(ret).rolling(10, min_periods=5).std().to_numpy()
        realized = np.where(np.isfinite(realized), realized, np.nanmedian(realized))
        self.n = len(daily)
        self.xp = np.linspace(0.0, 1.0, self.n)
        def smooth(values: np.ndarray, window: int = 8) -> np.ndarray:
            # Display only. Event dates stay on the raw session.
            return (
                pd.Series(values)
                .rolling(window, min_periods=1, center=True)
                .mean()
                .to_numpy(dtype=np.float32)
            )

        self.vol = smooth(robust01(realized))
        self.volume = smooth(robust01(np.log(traded)))
        self.value = smooth(robust01(close))
        self.delta = smooth(robust_signed(delta / traded))
        meander = np.cumsum(ret)
        meander -= np.mean(meander)
        scale = np.percentile(np.abs(meander), 95) + 1e-9
        self.meander = np.clip(meander / scale, -1.0, 1.0).astype(np.float32) * np.float32(0.055)

        ys = ((np.arange(height, dtype=np.float32) + 0.5) / height - 0.5)
        xs = (np.arange(width, dtype=np.float32) + 0.5) / width
        self.y = ys[:, None]
        self.x = xs[None, :]
        # Pixel-circular distance uses height as the unit.
        self.px = (np.arange(width, dtype=np.float32) + 0.5)
        self.py = (np.arange(height, dtype=np.float32) + 0.5)

    def sample(self, name: str, t: np.ndarray) -> np.ndarray:
        return np.interp(t, self.xp, getattr(self, name)).astype(np.float32)

    def centers(self) -> tuple[np.ndarray, np.ndarray]:
        u = self.events["u"].to_numpy(dtype=np.float64)
        x = 0.07 + 0.86 * u
        y = 0.50 + np.interp(u, self.xp, self.meander)
        return x.astype(np.float32), y.astype(np.float32)

    def river(self, tau: float) -> np.ndarray:
        # Map the frame, leaving a dark margin so the river does not hit the edge.
        t = np.clip((self.x - 0.07) / 0.86, 0.0, 1.0)
        vol = self.sample("vol", t)
        volume = self.sample("volume", t)
        value = self.sample("value", t)
        delta = self.sample("delta", t)
        center = self.sample("meander", t)
        thick = 0.026 + 0.040 * volume
        # Flow lines run along the river. Volatility tears their edges.
        flow = np.sin(self.y * 90.0 + self.x * 3.0 + delta * 1.6 + tau * 6.283)
        tear = vol * 0.035 * np.sin(self.x * 9.0 + tau * 2.0)
        band = np.exp(-0.5 * ((self.y - center - tear) / thick) ** 2)
        spine = np.exp(-0.5 * ((self.y - center) / (thick * 0.38)) ** 2)
        threads = 0.86 + 0.14 * flow
        fade = np.clip((self.x - 0.03) / 0.05, 0.0, 1.0) * np.clip((0.97 - self.x) / 0.05, 0.0, 1.0)
        body = (band * threads + spine * 0.45) * (0.50 + 0.65 * volume)
        body *= 0.50 + 0.55 * value
        body *= fade

        warm = np.array([0.85, 0.52, 0.16], dtype=np.float32)
        cool = np.array([0.16, 0.32, 0.72], dtype=np.float32)
        water = np.array([0.22, 0.18, 0.28], dtype=np.float32)
        dust = np.array([0.55, 0.38, 0.12], dtype=np.float32)
        demand = np.clip(delta, 0.0, 1.0)[..., None]
        supply = np.clip(-delta, 0.0, 1.0)[..., None]
        color = water + warm * demand * 0.95 + cool * supply * 0.95 + dust * value[..., None]
        image = color * body[..., None]
        return image.astype(np.float32)

    def impulses(self, tau: float | None) -> np.ndarray:
        """tau=None draws the resting score (hero). A float plays the loop."""
        acc = np.zeros((self.height, self.width, 3), dtype=np.float32)
        cx, cy = self.centers()
        amps = self.events["amp"].to_numpy(dtype=np.float32)
        kinds = self.events["type"].tolist()
        words = self.events["sentiment"].tolist()
        us = self.events["u"].to_numpy(dtype=np.float64)
        py = self.py[:, None]
        px = self.px[None, :]
        for i, kind in enumerate(kinds):
            if tau is None:
                ages = (0.42, 0.68, 0.92) if kind != "sentiment" else (0.55,)
                envs = (0.90, 0.55, 0.32) if kind != "sentiment" else (0.70,)
            else:
                age = (tau - us[i]) % 1.0
                if age > 0.34:
                    continue
                ages = (age / 0.34,)
                envs = (float(np.sin(np.pi * np.clip(age / 0.34, 0.0, 1.0)) ** 1.15),)
            color = {"positive": POS, "negative": NEG, "neutral": NEU}[words[i]]
            speed = {"fomc": 0.62, "geopolitical": 1.00, "sentiment": 1.20}[kind]
            stretch = 0.78 if kind == "geopolitical" else 1.0
            amp = float(amps[i])
            for age_k, env in zip(ages, envs):
                radius = (0.018 + (0.05 + 0.16 * amp) * age_k * speed) * self.height
                width = (0.0045 + 0.0035 * (1.0 - age_k)) * self.height
                dx = (px - cx[i] * self.width) * stretch
                dy = py - cy[i] * self.height
                dist = np.sqrt(dx * dx + dy * dy)
                ring = np.exp(-0.5 * ((dist - radius) / width) ** 2)
                if kind == "sentiment":
                    disk = np.exp(-0.5 * (dist / (radius * 0.72 + 8.0)) ** 2)
                    stamp = ring * 0.65 + disk * 0.28
                else:
                    stamp = ring
                acc += color * stamp[..., None] * np.float32(env * (0.45 + 0.70 * amp))
        return acc

    def frame(self, tau: float | None) -> np.ndarray:
        image = self.river(0.0 if tau is None else tau) + self.impulses(tau)
        glow = box_blur(np.clip(image, 0.0, 3.5), radius=max(2, self.width // 480))
        out = image + glow * np.float32(0.28)
        background = np.array([0.012, 0.014, 0.022], dtype=np.float32)
        vignette = np.clip(1.0 - 0.55 * ((self.x - 0.5) ** 2 + (self.y * 1.3) ** 2), 0.25, 1.0)
        out = background * vignette[..., None] + out
        out = out / (1.0 + out * 0.70)
        out = np.clip(out, 0.0, 1.0) ** np.float32(0.90)
        return out.astype(np.float32)


def to_u8(image: np.ndarray) -> np.ndarray:
    return np.clip(np.round(image * 255.0), 0, 255).astype(np.uint8)


def write_png(rgb: np.ndarray, path: Path) -> None:
    height, width, _ = rgb.shape
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
        "-i", "-", "-frames:v", "1", str(path),
    ]
    result = subprocess.run(cmd, input=rgb.tobytes(), capture_output=True)
    if result.returncode != 0:
        sys.stderr.write(result.stderr.decode()[-800:])
        raise SystemExit(f"ffmpeg png failed for {path}")


def write_mp4(frames, width: int, height: int, fps: int, path: Path) -> None:
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
        "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "16", "-preset", "medium", "-movflags", "+faststart",
        str(path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for index, frame in enumerate(frames):
            proc.stdin.write(frame)
            if index % 24 == 0:
                print(f"frame {index}", flush=True)
    finally:
        proc.stdin.close()
    err = proc.stderr.read() if proc.stderr else b""
    code = proc.wait()
    if code != 0:
        sys.stderr.write(err.decode()[-800:])
        raise SystemExit(f"ffmpeg mp4 failed ({code})")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--seconds", type=float, default=16.0)
    parser.add_argument("--hero-only", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--parquet", default=PARQUET)
    args = parser.parse_args()

    out_dir = Path(__file__).resolve().parent
    print("loading", args.parquet, flush=True)
    daily = load_window(args.parquet)
    events = build_events(daily)
    csv_path = out_dir / "events.csv"
    events[["date", "type", "sentiment", "label"]].to_csv(csv_path, index=False)
    print(
        f"sessions {len(daily)} {daily.index[0].date()} .. {daily.index[-1].date()} "
        f"events {len(events)}",
        flush=True,
    )
    print(events.groupby(["type", "sentiment"]).size().to_string(), flush=True)
    print("close", float(daily["close"].iloc[0]), "->", float(daily["close"].iloc[-1]), flush=True)

    river = River(daily, events, args.width, args.height)
    hero = to_u8(river.frame(None))
    hero_path = Path("/tmp/ripples-preview.png") if args.preview else out_dir / "hero.png"
    write_png(hero, hero_path)
    print("wrote", hero_path, hero_path.stat().st_size, flush=True)
    if args.preview or args.hero_only:
        return

    nframes = int(round(args.seconds * args.fps))

    def frames():
        for i in range(nframes):
            yield to_u8(river.frame(i / nframes)).tobytes()

    loop_path = out_dir / "loop.mp4"
    write_mp4(frames(), args.width, args.height, args.fps, loop_path)
    print("wrote", loop_path, loop_path.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
