#!/usr/bin/env python3
"""Lady Justice, one eye open behind the blindfold.

The iris is the capitalist-cycle ring: same sessions, same quadrant
clock, same weave. The cycle module is imported, not copied, and not
modified. The parquet is read in place.

Requires numpy, pandas, pyarrow, and ffmpeg on PATH.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

import numpy as np

CYCLE_PATH = Path(__file__).resolve().parents[1] / "capitalist-cycle" / "render.py"


def load_cycle():
    spec = importlib.util.spec_from_file_location("mnq_capitalist_cycle", CYCLE_PATH)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot import {CYCLE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def smooth(edge0: float, edge1: float, value: np.ndarray) -> np.ndarray:
    span = edge1 - edge0
    t = np.clip((value - edge0) / span, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ellipse(px, py, cx, cy, rx, ry) -> np.ndarray:
    return np.sqrt(((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2)


def segment_distance(px, py, x0, y0, x1, y1) -> np.ndarray:
    vx, vy = x1 - x0, y1 - y0
    length2 = vx * vx + vy * vy
    t = np.clip(((px - x0) * vx + (py - y0) * vy) / length2, 0.0, 1.0)
    dx = px - (x0 + t * vx)
    dy = py - (y0 + t * vy)
    return np.sqrt(dx * dx + dy * dy)


def bilinear(image: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    height, width, _ = image.shape
    x = np.clip(x, 0.0, width - 1.001)
    y = np.clip(y, 0.0, height - 1.001)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    fx = (x - x0).astype(np.float32)[..., None]
    fy = (y - y0).astype(np.float32)[..., None]
    top = image[y0, x0] * (1.0 - fx) + image[y0, x0 + 1] * fx
    bot = image[y0 + 1, x0] * (1.0 - fx) + image[y0 + 1, x0 + 1] * fx
    return top * (1.0 - fy) + bot * fy


def paint(cycle, series: dict, width: int, height: int) -> np.ndarray:
    """Portrait. The open eye sits left of center and carries the cycle ring."""
    source = cycle.Field(series, 960, 960).render(tau=0.0, illuminate=False)
    ys = np.arange(height, dtype=np.float32)[:, None]
    xs = np.arange(width, dtype=np.float32)[None, :]

    # One eye, left of center, large enough to read on a phone.
    # The head sits lower so a forehead remains above the blindfold.
    eye_x, eye_y, eye_r = 400.0, 760.0, 290.0
    ex = (xs - eye_x) / eye_r
    ey = (ys - eye_y) / (eye_r * 0.94)
    eye_u = np.sqrt(ex * ex + ey * ey)
    eye_disk = 1.0 - smooth(0.98, 1.04, eye_u)

    # Sample the cycle image in round iris space. Field r 0.90 fills the iris,
    # so the woven ring (centered near r 0.52) sits in the middle of the eye.
    theta = np.arctan2(-ey, ex)
    field_r = eye_u * np.float32(0.90)
    field_x = np.clip(field_r * np.cos(theta) * np.float32(1.18), -0.98, 0.98)
    field_y = np.clip(field_r * np.sin(theta), -0.98, 0.98)
    fx = (field_x + 1.0) * 0.5 * (source.shape[1] - 1)
    fy = (1.0 - (field_y + 1.0) * 0.5) * (source.shape[0] - 1)
    iris = bilinear(source, fx, fy)
    iris_zone = 1.0 - smooth(0.86, 0.94, eye_u)

    sclera_tone = np.array([0.62, 0.58, 0.54], dtype=np.float32)
    sclera = sclera_tone * (0.45 + 0.55 * np.exp(-0.5 * (eye_u / 0.85) ** 2))[..., None]
    sclera = sclera * (eye_disk * (1.0 - iris_zone))[..., None]

    # Pupil catchlight, so the eye is wet and open.
    catch = np.exp(-0.5 * (((xs - (eye_x - 36)) / 14.0) ** 2 + ((ys - (eye_y - 48)) / 10.0) ** 2))
    catch *= eye_u < 0.28

    # Head, neck, robe. A courthouse bronze, graphic rather than modeled.
    head = ellipse(xs, ys, 540.0, 820.0, 400.0, 430.0)
    head_m = 1.0 - smooth(0.98, 1.02, head)
    neck = ellipse(xs, ys, 540.0, 1200.0, 100.0, 130.0)
    neck_m = 1.0 - smooth(0.98, 1.05, neck)
    shoulder_y, hem_y = 1260.0, float(height + 40)
    t_robe = np.clip((ys - shoulder_y) / (hem_y - shoulder_y), 0.0, 1.0)
    half_w = 190.0 + t_robe * 150.0
    robe = 1.0 - smooth(0.0, 16.0, np.abs(xs - 540.0) - half_w)
    robe *= smooth(shoulder_y - 20.0, shoulder_y + 16.0, ys)
    # Arms leave the robe so the sword and scales break the silhouette.
    arm_r = segment_distance(xs, ys, 700.0, 1240.0, 990.0, 1340.0)
    arm_l = segment_distance(xs, ys, 390.0, 1240.0, 150.0, 1340.0)
    arms = np.maximum(1.0 - smooth(34.0, 44.0, arm_r), 1.0 - smooth(34.0, 44.0, arm_l))
    figure = np.clip(np.maximum(np.maximum(head_m, neck_m), np.maximum(robe, arms)), 0.0, 1.0)

    # Sword, clear of the robe. Scales hang off the left hand.
    blade = segment_distance(xs, ys, 1010.0, 1300.0, 1036.0, 1860.0)
    sword = 1.0 - smooth(9.0, 14.0, blade)
    guard = 1.0 - smooth(9.0, 14.0, segment_distance(xs, ys, 930.0, 1300.0, 1070.0, 1300.0))
    grip = 1.0 - smooth(8.0, 12.0, segment_distance(xs, ys, 1010.0, 1264.0, 1010.0, 1336.0))
    sword = np.maximum(np.maximum(sword, guard), grip)

    beam = segment_distance(xs, ys, 60.0, 1340.0, 250.0, 1340.0)
    scales = 1.0 - smooth(7.0, 11.0, beam)
    for pan_x, pan_y in ((80.0, 1520.0), (200.0, 1520.0)):
        chain = segment_distance(xs, ys, pan_x, 1340.0, pan_x, pan_y - 28.0)
        scales = np.maximum(scales, 1.0 - smooth(3.0, 5.5, chain))
        pan = ellipse(xs, ys, pan_x, pan_y, 62.0, 24.0)
        inner = ellipse(xs, ys, pan_x, pan_y + 6.0, 44.0, 12.0)
        scales = np.maximum(scales, np.clip((pan < 1.0).astype(np.float32) - (inner < 1.0).astype(np.float32), 0.0, 1.0))
    figure = np.clip(np.maximum(figure, np.maximum(sword, scales)), 0.0, 1.0)

    # Blindfold: a cloth band across the face. Tails fall past the temples.
    sag = ((xs - 540.0) / 460.0) ** 2 * 36.0
    band_c = 640.0 + sag
    band = (1.0 - smooth(70.0, 92.0, np.abs(ys - band_c))) * (head_m > 0.15)
    tail_l = 1.0 - smooth(18.0, 28.0, segment_distance(xs, ys, 170.0, 700.0, 28.0, 980.0))
    tail_r = 1.0 - smooth(18.0, 28.0, segment_distance(xs, ys, 920.0, 720.0, 1060.0, 1000.0))
    cloth = np.clip(np.maximum(band, np.maximum(tail_l, tail_r)), 0.0, 1.0)
    folds = 0.88 + 0.12 * np.sin((ys - band_c) * 0.06)

    stone = np.array([0.10, 0.085, 0.07], dtype=np.float32)
    cloth_rgb = np.array([0.42, 0.32, 0.22], dtype=np.float32)
    rim_rgb = np.array([0.78, 0.62, 0.40], dtype=np.float32)

    soft = cycle.box_blur(figure[..., None], radius=5)[..., 0]
    grad_y, grad_x = np.gradient(soft)
    edge = np.clip(np.sqrt(grad_x ** 2 + grad_y ** 2) * 28.0, 0.0, 1.0)
    to_eye_x = eye_x - xs
    to_eye_y = eye_y - ys
    dist_eye = np.sqrt(to_eye_x ** 2 + to_eye_y ** 2) + 1.0
    facing = np.clip((grad_x * to_eye_x + grad_y * to_eye_y) / dist_eye * 8.0, 0.0, 1.0)
    rim = edge * (0.35 + 0.65 * facing) * figure

    glow = np.exp(-0.5 * (np.sqrt((xs - eye_x) ** 2 + (ys - eye_y) ** 2) / 220.0) ** 2)
    spill = glow * figure * (1.0 - eye_disk)

    image = np.zeros((height, width, 3), dtype=np.float32)
    image += np.array([0.015, 0.014, 0.02], dtype=np.float32)
    # Two courthouse columns, behind the statue, low so the silhouette stays bold.
    for col_x in (150.0, 930.0):
        column = (1.0 - smooth(46.0, 58.0, np.abs(xs - col_x))) * (ys < 1500)
        image += np.array([0.025, 0.024, 0.03], dtype=np.float32) * column[..., None] * (1.0 - figure)[..., None]

    image += stone * figure[..., None]
    image += rim_rgb * rim[..., None] * 0.55
    image += rim_rgb * np.maximum(sword, scales)[..., None] * 0.45
    image += np.array([0.45, 0.28, 0.10], dtype=np.float32) * spill[..., None] * 0.55

    eye_rgb = sclera + iris * iris_zone[..., None] * 1.25
    eye_rgb += np.array([1.0, 0.98, 0.95], dtype=np.float32) * catch[..., None] * 0.85
    eye_visible = eye_disk * head_m
    image = image * (1.0 - eye_visible)[..., None] + eye_rgb * eye_visible[..., None]

    # Bloom before the cloth, so the blindfold stays in front of the eye.
    bloom_src = iris * (iris_zone * eye_visible)[..., None]
    image += cycle.box_blur(np.clip(bloom_src, 0.0, 2.5), radius=max(6, width // 90)) * 0.42

    # One cloth band. Over the open eye it is gauze above the pupil and
    # lifts off below it, so the eye is open behind the blindfold.
    cloth_color = cloth_rgb * folds[..., None]
    below_pupil = smooth(eye_y - 80.0, eye_y + 10.0, ys)
    gauze = 0.78 * (1.0 - below_pupil)
    cloth_alpha = cloth * (1.0 - eye_disk * (1.0 - gauze))
    image = image * (1.0 - cloth_alpha)[..., None] + cloth_color * cloth_alpha[..., None]

    vignette = np.clip(1.05 - 0.35 * ((xs / width - 0.5) ** 2 * 2.2 + (ys / height - 0.42) ** 2), 0.35, 1.0)
    image *= vignette[..., None]
    image = image / (1.0 + image * 0.15)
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
        sys.stderr.write(result.stderr.decode()[-800:])
        raise SystemExit(f"ffmpeg png failed for {path}")


def main() -> None:
    cycle = load_cycle()
    out = Path(__file__).resolve().parent / "hero.png"
    print("loading", cycle.PARQUET, flush=True)
    daily = cycle.load_sessions(cycle.PARQUET)
    series = cycle.classify(daily)
    print(
        f"sessions {len(series['dates'])} {series['dates'][0].date()} .. {series['dates'][-1].date()}",
        flush=True,
    )
    image = paint(cycle, series, width=1080, height=1920)
    write_png(image, out)
    print("wrote", out, out.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
