from __future__ import annotations

import math
import random
from typing import Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .palettes import Palette, add_vignette, make_linear_gradient

Point = tuple[float, float]
RGBA = tuple[int, int, int, int]


def rgba(color: Sequence[int], alpha: int = 255) -> RGBA:
    return int(color[0]), int(color[1]), int(color[2]), int(alpha)


def new_gradient_canvas(width: int, height: int, palette: Palette, rng: random.Random) -> Image.Image:
    angle = rng.random() * math.tau
    arr = make_linear_gradient(width, height, palette, angle)
    # Lighter default vignette so wallpapers feel brighter and calmer.
    arr = add_vignette(arr, strength=rng.uniform(0.08, 0.24))
    return Image.fromarray(arr, mode="RGB").convert("RGBA")


def downsample(img: Image.Image, supersample: int) -> Image.Image:
    if supersample <= 1:
        return img
    w, h = img.size
    return img.resize((w // supersample, h // supersample), Image.Resampling.LANCZOS)


def regular_polygon(cx: float, cy: float, radius: float, sides: int, angle: float = 0.0) -> list[Point]:
    return [
        (cx + math.cos(angle + math.tau * i / sides) * radius,
         cy + math.sin(angle + math.tau * i / sides) * radius)
        for i in range(sides)
    ]


def star_polygon(cx: float, cy: float, outer: float, inner: float, points: int, angle: float = 0.0) -> list[Point]:
    pts: list[Point] = []
    for i in range(points * 2):
        r = outer if i % 2 == 0 else inner
        a = angle + math.pi * i / points
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def draw_glow_line(draw_base: Image.Image, points: Sequence[Point], color: RGBA, width: int, glow: int = 8) -> None:
    glow_layer = Image.new("RGBA", draw_base.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer)
    r, g, b, a = color
    gd.line(points, fill=(r, g, b, max(16, a // 4)), width=max(width + glow * 2, width), joint="curve")
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(glow))
    draw_base.alpha_composite(glow_layer)
    d = ImageDraw.Draw(draw_base)
    d.line(points, fill=color, width=width, joint="curve")


def draw_soft_polygon(img: Image.Image, points: Sequence[Point], fill: RGBA | None, outline: RGBA | None, width: int = 1, blur: int = 0) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if fill is not None:
        d.polygon(points, fill=fill)
    if outline is not None and width > 0:
        d.line(list(points) + [points[0]], fill=outline, width=width, joint="curve")
    if blur > 0:
        layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(layer)


def noisy_alpha_overlay(width: int, height: int, rng: random.Random, opacity: int = 10) -> Image.Image:
    seed = rng.randrange(0, 2**32 - 1)
    np_rng = np.random.default_rng(seed)
    noise = np_rng.normal(127, 30, (height, width)).clip(0, 255).astype(np.uint8)
    alpha = np.full((height, width), int(opacity), dtype=np.uint8)
    arr = np.dstack([noise, noise, noise, alpha])
    return Image.fromarray(arr, mode="RGBA")


def save_png(img: Image.Image, path: str) -> None:
    if img.mode != "RGB":
        img = img.convert("RGB")
    img.save(path, "PNG", optimize=True)
