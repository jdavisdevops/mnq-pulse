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

# Source photo is 1920x2880. Output is a 1080x1920 slice of a 1280x1920 scale.
SCALE = 1920 / 2880
CROP_X = 70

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
    """Scale to the portrait and crop so the sword and the scales both stay."""
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(photo),
        "-vf", f"scale=1280:1920,crop=1080:1920:{CROP_X}:0",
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
    # Output pixels on the framed photograph. The carved left eye sits
    # near (488, 328); the mouth is near y 375. Keep the iris above it.
    eye_x, eye_y = 478.0, 326.0
    radius_x, radius_y = 52.0, 40.0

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
    iris = iris * (0.72 + 0.55 * light)[..., None]
    iris_zone = 1.0 - smooth(0.70, 1.0, eye_u)
    pupil = 1.0 - smooth(0.20, 0.34, eye_u)
    catch = np.exp(-0.5 * (((xs - (eye_x - 10)) / 5.0) ** 2 + ((ys - (eye_y - 12)) / 3.5) ** 2))
    catch *= eye_u < 0.4

    eye = iris * iris_zone[..., None]
    eye = eye * (1.0 - 0.95 * pupil)[..., None]
    eye = eye + np.array([0.95, 0.90, 0.78], dtype=np.float32) * catch[..., None] * 0.65
    # Stop at the cheek. The disk must not float into the sky or the mouth.
    on_face = np.clip((xs - 430.0) / 20.0, 0.0, 1.0) * np.clip((545.0 - xs) / 22.0, 0.0, 1.0)
    on_face = on_face * np.clip((ys - 288.0) / 14.0, 0.0, 1.0) * np.clip((372.0 - ys) / 14.0, 0.0, 1.0)
    eye_alpha = iris_zone * on_face
    image = photo * (1.0 - eye_alpha)[..., None] + eye * eye_alpha[..., None]

    # The eyelid is a bright line. A luminance mask keeps that line, so the
    # replacement is a hard oval of blurred bronze with no luminance gate.
    on_bronze = 1.0 - smooth(0.40, 0.58, photo.mean(axis=2))
    fill = np.array([0.22, 0.25, 0.30], dtype=np.float32)
    disk = ((xs - 532.0) / 32.0) ** 2 + ((ys - 332.0) / 16.0) ** 2
    in_box = np.clip((xs - 498.0) / 6.0, 0.0, 1.0) * np.clip((572.0 - xs) / 8.0, 0.0, 1.0)
    in_box = in_box * np.clip((ys - 308.0) / 5.0, 0.0, 1.0) * np.clip((356.0 - ys) / 6.0, 0.0, 1.0)
    erase = np.clip(1.8 - disk, 0.0, 1.0) * in_box
    donor = fill + np.zeros_like(photo)
    image = image * (1.0 - erase)[..., None] + donor * erase[..., None]

    # Blindfold: the same bronze, darkened, across both eyes. It stops at the
    # temples. The open iris looks out under the hem.
    across = np.clip((xs - 460.0) / 12.0, 0.0, 1.0) * np.clip((575.0 - xs) / 14.0, 0.0, 1.0)
    cover = smooth(304.0, 314.0, ys) * (1.0 - smooth(342.0, 354.0, ys))
    band = cover * across * on_bronze
    under = smooth(318.0, 330.0, ys)
    left = np.clip((eye_x + 16.0 - xs) / 12.0, 0.0, 1.0)
    opening = np.clip(under * left * np.exp(-0.5 * ((xs - eye_x) / 24.0) ** 2) * 1.6, 0.0, 1.0)
    cloth_alpha = np.clip(band * 1.15, 0.0, 1.0) * (1.0 - opening)
    # Darken, but keep the replaced skin flat so the lid cannot come back.
    cloth = image * np.array([0.42, 0.45, 0.47], dtype=np.float32)
    image = image * (1.0 - cloth_alpha)[..., None] + cloth * cloth_alpha[..., None]

    # Thread the cycle weave through the lit edges of the skirt.
    lum = photo.mean(axis=2)
    red, green, blue = photo[..., 0], photo[..., 1], photo[..., 2]
    bronze = (blue + 0.04 > red) & (green + 0.02 > red * 0.9) & (lum > 0.04) & (lum < 0.55)
    cloth_region = (ys > 560.0) & (ys < 1520.0) & bronze & (xs > 220.0) & (xs < 920.0)
    blur = box_mean(photo, 6).mean(axis=2)
    fold = np.clip((lum - blur) * 7.0, 0.0, 1.0).astype(np.float32)
    # One step around the ring per few pixels of cloth, so each fold
    # carries amber, white-gold, crimson, and teal from the real fiber.
    lut = fiber_lut(weave)
    thread = sample_lut(lut, ys * 0.85 + xs * 0.22)
    thread_alpha = fold * cloth_region * np.float32(0.9)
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
