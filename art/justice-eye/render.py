#!/usr/bin/env python3
"""Photographic Lady Justice with the MNQ cycle ring as one open eye.

The figure is Mylius's photograph of the bronze Justitia on the
Gerechtigkeitsbrunnen in Frankfurt (Wikimedia Commons, GFDL 1.2).
The iris is not drawn. It is sampled from capitalist-cycle/render.py,
the same weave and the same palette. The parquet is read in place.

Requires numpy, pandas, pyarrow, and ffmpeg on PATH.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True

CYCLE_PATH = Path(__file__).resolve().parents[1] / "capitalist-cycle" / "render.py"
PHOTO_URL = (
    "https://commons.wikimedia.org/wiki/Special:FilePath/"
    "Frankfurt%20Am%20Main-Gerechtigkeitsbrunnen-Detail-Justitia%20von%20Westen-20110408.jpg?width=1920"
)
PHOTO_CACHE = Path("/tmp/justice-eye-frankfurt.jpg")


def load_cycle():
    spec = importlib.util.spec_from_file_location("mnq_capitalist_cycle", CYCLE_PATH)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot import {CYCLE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ensure_photo() -> Path:
    if PHOTO_CACHE.exists() and PHOTO_CACHE.stat().st_size > 100_000:
        return PHOTO_CACHE
    cmd = [
        "curl", "-fsSL", "-A", "MNQDataArt/1.0 (local art study)",
        "-o", str(PHOTO_CACHE), PHOTO_URL,
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0 or not PHOTO_CACHE.exists():
        sys.stderr.write(result.stderr.decode()[-400:])
        raise SystemExit("could not download the Frankfurt photograph")
    return PHOTO_CACHE


def decode_frame(photo: Path) -> np.ndarray:
    """The head fills the frame, so one eye is large enough to read."""
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(photo),
        "-vf", "crop=340:605:655:270,scale=1080:1920",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        sys.stderr.write(result.stderr.decode()[-400:])
        raise SystemExit("ffmpeg could not decode the photograph")
    frame = np.frombuffer(result.stdout, dtype=np.uint8)
    return frame.reshape(1920, 1080, 3).astype(np.float32) / 255.0


def smooth(edge0: float, edge1: float, value: np.ndarray) -> np.ndarray:
    t = np.clip((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return (t * t * (3.0 - 2.0 * t)).astype(np.float32)


def bilinear(image: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    height, width = image.shape[:2]
    x = np.clip(x, 0.0, width - 1.001)
    y = np.clip(y, 0.0, height - 1.001)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    fx = (x - x0).astype(np.float32)[..., None]
    fy = (y - y0).astype(np.float32)[..., None]
    top = image[y0, x0] * (1.0 - fx) + image[y0, x0 + 1] * fx
    bot = image[y0 + 1, x0] * (1.0 - fx) + image[y0 + 1, x0 + 1] * fx
    return top * (1.0 - fy) + bot * fy


def box_mean(image: np.ndarray, radius: int) -> np.ndarray:
    pad = np.pad(image, ((radius, radius), (radius, radius), (0, 0)), mode="edge")
    cumulative = np.cumsum(pad, axis=0, dtype=np.float32)
    vertical = cumulative[2 * radius :] - cumulative[: -2 * radius]
    cumulative = np.cumsum(vertical, axis=1, dtype=np.float32)
    blurred = cumulative[:, 2 * radius :] - cumulative[:, : -2 * radius]
    return blurred / np.float32((2 * radius) ** 2)


def fiber_lut(weave: np.ndarray) -> np.ndarray:
    """Brightest fiber color at each angle of the cycle ring.

    A single radius falls in the gaps between fibers. Taking the brightest
    sample across the annulus keeps the real weave colors.
    """
    count = 720
    angles = np.linspace(0.0, 2.0 * np.pi, count, endpoint=False, dtype=np.float32)
    radii = np.linspace(0.40, 0.66, 28, dtype=np.float32)
    angle = angles[:, None]
    radius = radii[None, :]
    fx = (radius * np.cos(angle) * np.float32(1.18) + 1.0) * 0.5 * (weave.shape[1] - 1)
    fy = (1.0 - (radius * np.sin(angle) + 1.0) * 0.5) * (weave.shape[0] - 1)
    colors = bilinear(weave, fx, fy)
    strength = colors.max(axis=2)
    return colors[np.arange(count), strength.argmax(axis=1)]


def sample_lut(lut: np.ndarray, position: np.ndarray) -> np.ndarray:
    count = lut.shape[0]
    x = np.mod(position, count).astype(np.float32)
    x0 = np.floor(x).astype(np.int32) % count
    x1 = (x0 + 1) % count
    frac = (x - np.floor(x)).astype(np.float32)[..., None]
    return lut[x0] * (1.0 - frac) + lut[x1] * frac


def paint(photo: np.ndarray, weave: np.ndarray) -> np.ndarray:
    height, width, _ = photo.shape
    ys = np.arange(height, dtype=np.float32)[:, None]
    xs = np.arange(width, dtype=np.float32)[None, :]
    # Viewer's-left eye only. Source socket is about (790, 500) on the
    # 1920x2880 photograph; this crop maps it here. The disk stays inside
    # that socket: it does not reach the brow, the other eye, or the mouth.
    eye_x, eye_y = 436.0, 786.0
    radius_x, radius_y = 58.0, 42.0

    ex = (xs - eye_x) / radius_x
    ey = (ys - eye_y) / radius_y
    eye_u = np.sqrt(ex * ex + ey * ey).astype(np.float32)
    theta = np.arctan2(-ey, ex)

    field_r = eye_u * np.float32(0.90)
    field_x = np.clip(field_r * np.cos(theta) * np.float32(1.18), -0.98, 0.98)
    field_y = np.clip(field_r * np.sin(theta), -0.98, 0.98)
    fx = (field_x + 1.0) * 0.5 * (weave.shape[1] - 1)
    fy = (1.0 - (field_y + 1.0) * 0.5) * (weave.shape[0] - 1)
    iris = bilinear(weave, fx, fy)

    # Upper-left light, matching the open sky on the photograph.
    light = np.clip(0.62 + 0.45 * (-ex * 0.35 - ey * 0.55), 0.35, 1.15).astype(np.float32)
    iris = np.clip(iris * (0.85 + 0.4 * light)[..., None], 0.0, 1.0)
    iris_zone = 1.0 - smooth(0.82, 1.0, eye_u)
    pupil = 1.0 - smooth(0.18, 0.32, eye_u)
    catch = np.exp(-0.5 * (((xs - (eye_x - 14)) / 7.0) ** 2 + ((ys - (eye_y - 10)) / 5.0) ** 2))
    catch *= eye_u < 0.45

    eye = iris * (1.0 - 0.94 * pupil)[..., None]
    eye = eye + np.array([0.95, 0.90, 0.78], dtype=np.float32) * catch[..., None] * 0.55
    eye_alpha = iris_zone
    image = photo * (1.0 - eye_alpha)[..., None] + eye * eye_alpha[..., None]

    # Cloth blindfold. It covers the other eye and crosses above the open iris.
    # The iris ellipse is the opening, so the weave is only the eye.
    smeared = box_mean(photo, 14)
    on_face = np.clip((xs - 380.0) / 16.0, 0.0, 1.0) * np.clip((760.0 - xs) / 20.0, 0.0, 1.0)
    # A thin cloth hem along the top of the open iris, and a fuller cloth over the other eye.
    band_y = eye_y - 34.0
    band = (1.0 - smooth(7.0, 13.0, np.abs(ys - band_y))) * on_face
    opening = (eye_u < 1.08).astype(np.float32)
    right = np.exp(-0.5 * (((xs - (eye_x + 205.0)) / 48.0) ** 2 + ((ys - eye_y) / 30.0) ** 2))
    cloth_alpha = np.clip(np.maximum(band * (1.0 - opening) * 0.85, right * 1.35), 0.0, 1.0)
    cloth = smeared * np.array([0.48, 0.52, 0.55], dtype=np.float32)
    image = image * (1.0 - cloth_alpha)[..., None] + cloth * cloth_alpha[..., None]

    # Thread the cycle weave through the lit edges of the skirt.
    lum = photo.mean(axis=2)
    red, green, blue = photo[..., 0], photo[..., 1], photo[..., 2]
    bronze = (blue + 0.04 > red) & (green + 0.02 > red * 0.9) & (lum > 0.04) & (lum < 0.55)
    cloth_region = (ys > 1480.0) & bronze & (xs > 60.0) & (xs < 1020.0)
    blur = box_mean(photo, 6).mean(axis=2)
    fold = np.clip((lum - blur) * 7.0, 0.0, 1.0).astype(np.float32)
    # One step around the ring per few pixels of cloth, so each fold
    # carries amber, white-gold, crimson, and teal from the real fiber.
    lut = fiber_lut(weave)
    thread = sample_lut(lut, ys * 0.85 + xs * 0.22)
    thread_alpha = fold * cloth_region * np.float32(1.0)
    image = np.clip(image + thread * thread_alpha[..., None], 0.0, 1.0)

    return np.clip(image, 0.0, 1.0).astype(np.float32)


def write_png(rgb: np.ndarray, path: Path) -> None:
    height, width, _ = rgb.shape
    raw = np.clip(np.round(rgb * 255.0), 0, 255).astype(np.uint8)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
        "-i", "-", "-frames:v", "1", str(path),
    ]
    result = subprocess.run(cmd, input=raw.tobytes(), capture_output=True)
    if result.returncode != 0:
        sys.stderr.write(result.stderr.decode()[-400:])
        raise SystemExit(f"ffmpeg png failed for {path}")


def main() -> None:
    cycle = load_cycle()
    photo_path = ensure_photo()
    print("loading", cycle.PARQUET, flush=True)
    daily = cycle.load_sessions(cycle.PARQUET)
    series = cycle.classify(daily)
    weave = cycle.Field(series, 960, 960).render(tau=0.0, illuminate=False)
    photo = decode_frame(photo_path)
    image = paint(photo, weave)
    out = Path(__file__).resolve().parent / "hero.png"
    write_png(image, out)
    print("wrote", out, out.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
