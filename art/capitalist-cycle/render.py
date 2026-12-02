#!/usr/bin/env python3
"""Capitalist cycle — a projection field driven by MNQ regimes.

Reads the canonical 1-minute store in place (never copied), folds it to
sessions, and paints a clockwise turbine: time around the ring, regime as
color, volume as body, volatility as turbulence and flares.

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

# Expansion, peak, contraction, recovery, then back to expansion.
PHASE_COLORS = np.array(
    [
        [1.00, 0.58, 0.12],  # amber
        [1.00, 0.96, 0.84],  # white-gold
        [0.90, 0.16, 0.38],  # crimson
        [0.10, 0.82, 0.74],  # teal
        [1.00, 0.58, 0.12],
    ],
    dtype=np.float32,
)

PHASE_NAMES = ("expansion", "peak", "contraction", "recovery")


def robust01(values: np.ndarray, lo: float = 8.0, hi: float = 92.0) -> np.ndarray:
    a, b = np.nanpercentile(values, [lo, hi])
    if not np.isfinite(a) or not np.isfinite(b) or b <= a:
        return np.zeros_like(values, dtype=np.float32)
    out = (values - a) / (b - a)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def load_sessions(path: str) -> pd.DataFrame:
    columns = ["ts", "open", "high", "low", "close", "volume"]
    frame = pd.read_parquet(path, columns=columns)
    frame = frame.set_index("ts").sort_index()
    grouped = frame.resample("1D")
    daily = pd.DataFrame(
        {
            "open": grouped["open"].first(),
            "high": grouped["high"].max(),
            "low": grouped["low"].min(),
            "close": grouped["close"].last(),
            "volume": grouped["volume"].sum(),
            "n": grouped["close"].count(),
        }
    ).dropna(subset=["close"])
    # A full MNQ session is about 1380 minutes. Drop weekends and broken days.
    daily = daily[daily["n"] >= 180].copy()
    return daily


def classify(daily: pd.DataFrame) -> dict[str, np.ndarray]:
    """Momentum–acceleration clock, quarterly scale.

    60-session log momentum and its 15-session change. Quadrants:
    momentum up and accelerating = expansion, up and decelerating = peak,
    down and still falling = contraction, down but turning = recovery.
    The slow window is what a projection can actually hold: a 6-day flip
    would be a hairline on a five-year ring.
    """
    close = daily["close"].to_numpy(dtype=np.float64)
    volume = daily["volume"].to_numpy(dtype=np.float64)
    log_p = np.log(close)
    ret = np.diff(log_p, prepend=log_p[0])
    mom = pd.Series(log_p).diff(60).to_numpy()
    mom_s = pd.Series(mom).rolling(10, min_periods=10).mean().to_numpy()
    accel = pd.Series(mom_s).diff(15).to_numpy()
    realized = pd.Series(ret).rolling(20, min_periods=20).std().to_numpy()

    angle = np.arctan2(-accel, mom_s) + np.pi / 4.0
    angle = np.mod(angle, 2.0 * np.pi)
    scale_m = np.nanpercentile(np.abs(mom_s), 75)
    scale_a = np.nanpercentile(np.abs(accel), 75)
    strength = np.hypot(mom_s / scale_m, accel / scale_a) / 1.35
    strength = np.clip(strength, 0.0, 1.0)
    strength[~np.isfinite(strength)] = 0.0
    angle[~np.isfinite(angle)] = 0.0

    phase_id = (np.floor(angle / (np.pi / 2.0)).astype(int) + 4) % 4
    # Warmup days sit in a quadrant by accident. Keep them dark.
    warmup = np.arange(len(close)) < 75
    strength[warmup] = 0.0

    shock = np.abs(ret)
    vol = robust01(np.where(np.isfinite(realized), realized, np.nanmedian(realized)))
    shock_n = robust01(np.where(np.isfinite(shock), shock, 0.0))
    volume_n = robust01(np.log(np.maximum(volume, 1.0)))
    phase = np.where(np.isfinite(angle), angle / (2.0 * np.pi), 0.0)
    return {
        "phase": phase.astype(np.float32),
        "phase_id": phase_id.astype(np.int32),
        "strength": np.nan_to_num(strength, nan=0.0).astype(np.float32),
        "vol": np.nan_to_num(vol, nan=0.0).astype(np.float32),
        "shock": np.nan_to_num(shock_n, nan=0.0).astype(np.float32),
        "volume": np.nan_to_num(volume_n, nan=0.0).astype(np.float32),
        "dates": daily.index,
        "close": close,
    }


def phase_rgb(phase: np.ndarray) -> np.ndarray:
    phase = np.nan_to_num(phase, nan=0.0)
    x = np.clip(phase, 0.0, 0.999999) * 4.0
    i = np.floor(x).astype(np.int32)
    f = (x - i).astype(np.float32)[..., None]
    return PHASE_COLORS[i] * (1.0 - f) + PHASE_COLORS[i + 1] * f


def box_blur(image: np.ndarray, radius: int) -> np.ndarray:
    """Separable box blur. Radius is in pixels."""
    if radius < 1:
        return image
    pad = np.pad(image, ((radius, radius), (radius, radius), (0, 0)), mode="edge")
    cumulative = np.cumsum(pad, axis=0, dtype=np.float32)
    vertical = cumulative[2 * radius :] - cumulative[: -2 * radius]
    cumulative = np.cumsum(vertical, axis=1, dtype=np.float32)
    blurred = cumulative[:, 2 * radius :] - cumulative[:, : -2 * radius]
    return blurred / np.float32((2 * radius) ** 2)


class Field:
    def __init__(self, series: dict[str, np.ndarray], width: int, height: int) -> None:
        self.series = series
        self.width = width
        self.height = height
        self.n = len(series["phase"])
        self.xp = np.linspace(0.0, 1.0, self.n, dtype=np.float64)
        aspect = width / height
        xs = np.linspace(-aspect, aspect, width, dtype=np.float32)
        ys = np.linspace(-1.0, 1.0, height, dtype=np.float32)
        x = xs[None, :]
        y = ys[:, None]
        stretch = np.float32(1.18)
        xe = x / stretch
        self.r = np.sqrt(xe * xe + y * y).astype(np.float32)
        theta = np.arctan2(y, xe).astype(np.float32)
        # Clockwise from 12 o'clock. t=0 is the first session.
        self.cw = np.mod(np.pi / 2.0 - theta, 2.0 * np.pi).astype(np.float32)
        self.xe = xe.astype(np.float32)
        self.y = np.broadcast_to(y, self.r.shape).astype(np.float32)
        # Static optical grain, fixed so frames don't shimmer.
        grain = np.sin(self.xe * 37.2 + self.y * 18.7) * np.sin(self.xe * 11.3 - self.y * 29.1)
        self.grain = (grain * 0.018).astype(np.float32)

    def sample(self, t: np.ndarray, name: str) -> np.ndarray:
        flat = np.interp(t.ravel().astype(np.float64), self.xp, self.series[name])
        return flat.reshape(t.shape).astype(np.float32)

    def render(self, tau: float, illuminate: bool) -> np.ndarray:
        # Domain warp scaled later by volatility. One harmonic keeps it cheap.
        warp = np.sin(self.xe * 2.6 + self.y * 1.7) * np.cos(self.y * 2.2 - self.xe * 1.1)
        t0 = self.cw / (2.0 * np.pi)
        vol0 = self.sample(t0, "vol")
        t = np.mod(t0 + warp * (0.008 + 0.035 * vol0), 1.0).astype(np.float32)

        phase = self.sample(t, "phase")
        strength = self.sample(t, "strength")
        vol = self.sample(t, "vol")
        shock = self.sample(t, "shock")
        volume = self.sample(t, "volume")

        breath = np.sin(2.0 * np.pi * tau)
        center = np.float32(0.52 + 0.018 * breath)
        thick = 0.07 + 0.10 * volume
        turb = (0.015 + 0.07 * vol) * warp + 0.03 * shock * np.sin(self.cw * 5.0 + tau * 6.283)
        radius = self.r - turb.astype(np.float32)
        band = np.exp(-0.5 * ((radius - center) / thick) ** 2)

        # Threads wrap the ring. Angular frequency stays low so the form
        # reads as a woven annulus, not a burst of spokes.
        scroll = tau * 2.0 * np.pi
        filaments = np.sin(
            radius * (96.0 + 40.0 * vol) + self.cw * (1.4 + 2.2 * strength) + scroll
        )
        threads = np.clip(filaments, 0.0, 1.0) ** 2
        # A bright spine so the ring reads as one object, threads so it reads as woven.
        spine = np.exp(-0.5 * ((radius - center) / (thick * 0.28)) ** 2)
        body = band * (0.18 + 0.82 * threads) * (0.28 + 1.05 * strength)
        body = body + spine * (0.35 + 0.80 * strength) * 0.55
        body *= 0.45 + 0.80 * volume

        # Prominences leave the outside of the ring only, on shock days.
        flare_amp = np.clip((shock - 0.55) / 0.45, 0.0, 1.0) * (0.35 + 0.65 * vol)
        flare_r = center + thick * 0.85 + 0.06 + 0.22 * flare_amp
        rays = np.exp(-0.5 * ((self.r - flare_r) / (0.02 + 0.035 * flare_amp)) ** 2)
        outward = np.clip((self.r - center) / 0.08, 0.0, 1.0)
        rays *= flare_amp * outward * (0.45 + 0.55 * np.clip(np.sin(self.cw * 18.0), 0.0, 1.0))

        # Calm sessions leave a thin inner orbit.
        inner = np.exp(-0.5 * ((self.r - (center - 0.16)) / 0.022) ** 2)
        inner *= (1.0 - vol) * (0.20 + 0.50 * volume) * strength * 0.65

        # Dark pupil. The cycle orbits an empty center.
        pupil = np.clip((self.r - 0.16) / 0.10, 0.0, 1.0)
        outer = np.clip((1.15 - self.r) / 0.28, 0.0, 1.0)

        # Noon gap: June 2021 and November 2026 do not join.
        gap_d = np.minimum(self.cw, (2.0 * np.pi) - self.cw)
        gap = np.exp(-0.5 * (gap_d / 0.055) ** 2)
        mask = (1.0 - 0.96 * gap) * pupil * outer

        if illuminate:
            delta = np.arctan2(
                np.sin(self.cw - tau * 2.0 * np.pi),
                np.cos(self.cw - tau * 2.0 * np.pi),
            )
            scan = np.exp(-0.5 * (delta / 0.70) ** 2)
            light = 0.46 + 0.95 * scan
        else:
            light = np.float32(1.0)

        density = (body + 0.80 * rays + inner) * mask * light
        color = phase_rgb(phase)
        peak = np.exp(-0.5 * ((phase - 0.25) / 0.08) ** 2) * strength
        white = np.array([1.0, 0.98, 0.90], dtype=np.float32)
        color = color * (1.0 - 0.40 * peak)[..., None] + white * (0.40 * peak)[..., None]

        image = color * density[..., None]
        background = np.array([0.008, 0.007, 0.016], dtype=np.float32)
        vignette = np.clip(1.05 - 0.28 * self.r * self.r, 0.15, 1.0)[..., None]
        out = background * vignette + image
        glow = box_blur(np.clip(image, 0.0, 4.0), radius=max(4, self.width // 280))
        out += glow * 0.38
        out = out + self.grain[..., None] * 0.25
        out = out / (1.0 + out * 0.65)
        out = np.clip(out, 0.0, 1.0) ** np.float32(0.88)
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


def report(series: dict[str, np.ndarray]) -> None:
    dates = series["dates"]
    phase_id = series["phase_id"]
    strength = series["strength"]
    active = strength > 0.15
    print(f"sessions {len(dates)} {dates[0].date()} .. {dates[-1].date()}")
    print(f"close {series['close'][0]:.2f} -> {series['close'][-1]:.2f}")
    for i, name in enumerate(PHASE_NAMES):
        share = float(np.mean(phase_id[active] == i)) if active.any() else 0.0
        print(f"phase {name} {share:.3f}")
    # A few known stretches, for the README.
    stamps = dates
    windows = [
        ("2022 bear", "2022-01-01", "2022-12-31"),
        ("2023-24 advance", "2023-01-01", "2024-12-31"),
        ("2025 tariff spring", "2025-03-15", "2025-05-15"),
        ("2026", "2026-01-01", "2026-11-10"),
    ]
    for label, a, b in windows:
        mask = (stamps >= pd.Timestamp(a, tz="UTC")) & (stamps <= pd.Timestamp(b, tz="UTC")) & active
        if not mask.any():
            continue
        counts = [float(np.mean(phase_id[mask] == i)) for i in range(4)]
        pretty = ", ".join(f"{n} {c:.0%}" for n, c in zip(PHASE_NAMES, counts))
        print(f"window {label}: {pretty}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--seconds", type=float, default=15.0)
    parser.add_argument("--hero-only", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--parquet", default=PARQUET)
    args = parser.parse_args()

    out_dir = Path(__file__).resolve().parent
    print("loading", args.parquet, flush=True)
    daily = load_sessions(args.parquet)
    series = classify(daily)
    report(series)

    field = Field(series, args.width, args.height)
    hero = to_u8(field.render(tau=0.0, illuminate=False))
    hero_path = Path("/tmp/cycle-preview.png") if args.preview else out_dir / "hero.png"
    write_png(hero, hero_path)
    print("wrote", hero_path, hero_path.stat().st_size, flush=True)
    if args.preview or args.hero_only:
        return

    nframes = int(round(args.seconds * args.fps))

    def frames():
        for i in range(nframes):
            tau = i / nframes
            yield to_u8(field.render(tau=tau, illuminate=True)).tobytes()

    loop_path = out_dir / "loop.mp4"
    write_mp4(frames(), args.width, args.height, args.fps, loop_path)
    print("wrote", loop_path, loop_path.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
