from __future__ import annotations

import math
import random
from functools import lru_cache
from collections import deque
from typing import Literal

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from .drawing import (
    downsample,
    draw_glow_line,
    draw_soft_polygon,
    new_gradient_canvas,
    noisy_alpha_overlay,
    regular_polygon,
    rgba,
    star_polygon,
)
from .math3d import SolidName, all_solid_names, make_solid, project, random_rotation, rotate
from .palettes import Palette, add_vignette, gradient_lookup, hex_to_rgb, lerp_color, random_palette

Style = Literal["random", "fractal", "tiling", "geometric", "polyhedra", "mixed", "penrose", "hyperbolic", "lowpoly", "crystal", "rosette", "mandala", "spirograph", "hexmosaic", "tessellation", "gradient"]
PHI = (1.0 + math.sqrt(5.0)) / 2.0

GradientKind = Literal['random', 'linear', 'radial', 'square', 'waves']
GradientShape = Literal['random', 'none', 'circles', 'squares', 'lines', 'rings', 'mixed']
GRADIENT_KINDS = ('random', 'linear', 'radial', 'square', 'waves')
GRADIENT_SHAPES = ('random', 'none', 'circles', 'squares', 'lines', 'rings', 'mixed')


PolyhedraRender = Literal["wire", "solid", "both", "random"]
TilingKind = Literal["random", "hex", "square", "triangle", "square_octagon", "square_octagon_triangles", "trihexagonal", "rhombille", "cairo"]
SquareOctagonCircleMode = Literal["random", "white", "colours"]
SquareOctagonSplitMode = Literal["random", "white", "colours"]
SquareOctagonGapMode = Literal["random", "white", "sheet", "per_octagon"]
SpirographDetail = Literal["random", "normal", "high", "extreme"]


def _resolve_polyhedra_render(mode: PolyhedraRender, rng: random.Random) -> Literal["wire", "solid", "both"]:
    if mode == "random":
        return rng.choice(["wire", "solid", "both"])  # type: ignore[return-value]
    return mode


def _resolve_polyhedra_opacity(value: float | int | str, rng: random.Random) -> int:
    """Return face opacity as 0..255.

    Accepted user forms:
    - "random": choose a pleasant semi-opaque to opaque value
    - 0..1: fractional opacity
    - 0..255: direct alpha value
    """
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("random", "rand", ""):
            return rng.randint(60, 255)
        try:
            numeric = float(text)
        except ValueError as exc:
            raise ValueError("polyhedra opacity must be 'random', a 0..1 fraction, or a 0..255 alpha value") from exc
    else:
        numeric = float(value)

    if numeric <= 1.0:
        alpha = int(round(numeric * 255))
    else:
        alpha = int(round(numeric))
    return max(0, min(255, alpha))


def _resolve_tiling_kind(kind: TilingKind, rng: random.Random) -> Literal["hex", "square", "triangle", "square_octagon"]:
    if kind == "random":
        return rng.choice(["hex", "square", "triangle", "square_octagon", "square_octagon_triangles", "trihexagonal", "rhombille", "cairo"])  # type: ignore[return-value]
    return kind


def _lift_dark_color(color: tuple[int, int, int], floor: int = 58) -> tuple[int, int, int]:
    """Keep dark colors readable.

    This avoids large areas of near-black / dark gray where cells become hard to
    distinguish. Hue is retained, but luminance is lifted when needed.
    """
    r, g, b = color
    luminance = int(0.2126 * r + 0.7152 * g + 0.0722 * b)
    if luminance >= floor:
        return color
    lift = floor - luminance
    return (
        min(255, r + lift),
        min(255, g + lift),
        min(255, b + lift),
    )


def _tessellation_colors(palette: Palette) -> list[tuple[int, int, int]]:
    colors = list(palette.colors)
    if len(colors) < 8:
        colors = [
            (154, 170, 94),   # olive
            (182, 135, 174),  # mauve
            (121, 175, 194),  # muted blue
            (132, 193, 184),  # teal
            (247, 203, 132),  # sand
            (220, 150, 78),   # ochre
            (178, 74, 68),    # muted red
            (70, 82, 84),     # readable charcoal
            (54, 65, 72),     # slate, not black
        ]
    # Preserve palettes, but lift near-black colors enough to keep cell boundaries readable.
    colors = [_lift_dark_color(c, floor=54) for c in colors]
    return colors + [_lift_dark_color(colors[-1], floor=64)]


def _resolve_square_octagon_circle_mode(mode: str, rng: random.Random) -> str:
    if mode == "random":
        return rng.choice(["white", "colours"])
    return mode


def _square_octagon_open_fill(
    mode: str,
    rng: random.Random,
    colors: list[tuple[int, int, int]],
    cx: float,
    cy: float,
    w: int,
    h: int,
) -> tuple[int, int, int]:
    """Fill for the large open octagons.

    white   -> pale near-white octagons
    colours -> palette-driven octagons
    random  -> choose white or colours per render
    """
    resolved = _resolve_square_octagon_circle_mode(mode, rng)
    if resolved == "white":
        shade = rng.randint(236, 252)
        return (shade, shade, shade)
    if rng.random() < 0.68:
        return _banded_tessellation_color(cx / max(1, w), cy / max(1, h), rng, colors)
    base = rng.choice(colors[: max(1, min(7, len(colors)))])
    lifted = lerp_color(base, (255, 255, 255), 0.12 + 0.16 * rng.random())
    return _shift_color(lifted, rng.randint(-4, 8))


def _resolve_square_octagon_split_mode(mode: str, rng: random.Random) -> str:
    if mode == "random":
        return rng.choice(["white", "colours"])
    return mode


def _split_octagon_triangle_fill(
    mode: str,
    rng: random.Random,
    colors: list[tuple[int, int, int]],
    oct_fill: tuple[int, int, int],
    cx: float,
    cy: float,
    w: int,
    h: int,
) -> tuple[int, int, int]:
    """Fill for the triangular wedges inside split octagons."""
    resolved = _resolve_square_octagon_split_mode(mode, rng)
    if resolved == "white":
        shade = rng.randint(238, 253)
        return _shift_color((shade, shade, shade), rng.randint(-4, 3))

    # colours
    if rng.random() < 0.60:
        base = _banded_tessellation_color(cx / max(1, w), cy / max(1, h), rng, colors)
    else:
        base = rng.choice(colors[: max(1, min(7, len(colors)))])
    return lerp_color(base, oct_fill, 0.28 + 0.18 * rng.random())


def _resolve_square_octagon_gap_mode(mode: str, rng: random.Random) -> str:
    if mode == "random":
        return rng.choice(["white", "sheet", "per_octagon"])
    return mode


def _light_gap_color(base: tuple[int, int, int], rng: random.Random) -> tuple[int, int, int]:
    return lerp_color(base, (255, 255, 255), 0.24 + 0.18 * rng.random())


def _square_octagon_sheet_gap_color(
    rng: random.Random,
    colors: list[tuple[int, int, int]],
) -> tuple[int, int, int]:
    base = rng.choice(colors[: max(1, min(7, len(colors)))])
    return _light_gap_color(base, rng)


def _square_octagon_per_gap_color(
    rng: random.Random,
    colors: list[tuple[int, int, int]],
    gx: float,
    gy: float,
    w: int,
    h: int,
) -> tuple[int, int, int]:
    if rng.random() < 0.62:
        base = _banded_tessellation_color(gx / max(1, w), gy / max(1, h), rng, colors)
    else:
        base = rng.choice(colors[: max(1, min(7, len(colors)))])
    return _light_gap_color(base, rng)


def _shift_color(color: tuple[int, int, int], amount: int) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(color[0]) + amount)),
        max(0, min(255, int(color[1]) + amount)),
        max(0, min(255, int(color[2]) + amount)),
    )


def _banded_tessellation_color(xn: float, yn: float, rng: random.Random, colors: list[tuple[int, int, int]]) -> tuple[int, int, int]:
    phase1 = 1.7
    phase2 = 5.2
    wave = 0.065 * math.sin(xn * 9.0 + phase1) + 0.045 * math.sin((xn + yn) * 7.0 + phase2) + rng.uniform(-0.08, 0.08)
    # Smaller and lighter shadow field. Earlier versions produced too much black / dark gray.
    dark_boundary = 0.90 - 0.34 * xn + wave * 0.38
    warm_boundary = 0.62 - 0.24 * xn + wave * 0.38
    cool_boundary = 0.32 - 0.10 * xn + wave * 0.30

    if yn > dark_boundary:
        shadow_a = _lift_dark_color(colors[-1], floor=76)
        shadow_b = _lift_dark_color(colors[-2], floor=86)
        col = shadow_a if rng.random() < 0.38 else shadow_b
        if rng.random() < 0.16:
            col = colors[6 % len(colors)]
    elif yn > warm_boundary:
        col = colors[5 % len(colors)] if rng.random() < 0.45 else colors[4 % len(colors)]
        if rng.random() < 0.16:
            col = colors[6 % len(colors)]
    elif yn > cool_boundary:
        col = colors[3 % len(colors)] if rng.random() < 0.56 else colors[2 % len(colors)]
    else:
        roll = rng.random()
        if xn < 0.30 and roll < 0.38:
            col = colors[0 % len(colors)]
        elif roll < 0.66:
            col = colors[1 % len(colors)]
        else:
            col = colors[2 % len(colors)]
    return _lift_dark_color(_shift_color(col, rng.randint(-8, 12)), floor=62)


def _finish(img: Image.Image, brightness: float, saturation: float = 1.0) -> Image.Image:
    if img.mode != "RGB":
        img = img.convert("RGB")
    if abs(brightness - 1.0) > 1e-6:
        img = ImageEnhance.Brightness(img).enhance(brightness)
    if abs(saturation - 1.0) > 1e-6:
        img = ImageEnhance.Color(img).enhance(saturation)
    img = ImageEnhance.Contrast(img).enhance(1.03)
    return img


def _scaled_line_width(base: float | int, scale: float) -> int:
    return max(1, int(round(float(base) * max(0.1, float(scale)))))


def _line_alpha(alpha: int, visibility: float) -> int:
    return max(0, min(255, int(round(alpha * max(0.0, float(visibility))))))


def _line_rgb(color: tuple[int, int, int], lightness: float) -> tuple[int, int, int]:
    amt = max(-1.0, min(1.0, float(lightness)))
    if amt > 0:
        return lerp_color(color, (255, 255, 255), amt)
    if amt < 0:
        return lerp_color(color, (0, 0, 0), -amt)
    return color


def _line_rgba(color: tuple[int, int, int], alpha: int, visibility: float, lightness: float) -> tuple[int, int, int, int]:
    return rgba(_line_rgb(color, lightness), _line_alpha(alpha, visibility))


def _resolve_line_width(value: float | str, rng: random.Random) -> float:
    if isinstance(value, str) and value.strip().lower() in ("random", "rand", ""):
        return rng.uniform(0.2, 5.0)
    return max(0.1, float(value))


def _resolve_line_visibility(value: float | str, rng: random.Random) -> float:
    if isinstance(value, str) and value.strip().lower() in ("random", "rand", ""):
        return rng.uniform(0.0, 5.0)
    return max(0.0, float(value))


def _resolve_line_lightness(value: float | str, rng: random.Random) -> float:
    if isinstance(value, str) and value.strip().lower() in ("random", "rand", ""):
        return rng.uniform(-1.0, 1.0)
    return max(-1.0, min(1.0, float(value)))


def _resolve_penrose_symmetry(value: int | str, rng: random.Random) -> int:
    if isinstance(value, str) and value.strip().lower() in ("random", "rand", ""):
        return rng.choice([5, 6, 7, 8, 9, 10, 12])
    return max(5, int(value))


def _resolve_spirograph_detail(value: SpirographDetail | str, rng: random.Random) -> Literal["normal", "high", "extreme"]:
    text = str(value).strip().lower()
    if text in ("random", "rand", ""):
        return rng.choice(["normal", "high", "extreme"])
    if text in ("normal", "high", "extreme"):
        return text  # type: ignore[return-value]
    raise ValueError("spirograph detail must be one of: random, normal, high, extreme")


def render_wallpaper(
    width: int,
    height: int,
    style: Style,
    rng: random.Random,
    palette: Palette | None = None,
    supersample: int = 2,
    solid: SolidName | Literal["random", "mix"] = "random",
    brightness: float = 1.12,
    polyhedra_render: Literal["wire", "solid", "both", "random"] = "wire",
    polyhedra_opacity: float | int | str = "random",
    tiling: TilingKind = "random",
    saturation: float = 1.0,
    tess_outline_width: float = 1.0,
    line_width: float | str = "random",
    line_visibility: float | str = "random",
    line_lightness: float | str = "random",
    penrose_symmetry: int | str = "random",
    spirograph_detail: SpirographDetail = "high",
    square_octagon_circle_mode: SquareOctagonCircleMode = "random",
    square_octagon_split_mode: SquareOctagonSplitMode = "random",
    square_octagon_gap_mode: SquareOctagonGapMode = "random",
    debug_info: dict[str, object] | None = None,
    gradient_kind: GradientKind = 'random',
    gradient_shape: GradientShape = 'random',
    gradient_color_a: str | None = None,
    gradient_color_b: str | None = None,
    gradient_softness: float | str = 1.0,
) -> Image.Image:
    palette = palette or random_palette(rng)
    resolved_line_width = _resolve_line_width(line_width, rng)
    resolved_line_visibility = _resolve_line_visibility(line_visibility, rng)
    resolved_line_lightness = _resolve_line_lightness(line_lightness, rng)
    resolved_penrose_symmetry = _resolve_penrose_symmetry(penrose_symmetry, rng)
    resolved_spirograph_detail = _resolve_spirograph_detail(spirograph_detail, rng)
    resolved_style = style
    if resolved_style == "random":
        resolved_style = rng.choice(["fractal", "tiling", "geometric", "polyhedra", "mixed", "penrose", "hyperbolic", "lowpoly", "crystal", "rosette", "mandala", "spirograph", "tessellation", "gradient"])  # type: ignore[assignment]
    if debug_info is not None:
        debug_info["resolved_style"] = resolved_style

    if resolved_style == "fractal":
        img = fractal_wallpaper(width, height, rng, palette)
    elif resolved_style == 'gradient':
        img = gradient_wallpaper(
            width, height, rng, palette, supersample, gradient_kind, gradient_shape,
            gradient_color_a, gradient_color_b, gradient_softness,
        )
    elif resolved_style == "tiling":
        img = islamic_inspired_tiling(width, height, rng, palette, supersample, line_width_scale=resolved_line_width, line_visibility=resolved_line_visibility, line_lightness=resolved_line_lightness)
    elif resolved_style == "geometric":
        img = geometric_wallpaper(width, height, rng, palette, supersample, line_width_scale=resolved_line_width, line_visibility=resolved_line_visibility, line_lightness=resolved_line_lightness)
    elif resolved_style == "polyhedra":
        img = platonic_solid_wallpaper(width, height, rng, palette, supersample, solid, polyhedra_render, polyhedra_opacity)
    elif resolved_style == "mixed":
        img = mixed_wallpaper(width, height, rng, palette, supersample, solid, polyhedra_render, polyhedra_opacity, tiling, tess_outline_width, resolved_line_width, resolved_line_visibility, resolved_line_lightness, resolved_penrose_symmetry, resolved_spirograph_detail, square_octagon_circle_mode, square_octagon_split_mode, square_octagon_gap_mode)
    elif resolved_style == "penrose":
        img = penrose_style_quasiperiodic_tiling(width, height, rng, palette, supersample, line_width_scale=resolved_line_width, line_visibility=resolved_line_visibility, line_lightness=resolved_line_lightness, symmetry=resolved_penrose_symmetry)
    elif resolved_style == "hyperbolic":
        img = hyperbolic_tessellation_wallpaper(width, height, rng, palette, supersample, line_width_scale=resolved_line_width, line_visibility=resolved_line_visibility, line_lightness=resolved_line_lightness)
    elif resolved_style == "lowpoly":
        img = lowpoly_wallpaper(width, height, rng, palette, supersample)
    elif resolved_style == "crystal":
        img = crystal_wallpaper(width, height, rng, palette, supersample)
    elif resolved_style == "rosette":
        img = rosette_wallpaper(width, height, rng, palette, supersample, line_width_scale=resolved_line_width, line_visibility=resolved_line_visibility, line_lightness=resolved_line_lightness)
    elif resolved_style == "mandala":
        img = mandala_wallpaper(width, height, rng, palette, supersample, line_width_scale=resolved_line_width, line_visibility=resolved_line_visibility, line_lightness=resolved_line_lightness)
    elif resolved_style == "spirograph":
        img = spirograph_wallpaper(width, height, rng, palette, supersample, line_width_scale=resolved_line_width, line_visibility=resolved_line_visibility, line_lightness=resolved_line_lightness, detail=resolved_spirograph_detail)
    elif resolved_style == "tessellation":
        img = tessellation_wallpaper(width, height, rng, palette, supersample, tiling=tiling, outline_scale=tess_outline_width, line_width_scale=resolved_line_width, line_visibility=resolved_line_visibility, line_lightness=resolved_line_lightness, circle_mode=square_octagon_circle_mode, split_mode=square_octagon_split_mode, gap_mode=square_octagon_gap_mode)
    elif resolved_style == "hexmosaic":
        img = tessellation_wallpaper(width, height, rng, palette, supersample, tiling="hex", outline_scale=tess_outline_width, line_width_scale=resolved_line_width, line_visibility=resolved_line_visibility, line_lightness=resolved_line_lightness, circle_mode=square_octagon_circle_mode, split_mode=square_octagon_split_mode, gap_mode=square_octagon_gap_mode)
    else:
        raise ValueError(f"Unknown style: {resolved_style}")
    return _finish(img, brightness, saturation)


def _gradient_image(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    kind: str,
    softness: float = 1.0,
    shuffle_colors: bool = True,
) -> Image.Image:
    angle = rng.uniform(0.0, math.tau)
    scale = max(1, min(width, height))
    horizontal = (
        np.arange(width, dtype=np.float32)[None, :] - width * rng.uniform(0.25, 0.75)
    ) / scale
    vertical = (
        np.arange(height, dtype=np.float32)[:, None] - height * rng.uniform(0.25, 0.75)
    ) / scale
    along = horizontal * math.cos(angle) + vertical * math.sin(angle)
    across = -horizontal * math.sin(angle) + vertical * math.cos(angle)
    if kind == 'radial':
        values = np.hypot(along, across)
    elif kind == 'square':
        values = np.maximum(np.abs(along), np.abs(across))
    elif kind == 'waves':
        values = along + 0.18 * np.sin(across * rng.uniform(5.0, 12.0))
    else:
        values = along
    values = (values - values.min()) / max(1e-9, float(values.max() - values.min()))
    values = values * values * (3.0 - 2.0 * values)
    colors = list(palette.colors)
    if shuffle_colors:
        rng.shuffle(colors)
    if softness < 1.0 and len(colors) > 1:
        positions = values * (len(colors) - 1)
        stops = np.minimum(np.floor(positions), len(colors) - 2)
        fractions = positions - stops
        if softness == 0.0:
            fractions = (fractions >= 0.5).astype(np.float32)
        else:
            fractions = np.clip((fractions - 0.5) / softness + 0.5, 0.0, 1.0)
        values = (stops + fractions) / (len(colors) - 1)
    elif softness > 1.0:
        values = (values - 0.5) / softness + 0.5
    blend_palette = Palette(palette.name, tuple(colors), palette.pack)
    return Image.fromarray(gradient_lookup(values, blend_palette)).convert('RGBA')


def gradient_wallpaper(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    supersample: int = 2,
    kind: GradientKind = 'random',
    shape: GradientShape = 'random',
    color_a: str | None = None,
    color_b: str | None = None,
    softness: float | str = 1.0,
) -> Image.Image:
    if kind not in GRADIENT_KINDS:
        raise ValueError(f'Unknown gradient kind: {kind}')
    if shape not in GRADIENT_SHAPES:
        raise ValueError(f'Unknown gradient shape: {shape}')
    softness = rng.uniform(0.0, 5.0) if softness == 'random' else float(softness)
    if not 0.0 <= softness <= 5.0:
        raise ValueError('Gradient softness must be between 0 and 5.')
    if (color_a is None) != (color_b is None):
        raise ValueError('Provide both gradient colours A and B, or neither.')
    shuffle_colors = color_a is None
    if color_a is not None and color_b is not None:
        palette = Palette('custom_gradient', (hex_to_rgb(color_a), hex_to_rgb(color_b)))
    resolved_kind = rng.choice(GRADIENT_KINDS[1:]) if kind == 'random' else kind
    resolved_shape = rng.choice(GRADIENT_SHAPES[1:]) if shape == 'random' else shape
    canvas = _gradient_image(
        width, height, rng, palette, resolved_kind, softness, shuffle_colors
    )
    if resolved_shape == 'none':
        return canvas

    scale = max(1, min(4, int(supersample)))
    unit = min(width, height)
    shape_choices = ('circles', 'squares', 'lines', 'rings')
    for _ in range(rng.randint(9, 20)):
        current_shape = rng.choice(shape_choices) if resolved_shape == 'mixed' else resolved_shape
        size = max(4, int(unit * rng.uniform(0.12, 0.48)))
        tile_width = size
        tile_height = size
        if current_shape == 'lines':
            tile_width = max(4, int(unit * rng.uniform(0.30, 1.10)))
            tile_height = max(3, int(unit * rng.uniform(0.008, 0.045)))
        tile = _gradient_image(
            tile_width * scale, tile_height * scale, rng, palette, resolved_kind,
            softness, shuffle_colors,
        )
        mask = Image.new('L', tile.size, 0)
        draw = ImageDraw.Draw(mask)
        bounds = (0, 0, tile.width - 1, tile.height - 1)
        opacity = rng.randint(155, 235)
        if current_shape in ('circles', 'rings'):
            draw.ellipse(bounds, fill=opacity)
            if current_shape == 'rings':
                inset = max(1, int(tile.width * rng.uniform(0.08, 0.22)))
                draw.ellipse(
                    (inset, inset, tile.width - 1 - inset, tile.height - 1 - inset),
                    fill=0,
                )
        elif current_shape == 'lines':
            draw.rounded_rectangle(bounds, radius=tile.height // 2, fill=opacity)
        else:
            draw.rectangle(bounds, fill=opacity)
        tile.putalpha(mask)
        tile = tile.rotate(rng.uniform(0.0, 360.0), Image.Resampling.BICUBIC, expand=True)
        tile = tile.resize(
            (max(1, tile.width // scale), max(1, tile.height // scale)),
            Image.Resampling.LANCZOS,
        )
        center_x = int(rng.uniform(0.0, 1.0) * width)
        center_y = int(rng.uniform(0.0, 1.0) * height)
        canvas.alpha_composite(tile, (center_x - tile.width // 2, center_y - tile.height // 2))
    return canvas


def fractal_wallpaper(width: int, height: int, rng: random.Random, palette: Palette) -> Image.Image:
    aspect = width / height
    kind = rng.choice(["julia", "julia", "mandelbrot", "burning_ship"])
    max_iter = rng.randint(90, 190)

    if kind == "julia":
        seeds = [
            complex(-0.7269, 0.1889),
            complex(-0.70176, -0.3842),
            complex(0.285, 0.01),
            complex(-0.835, -0.2321),
            complex(-0.8, 0.156),
            complex(0.355, 0.355),
        ]
        c = rng.choice(seeds) + complex(rng.uniform(-0.018, 0.018), rng.uniform(-0.018, 0.018))
        span_y = rng.uniform(2.3, 3.35)
        center = complex(rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12))
    elif kind == "mandelbrot":
        locations = [
            (complex(-0.75, 0.0), 2.85),
            (complex(-0.743643887, 0.131825904), rng.uniform(0.018, 0.055)),
            (complex(-0.1011, 0.9563), rng.uniform(0.15, 0.42)),
            (complex(-1.25066, 0.02012), rng.uniform(0.04, 0.14)),
        ]
        center, span_y = rng.choice(locations)
        center += complex(rng.uniform(-span_y * 0.04, span_y * 0.04), rng.uniform(-span_y * 0.04, span_y * 0.04))
    else:
        center = complex(rng.uniform(-0.55, -0.35), rng.uniform(-0.65, -0.35))
        span_y = rng.uniform(1.6, 2.4)

    span_x = span_y * aspect
    x = np.linspace(center.real - span_x / 2, center.real + span_x / 2, width, dtype=np.float64)
    y = np.linspace(center.imag - span_y / 2, center.imag + span_y / 2, height, dtype=np.float64)
    xx, yy = np.meshgrid(x, y)
    grid = xx + 1j * yy

    if kind == "julia":
        z = grid.copy()
        c_grid = np.full_like(grid, c)
    else:
        z = np.zeros_like(grid)
        c_grid = grid

    smooth = np.zeros((height, width), dtype=np.float32)
    mask = np.ones((height, width), dtype=bool)

    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        for i in range(max_iter):
            if kind == "burning_ship":
                zz = z[mask]
                z[mask] = (np.abs(zz.real) + 1j * np.abs(zz.imag)) ** 2 + c_grid[mask]
            else:
                z[mask] = z[mask] * z[mask] + c_grid[mask]
            escaped = mask & (np.abs(z) > 2.0)
            if escaped.any():
                mag = np.abs(z[escaped])
                smooth[escaped] = i + 1 - np.log2(np.log(np.maximum(mag, 2.000001)))
                mask[escaped] = False
            if not mask.any():
                break

    values = smooth / max(1.0, float(max_iter))
    values[mask] = 0.0
    values = np.clip(values, 0, 1)
    values = np.power(values, rng.uniform(0.40, 0.95))

    yy_norm, xx_norm = np.mgrid[0:height, 0:width]
    waves = 0.035 * np.sin((xx_norm / width * rng.uniform(5, 14) + yy_norm / height * rng.uniform(3, 9)) * math.tau)
    values = np.clip(values + waves.astype(np.float32), 0.0, 1.0)

    rgb = gradient_lookup(values, palette)
    rgb = add_vignette(rgb, strength=rng.uniform(0.05, 0.18))
    img = Image.fromarray(rgb, mode="RGB").convert("RGBA")

    if rng.random() < 0.65:
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        line_color = rgba(palette.foreground, rng.randint(18, 44))
        step = rng.randint(70, 140)
        for x0 in range(-step, width + step, step):
            d.arc([x0 - step, height * 0.12, x0 + step * 2, height * 0.88], 250, 110, fill=line_color, width=1)
        overlay = overlay.filter(ImageFilter.GaussianBlur(rng.uniform(0.2, 0.9)))
        img.alpha_composite(overlay)
    return img.convert("RGB")


def islamic_inspired_tiling(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    supersample: int = 2,
    line_width_scale: float = 1.0,
    line_visibility: float = 1.0,
    line_lightness: float = 0.0,
) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = new_gradient_canvas(w, h, palette, rng)
    img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=5))
    d = ImageDraw.Draw(img)

    symmetry = rng.choice([6, 8, 8, 10, 12])
    base_spacing = rng.uniform(min(w, h) / 9.0, min(w, h) / 5.2)
    spacing = max(90 * ss, base_spacing)
    dx = spacing
    dy = spacing * (math.sqrt(3) / 2 if symmetry in (6, 12) else 0.88)
    angle = rng.random() * math.tau

    centers: list[tuple[float, float]] = []
    row = 0
    y = -dy
    while y <= h + dy:
        offset = (row % 2) * dx * 0.5
        x = -dx + offset
        while x <= w + dx:
            centers.append((x, y))
            x += dx
        y += dy
        row += 1

    lattice = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lattice)
    lattice_color = _line_rgba(palette.foreground, rng.randint(26, 58), line_visibility, line_lightness)
    for cx, cy in centers:
        for nx, ny in ((cx + dx, cy), (cx + dx * 0.5, cy + dy), (cx - dx * 0.5, cy + dy)):
            if -dx <= nx <= w + dx and -dy <= ny <= h + dy:
                ld.line([(cx, cy), (nx, ny)], fill=lattice_color, width=_scaled_line_width(ss * rng.uniform(0.55, 1.2), line_width_scale))
    lattice = lattice.filter(ImageFilter.GaussianBlur(rng.uniform(0.15, 0.8) * ss))
    img.alpha_composite(lattice)

    outer = spacing * rng.uniform(0.26, 0.36)
    for i, (cx, cy) in enumerate(centers):
        local_angle = angle + (i % 4) * math.tau / symmetry / 2
        fill_col = palette.pick(rng, alpha=rng.randint(16, 36))
        line_col = _line_rgba(rng.choice(palette.colors), rng.randint(95, 165), line_visibility, line_lightness)
        soft_col = _line_rgba(lerp_color(palette.colors[1], palette.foreground, 0.55), rng.randint(36, 70), line_visibility, line_lightness)
        radius_jitter = rng.uniform(0.88, 1.12)
        r_outer = outer * radius_jitter
        r_inner = r_outer * rng.uniform(0.38, 0.56)

        star = star_polygon(cx, cy, r_outer, r_inner, symmetry, local_angle)
        draw_soft_polygon(img, star, fill=fill_col, outline=soft_col, width=_scaled_line_width(ss * 1.2, line_width_scale), blur=0)

        poly = regular_polygon(cx, cy, r_outer * rng.uniform(0.68, 0.82), max(5, symmetry // 2), local_angle + math.pi / symmetry)
        draw_soft_polygon(img, poly, fill=None, outline=line_col, width=_scaled_line_width(ss * rng.uniform(1.0, 2.0), line_width_scale), blur=0)

        inner_star = star_polygon(cx, cy, r_outer * 0.44, r_outer * 0.18, max(5, symmetry // 2), -local_angle)
        draw_soft_polygon(img, inner_star, fill=rgba(palette.background, rng.randint(24, 48)), outline=_line_rgba(palette.foreground, rng.randint(90, 155), line_visibility, line_lightness), width=_scaled_line_width(ss * 1.1, line_width_scale), blur=0)

        if rng.random() < 0.38:
            rr = r_outer * rng.uniform(0.12, 0.2)
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=_line_rgba(palette.foreground, rng.randint(56, 110), line_visibility, line_lightness), width=_scaled_line_width(ss, line_width_scale))

    trace = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(trace)
    trace_col = _line_rgba(palette.foreground, rng.randint(30, 62), line_visibility, line_lightness)
    gap = spacing * rng.uniform(0.48, 0.76)
    for k in range(int(-h // gap) - 2, int(w // gap) + 4):
        x0 = k * gap
        td.line([(x0, -h * 0.1), (x0 + h * 1.1, h * 1.1)], fill=trace_col, width=_scaled_line_width(ss * 0.75, line_width_scale))
        if rng.random() < 0.7:
            td.line([(x0, h * 1.1), (x0 + h * 1.1, -h * 0.1)], fill=trace_col, width=_scaled_line_width(ss * 0.5, line_width_scale))
    trace = trace.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 1.2) * ss))
    img.alpha_composite(trace)

    return downsample(img.convert("RGB"), ss)


def geometric_wallpaper(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    supersample: int = 2,
    line_width_scale: float = 1.0,
    line_visibility: float = 1.0,
    line_lightness: float = 0.0,
) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = new_gradient_canvas(w, h, palette, rng)
    img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=6))
    d = ImageDraw.Draw(img)

    line_count = rng.randint(16, 34)
    amp = h * rng.uniform(0.018, 0.055)
    period = w / rng.uniform(1.2, 3.2)
    for j in range(line_count):
        y0 = h * (j + 0.5) / line_count + rng.uniform(-h * 0.01, h * 0.01)
        phase = rng.random() * math.tau
        pts = []
        for x in range(-20 * ss, w + 20 * ss, max(6, 8 * ss)):
            y = y0 + math.sin(x / period * math.tau + phase) * amp + math.sin(x / period * 0.37 * math.tau + phase * 0.5) * amp * 0.45
            pts.append((x, y))
        d.line(pts, fill=_line_rgba(palette.foreground, rng.randint(20, 50), line_visibility, line_lightness), width=_scaled_line_width(ss * rng.uniform(0.7, 1.4), line_width_scale), joint="curve")

    for _ in range(rng.randint(8, 18)):
        cx = rng.uniform(-w * 0.1, w * 1.1)
        cy = rng.uniform(-h * 0.1, h * 1.1)
        r = rng.uniform(min(w, h) * 0.08, min(w, h) * 0.34)
        col = palette.pick(rng, alpha=rng.randint(14, 34))
        outline = _line_rgba(palette.foreground, rng.randint(24, 56), line_visibility, line_lightness)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=outline, width=_scaled_line_width(ss * rng.uniform(0.7, 1.8), line_width_scale))
        layer = layer.filter(ImageFilter.GaussianBlur(rng.uniform(0.0, 1.6) * ss))
        img.alpha_composite(layer)

    for _ in range(rng.randint(28, 58)):
        cx = rng.uniform(0, w)
        cy = rng.uniform(0, h)
        sides = rng.choice([3, 4, 5, 6, 8, 10, 12])
        r = rng.uniform(min(w, h) * 0.018, min(w, h) * 0.08)
        angle = rng.random() * math.tau
        pts = regular_polygon(cx, cy, r, sides, angle)
        if rng.random() < 0.5:
            pts = star_polygon(cx, cy, r, r * rng.uniform(0.35, 0.62), max(5, sides), angle)
        fill = palette.pick(rng, alpha=rng.randint(10, 28))
        outline = _line_rgba(palette.foreground, rng.randint(55, 110), line_visibility, line_lightness)
        draw_soft_polygon(img, pts, fill=fill, outline=outline, width=_scaled_line_width(ss * rng.uniform(0.8, 2.0), line_width_scale), blur=0)

    focal_x = rng.uniform(w * 0.28, w * 0.72)
    focal_y = rng.uniform(h * 0.28, h * 0.72)
    sides = rng.choice([4, 5, 6, 8, 12])
    for k in range(rng.randint(6, 12)):
        r = min(w, h) * (0.12 + 0.035 * k)
        pts = regular_polygon(focal_x, focal_y, r, sides, rng.random() * math.tau + k * 0.19)
        draw_soft_polygon(img, pts, fill=None, outline=_line_rgba(palette.foreground, max(22, 96 - k * 5), line_visibility, line_lightness), width=_scaled_line_width(ss * (2.4 - k * 0.08), line_width_scale), blur=0)

    return downsample(img.convert("RGB"), ss)


def _convex_hull_faces(vertices: np.ndarray, eps: float = 1e-7) -> list[tuple[int, ...]]:
    n = len(vertices)
    face_sets: dict[tuple[int, ...], tuple[np.ndarray, float]] = {}
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                normal = np.cross(vertices[j] - vertices[i], vertices[k] - vertices[i])
                norm = float(np.linalg.norm(normal))
                if norm < eps:
                    continue
                d = float(np.dot(normal, vertices[i]))
                signed = vertices @ normal - d
                if np.all(signed <= eps) or np.all(signed >= -eps):
                    idx = tuple(sorted(int(t) for t in np.where(np.abs(signed) <= 1e-6)[0]))
                    if len(idx) < 3:
                        continue
                    key = idx
                    if key not in face_sets:
                        face_sets[key] = (normal, d)
    return list(face_sets.keys())


@lru_cache(maxsize=None)
def _solid_faces(name: SolidName) -> tuple[tuple[int, ...], ...]:
    """Return convex-hull face index sets for a Platonic solid. Cached for speed."""
    return tuple(_convex_hull_faces(make_solid(name).vertices))


def _order_face_vertices(vertices: np.ndarray, face: tuple[int, ...]) -> list[int]:
    pts = vertices[list(face)]
    centroid = pts.mean(axis=0)
    normal = np.cross(pts[1] - pts[0], pts[2] - pts[0])
    normal = normal / max(1e-9, float(np.linalg.norm(normal)))
    ref = pts[0] - centroid
    ref = ref / max(1e-9, float(np.linalg.norm(ref)))
    ref2 = np.cross(normal, ref)
    ref2 = ref2 / max(1e-9, float(np.linalg.norm(ref2)))
    angs = []
    for idx in face:
        v = vertices[idx] - centroid
        x = float(np.dot(v, ref))
        y = float(np.dot(v, ref2))
        angs.append((math.atan2(y, x), idx))
    angs.sort()
    return [idx for _, idx in angs]


def _draw_solid(
    img: Image.Image,
    name: SolidName,
    rng: random.Random,
    cx: float,
    cy: float,
    scale: float,
    palette: Palette,
    line_width: int = 2,
    glow: bool = False,
    alpha: int = 255,
    render_mode: Literal["wire", "solid", "both"] = "wire",
    face_opacity: float | int | str = "random",
) -> None:
    """Draw a Platonic solid.

    For solid/both modes, filled faces are rendered onto a separate RGBA layer and
    then alpha-composited back onto the main image. This makes face opacity behave
    predictably and ensures values like 0.1 and 1.0 are visually distinct.
    """
    solid = make_solid(name)
    rotated = rotate(solid.vertices, random_rotation(rng))
    pts = project(rotated, cx, cy, scale, perspective=rng.uniform(2.5, 3.8))
    d = ImageDraw.Draw(img, "RGBA")

    if render_mode in ("solid", "both"):
        face_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        fd = ImageDraw.Draw(face_layer, "RGBA")
        faces = _solid_faces(name)
        face_polys: list[tuple[float, list[tuple[float, float]], tuple[int, int, int, int], tuple[int, int, int, int]]] = []
        face_palette = palette.colors[1:] or palette.colors
        face_alpha_base = _resolve_polyhedra_opacity(face_opacity, rng)
        color_offset = rng.randrange(len(face_palette))

        for face_index, face in enumerate(faces):
            ordered = _order_face_vertices(rotated, face)
            depth = float(np.mean(rotated[ordered, 2]))
            poly = [tuple(pts[i]) for i in ordered]
            raw_col = face_palette[(face_index + color_offset) % len(face_palette)]
            t = (depth + 1.0) / 2.0

            # Modest lighting keeps solids readable while preserving palette color.
            lit_col = lerp_color(palette.background, raw_col, 0.48 + 0.38 * t)
            lit_col = lerp_color(lit_col, palette.foreground, 0.04 + 0.14 * t)

            face_alpha = face_alpha_base
            outline_alpha = max(0, int(face_alpha_base * (0.22 if render_mode == "both" else 0.32)))
            face_col = rgba(lit_col, face_alpha)
            outline_col = rgba(palette.foreground, outline_alpha)
            face_polys.append((depth, poly, face_col, outline_col))

        # Painter's algorithm: back to front.
        for depth, poly, face_col, outline_col in sorted(face_polys, key=lambda item: item[0]):
            fd.polygon(poly, fill=face_col)
            if render_mode == "solid" and outline_col[3] > 0:
                fd.line(poly + [poly[0]], fill=outline_col, width=max(1, line_width // 2))

        img.alpha_composite(face_layer)

    if render_mode in ("wire", "both"):
        edge_data: list[tuple[float, int, int]] = []
        for i, j in solid.edges:
            depth = float((rotated[i, 2] + rotated[j, 2]) / 2)
            edge_data.append((depth, i, j))
        edge_data.sort()

        for depth, i, j in edge_data:
            t = (depth + 1.0) / 2.0
            col = rgba(lerp_color(palette.colors[1], palette.foreground, t), int(alpha * (0.50 + 0.50 * t)))
            line = [tuple(pts[i]), tuple(pts[j])]
            if glow and t > 0.42:
                draw_glow_line(img, line, col, line_width, glow=max(2, int(line_width * 2.4)))
            else:
                d.line(line, fill=col, width=line_width)

        node_r = max(1, int(line_width * 1.35))
        for idx, p in enumerate(pts):
            t = (rotated[idx, 2] + 1.0) / 2.0
            col = rgba(palette.foreground, int(alpha * (0.30 + 0.50 * t)))
            x, y = float(p[0]), float(p[1])
            d.ellipse([x - node_r, y - node_r, x + node_r, y + node_r], fill=col)


def platonic_solid_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2, solid: SolidName | Literal["random", "mix"] = "random", polyhedra_render: PolyhedraRender = "wire", polyhedra_opacity: float | int | str = "random") -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = new_gradient_canvas(w, h, palette, rng)
    img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=5))
    resolved_render = _resolve_polyhedra_render(polyhedra_render, rng)

    names = all_solid_names()
    central: SolidName = rng.choice(names) if solid in ("random", "mix") else solid
    mix = solid == "mix" or rng.random() < 0.35

    spacing = min(w, h) * rng.uniform(0.13, 0.22)
    cols = int(w // spacing) + 3
    rows = int(h // spacing) + 3
    for row in range(rows):
        for col in range(cols):
            cx = (col - 1) * spacing + (row % 2) * spacing * 0.45 + rng.uniform(-spacing * 0.12, spacing * 0.12)
            cy = (row - 1) * spacing * 0.88 + rng.uniform(-spacing * 0.12, spacing * 0.12)
            if cx < -spacing or cy < -spacing or cx > w + spacing or cy > h + spacing:
                continue
            name = rng.choice(names) if mix else central
            _draw_solid(img, name, rng, cx, cy, scale=spacing * rng.uniform(0.18, 0.34), palette=palette, line_width=max(1, int(ss * rng.uniform(0.7, 1.4))), alpha=rng.randint(48, 100), render_mode=resolved_render, face_opacity=polyhedra_opacity)

    rings = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rings)
    cx, cy = w * 0.5, h * 0.5
    for k in range(rng.randint(4, 9)):
        rx = min(w, h) * (0.17 + k * rng.uniform(0.032, 0.055))
        ry = rx * rng.uniform(0.58, 1.15)
        bbox = [cx - rx, cy - ry, cx + rx, cy + ry]
        rd.ellipse(bbox, outline=rgba(palette.foreground, max(16, 64 - k * 4)), width=max(1, int(ss * rng.uniform(0.6, 1.4))))
    rings = rings.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 1.2) * ss))
    img.alpha_composite(rings)

    _draw_solid(img, central, rng, w * rng.uniform(0.42, 0.58), h * rng.uniform(0.42, 0.58), scale=min(w, h) * rng.uniform(0.22, 0.34), palette=palette, line_width=max(2, int(ss * rng.uniform(2.2, 4.2))), glow=True, alpha=rng.randint(160, 225), render_mode=resolved_render, face_opacity=polyhedra_opacity)
    return downsample(img.convert("RGB"), ss)


def lowpoly_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    # Smooth color field similar to low-poly pastel wallpapers.
    y, x = np.mgrid[0:h, 0:w]
    nx = x / max(1, w - 1)
    ny = y / max(1, h - 1)
    base = np.zeros((h, w, 3), dtype=np.float32)
    corners = np.array(palette.colors[:4], dtype=np.float32)
    top = corners[0] * (1 - nx[..., None]) + corners[1] * nx[..., None]
    bottom = corners[2] * (1 - nx[..., None]) + np.array(palette.foreground, dtype=np.float32) * nx[..., None]
    base = top * (1 - ny[..., None]) + bottom * ny[..., None]

    for _ in range(rng.randint(3, 6)):
        cx = rng.uniform(0.1, 0.9) * w
        cy = rng.uniform(0.1, 0.9) * h
        sigma = min(w, h) * rng.uniform(0.16, 0.34)
        weight = rng.uniform(0.35, 0.85)
        col = np.array(rng.choice(palette.colors), dtype=np.float32)
        g = np.exp(-(((x - cx) ** 2 + (y - cy) ** 2) / (2 * sigma * sigma))) * weight
        base = base * (1 - g[..., None]) + col * g[..., None]

    base = np.clip(base, 0, 255).astype(np.uint8)
    img = Image.fromarray(base, mode="RGB").convert("RGBA")

    points: list[tuple[float, float]] = []
    step = min(w, h) * rng.uniform(0.06, 0.10)
    rows = int(h // step) + 3
    cols = int(w // step) + 3
    jitter = step * 0.38
    for row in range(rows):
        for col in range(cols):
            px = (col - 1) * step + rng.uniform(-jitter, jitter)
            py = (row - 1) * step + rng.uniform(-jitter, jitter)
            points.append((px, py))

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    def sample_color(cx: float, cy: float) -> tuple[int, int, int, int]:
        ix = int(max(0, min(w - 1, cx)))
        iy = int(max(0, min(h - 1, cy)))
        r, g, b = base[iy, ix]
        lift = rng.randint(8, 22)
        return min(255, int(r) + lift), min(255, int(g) + lift), min(255, int(b) + lift), rng.randint(172, 235)

    idx = 0
    for row in range(rows - 1):
        for col in range(cols - 1):
            p00 = points[row * cols + col]
            p10 = points[row * cols + col + 1]
            p01 = points[(row + 1) * cols + col]
            p11 = points[(row + 1) * cols + col + 1]
            tris = [(p00, p10, p11), (p00, p11, p01)] if ((row + col + idx) % 2 == 0) else [(p00, p10, p01), (p10, p11, p01)]
            idx += 1
            for tri in tris:
                cx = sum(p[0] for p in tri) / 3
                cy = sum(p[1] for p in tri) / 3
                fill = sample_color(cx, cy)
                d.polygon(tri, fill=fill)
                if rng.random() < 0.72:
                    edge = (*fill[:3], min(255, fill[3] + 12))
                    d.line([tri[0], tri[1], tri[2], tri[0]], fill=edge, width=max(1, int(ss * 0.5)))

    layer = layer.filter(ImageFilter.GaussianBlur(rng.uniform(0.15, 0.35) * ss))
    img.alpha_composite(layer)
    img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=3))
    return downsample(img.convert("RGB"), ss)


def crystal_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2) -> Image.Image:
    """Vivid angular crystalline shards with directional light and sharp triangle facets."""
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    y, x = np.mgrid[0:h, 0:w]
    nx = x / max(1, w - 1)
    ny = y / max(1, h - 1)
    c_left = np.array(palette.colors[1], dtype=np.float32)
    c_mid = np.array(palette.colors[2], dtype=np.float32)
    c_right = np.array(palette.foreground, dtype=np.float32)
    c_warm = np.array(palette.colors[3], dtype=np.float32)
    grad = nx[..., None]
    base = c_left * (1 - grad) + c_right * grad
    diagonal = np.clip(1.0 - abs(ny - (0.62 - 0.28 * nx)) * 2.6, 0, 1)[..., None]
    base = base * (1 - diagonal * 0.55) + c_mid * diagonal * 0.55
    glow = np.exp(-(((x - w * rng.uniform(0.18, 0.38)) ** 2 + (y - h * rng.uniform(0.10, 0.38)) ** 2) / (2 * (min(w, h) * 0.26) ** 2)))[..., None]
    base = base * (1 - glow * 0.62) + c_warm * glow * 0.62
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    step = min(w, h) * rng.uniform(0.075, 0.12)
    rows = int(h // step) + 3
    cols = int(w // step) + 3
    jitter = step * rng.uniform(0.42, 0.65)
    points: list[tuple[float, float]] = []
    for row in range(rows):
        for col in range(cols):
            ridge = h * (0.58 - 0.26 * (col / max(1, cols - 1)))
            px = (col - 1) * step + rng.uniform(-jitter, jitter)
            py = (row - 1) * step + rng.uniform(-jitter, jitter)
            if abs(py - ridge) < step * 1.4:
                py += rng.uniform(-step * 0.45, step * 0.45)
            points.append((px, py))

    def color_at(px: float, py: float) -> tuple[int, int, int, int]:
        ix = int(max(0, min(w - 1, px)))
        iy = int(max(0, min(h - 1, py)))
        r, g, b = base[iy, ix]
        drift = rng.choice([-1, 1]) * rng.randint(10, 36)
        return max(0, min(255, int(r) + drift)), max(0, min(255, int(g) + drift)), max(0, min(255, int(b) + drift)), rng.randint(150, 230)

    for row in range(rows - 1):
        for col in range(cols - 1):
            p00 = points[row * cols + col]
            p10 = points[row * cols + col + 1]
            p01 = points[(row + 1) * cols + col]
            p11 = points[(row + 1) * cols + col + 1]
            if rng.random() < 0.5:
                tris = [(p00, p10, p11), (p00, p11, p01)]
            else:
                tris = [(p00, p10, p01), (p10, p11, p01)]
            for tri in tris:
                cx = sum(p[0] for p in tri) / 3
                cy = sum(p[1] for p in tri) / 3
                fill = color_at(cx, cy)
                d.polygon(tri, fill=fill)
                if rng.random() < 0.54:
                    d.line([tri[0], tri[1], tri[2], tri[0]], fill=rgba(lerp_color(fill[:3], (255, 255, 255), 0.45), rng.randint(18, 52)), width=max(1, int(ss * 0.65)))

    # Large transparent shards over the mesh.
    for _ in range(rng.randint(10, 18)):
        cx = rng.uniform(-w * 0.1, w * 1.1)
        cy = rng.uniform(0, h)
        radius = min(w, h) * rng.uniform(0.08, 0.22)
        pts = regular_polygon(cx, cy, radius, rng.choice([3, 4, 5]), rng.random() * math.tau)
        col = rng.choice(palette.colors[1:])
        draw_soft_polygon(layer, pts, fill=rgba(col, rng.randint(18, 46)), outline=rgba((255, 255, 255), rng.randint(16, 40)), width=max(1, int(ss * 0.8)), blur=0)

    layer = layer.filter(ImageFilter.GaussianBlur(rng.uniform(0.05, 0.18) * ss))
    img.alpha_composite(layer)
    return downsample(img.convert("RGB"), ss)


def _subdivide_penrose(triangles: list[tuple[int, complex, complex, complex]]) -> list[tuple[int, complex, complex, complex]]:
    out: list[tuple[int, complex, complex, complex]] = []
    for color, a, b, c in triangles:
        if color == 0:  # thin Robinson triangle
            p = a + (b - a) / PHI
            out.append((0, c, p, b))
            out.append((1, p, c, a))
        else:  # thick Robinson triangle
            q = b + (a - b) / PHI
            r = b + (c - b) / PHI
            out.append((1, r, c, a))
            out.append((1, q, r, b))
            out.append((0, r, q, a))
    return out


def penrose_style_quasiperiodic_tiling(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    supersample: int = 2,
    line_width_scale: float = 1.0,
    line_visibility: float = 1.0,
    line_lightness: float = 0.0,
    symmetry: int = 5,
) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = new_gradient_canvas(w, h, palette, rng)
    img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=4))

    triangles: list[tuple[int, complex, complex, complex]] = []
    angle0 = rng.random() * math.tau
    spokes = max(6, int(symmetry) * 2)
    for i in range(spokes):
        b = complex(math.cos(angle0 + (2 * i - 1) * math.pi / spokes), math.sin(angle0 + (2 * i - 1) * math.pi / spokes))
        c = complex(math.cos(angle0 + (2 * i + 1) * math.pi / spokes), math.sin(angle0 + (2 * i + 1) * math.pi / spokes))
        if i % 2 == 0:
            b, c = c, b
        triangles.append((0, 0j, b, c))

    depth = rng.randint(6, 8)
    for _ in range(depth):
        triangles = _subdivide_penrose(triangles)

    scale = max(w, h) * rng.uniform(0.62, 0.84)
    ox = w * rng.uniform(0.45, 0.55)
    oy = h * rng.uniform(0.45, 0.55)

    fill_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    edge_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fill_layer)
    ed = ImageDraw.Draw(edge_layer)

    for color, a, b, c in triangles:
        pts = [(ox + a.real * scale, oy + a.imag * scale), (ox + b.real * scale, oy + b.imag * scale), (ox + c.real * scale, oy + c.imag * scale)]
        if color == 0:
            fill = rgba(lerp_color(palette.colors[1], palette.colors[3], 0.45), rng.randint(16, 34))
            outline = _line_rgba(palette.foreground, rng.randint(52, 108), line_visibility, line_lightness)
        else:
            fill = rgba(lerp_color(palette.colors[2], palette.foreground, 0.35), rng.randint(12, 28))
            outline = _line_rgba(palette.foreground, rng.randint(42, 95), line_visibility, line_lightness)
        fd.polygon(pts, fill=fill)
        ed.line([pts[0], pts[1], pts[2], pts[0]], fill=outline, width=_scaled_line_width(ss * 0.9, line_width_scale))

    fill_layer = fill_layer.filter(ImageFilter.GaussianBlur(rng.uniform(0.25, 0.55) * ss))
    edge_layer = edge_layer.filter(ImageFilter.GaussianBlur(rng.uniform(0.05, 0.2) * ss))
    img.alpha_composite(fill_layer)
    img.alpha_composite(edge_layer)

    # Emphasize a few star centers from the mathematically generated triangle field.
    star_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    centers = [(ox, oy)]
    ring_count = min(3, max(1, int(symmetry) // 3))
    for i in range(ring_count):
        a = angle0 + i * math.tau / max(1, ring_count)
        centers.append((ox + scale * 0.22 * math.cos(a), oy + scale * 0.22 * math.sin(a)))
    for cx, cy in centers[: rng.randint(1, len(centers))]:
        r = min(w, h) * rng.uniform(0.05, 0.09)
        pts = star_polygon(cx, cy, r, r * 0.38, 5, angle0)
        draw_soft_polygon(star_layer, pts, fill=None, outline=_line_rgba(palette.foreground, rng.randint(26, 58), line_visibility, line_lightness), width=_scaled_line_width(ss * 1.2, line_width_scale), blur=max(1, int(ss * 1.0)))
    img.alpha_composite(star_layer)
    return downsample(img.convert("RGB"), ss)


def _regular_ngon_in_disk(p: int, radius: float, angle0: float = 0.0) -> list[complex]:
    return [radius * complex(math.cos(angle0 + 2 * math.pi * k / p), math.sin(angle0 + 2 * math.pi * k / p)) for k in range(p)]


def _geodesic_circle(u: complex, v: complex) -> tuple[complex, float] | None:
    a = np.array([[u.real, u.imag], [v.real, v.imag]], dtype=np.float64)
    b = np.array([(abs(u) ** 2 + 1.0) / 2.0, (abs(v) ** 2 + 1.0) / 2.0], dtype=np.float64)
    det = float(np.linalg.det(a))
    if abs(det) < 1e-9:
        return None
    cx, cy = np.linalg.solve(a, b)
    center = complex(float(cx), float(cy))
    rho2 = abs(center) ** 2 - 1.0
    if rho2 <= 1e-9:
        return None
    return center, math.sqrt(rho2)


def _invert_point(z: complex, center: complex, radius: float) -> complex:
    dz = z - center
    denom = dz.real * dz.real + dz.imag * dz.imag
    if denom < 1e-12:
        return z
    factor = (radius * radius) / denom
    return center + dz * factor


def _reflect_polygon(poly: list[complex], edge_index: int) -> list[complex]:
    u = poly[edge_index]
    v = poly[(edge_index + 1) % len(poly)]
    circle = _geodesic_circle(u, v)
    if circle is None:
        return poly[:]
    center, radius = circle
    return [_invert_point(z, center, radius) for z in poly]


def _arc_points_for_geodesic(u: complex, v: complex, samples: int = 24) -> list[tuple[float, float]]:
    circle = _geodesic_circle(u, v)
    if circle is None:
        return [(u.real, u.imag), (v.real, v.imag)]
    center, radius = circle
    a0 = math.atan2((u - center).imag, (u - center).real)
    a1 = math.atan2((v - center).imag, (v - center).real)
    delta = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    other = delta - math.copysign(2 * math.pi, delta) if abs(delta) > 1e-9 else delta
    # Choose arc that stays inside the disk.

    def mid_on_arc(dd: float) -> float:
        am = a0 + dd * 0.5
        z = center + complex(math.cos(am), math.sin(am)) * radius
        return abs(z)
    use_delta = delta if mid_on_arc(delta) < 1.0 else other
    pts = []
    for i in range(samples + 1):
        t = i / samples
        a = a0 + use_delta * t
        z = center + complex(math.cos(a), math.sin(a)) * radius
        pts.append((z.real, z.imag))
    return pts


def hyperbolic_tessellation_wallpaper(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    supersample: int = 2,
    line_width_scale: float = 1.0,
    line_visibility: float = 1.0,
    line_lightness: float = 0.0,
) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = new_gradient_canvas(w, h, palette, rng)
    img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=4))

    p, q = rng.choice([(7, 3), (8, 3), (9, 3), (5, 4)])
    r_h = math.acosh(math.cos(math.pi / q) / math.sin(math.pi / p))
    r_e = math.tanh(r_h / 2.0)
    base_poly = _regular_ngon_in_disk(p, r_e, rng.random() * math.tau)

    max_depth = rng.randint(3, 4)
    queue = deque([(base_poly, 0)])
    seen: set[tuple[int, int, int]] = set()
    polys: list[tuple[list[complex], int]] = []

    while queue:
        poly, depth = queue.popleft()
        center = sum(poly) / len(poly)
        radius = max(abs(z - center) for z in poly)
        key = (round(center.real * 500), round(center.imag * 500), round(radius * 500))
        if key in seen:
            continue
        seen.add(key)
        if max(abs(z) for z in poly) >= 0.998:
            continue
        polys.append((poly, depth))
        if depth >= max_depth or radius < 0.012:
            continue
        for edge_index in range(len(poly)):
            next_poly = _reflect_polygon(poly, edge_index)
            if next_poly != poly:
                queue.append((next_poly, depth + 1))

    disk_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fill_draw = ImageDraw.Draw(disk_layer)
    edge_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    edge_draw = ImageDraw.Draw(edge_layer)
    cx, cy = w * 0.5, h * 0.5
    R = min(w, h) * rng.uniform(0.38, 0.46)

    for poly, depth in sorted(polys, key=lambda item: item[1], reverse=True):
        pts_px = [(cx + z.real * R, cy + z.imag * R) for z in poly]
        t = depth / max(1, max_depth)
        fill = rgba(lerp_color(palette.colors[1], palette.foreground, 0.2 + 0.6 * t), rng.randint(12, 26))
        fill_draw.polygon(pts_px, fill=fill)
        for i in range(len(poly)):
            u = poly[i]
            v = poly[(i + 1) % len(poly)]
            arc = _arc_points_for_geodesic(u, v, samples=22)
            arc_px = [(cx + x * R, cy + y * R) for x, y in arc]
            edge_draw.line(arc_px, fill=_line_rgba(palette.foreground, rng.randint(54, 108), line_visibility, line_lightness), width=_scaled_line_width(ss * 0.8, line_width_scale))

    disk_layer = disk_layer.filter(ImageFilter.GaussianBlur(rng.uniform(0.08, 0.22) * ss))
    edge_layer = edge_layer.filter(ImageFilter.GaussianBlur(rng.uniform(0.03, 0.12) * ss))

    boundary = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(boundary)
    bd.ellipse([cx - R, cy - R, cx + R, cy + R], outline=_line_rgba(palette.foreground, rng.randint(110, 180), line_visibility, line_lightness), width=_scaled_line_width(ss * 2.0, line_width_scale))

    ambient = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ad = ImageDraw.Draw(ambient)
    for k in range(rng.randint(2, 5)):
        rr = R * (1.06 + k * 0.08)
        ad.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=_line_rgba(palette.foreground, max(8, 24 - k * 4), line_visibility, line_lightness), width=_scaled_line_width(ss * 0.8, line_width_scale))
    ambient = ambient.filter(ImageFilter.GaussianBlur(rng.uniform(0.8, 1.5) * ss))

    img.alpha_composite(disk_layer)
    img.alpha_composite(edge_layer)
    img.alpha_composite(boundary)
    img.alpha_composite(ambient)
    return downsample(img.convert("RGB"), ss)


def rosette_wallpaper(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    supersample: int = 2,
    line_width_scale: float = 1.0,
    line_visibility: float = 1.0,
    line_lightness: float = 0.0,
) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = new_gradient_canvas(w, h, palette, rng)
    img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=4))
    count = rng.choice([1, 2, 2, 3, 4])
    centers = []
    if count == 1:
        centers = [(w * 0.5, h * 0.5, min(w, h) * 0.28)]
    else:
        for _ in range(count):
            centers.append((rng.uniform(w * 0.22, w * 0.78), rng.uniform(h * 0.22, h * 0.78), min(w, h) * rng.uniform(0.12, 0.22)))
    for cx, cy, r in centers:
        for ring in range(rng.randint(5, 8)):
            rr = r * (1.0 - ring * 0.12)
            pts = star_polygon(cx, cy, rr, rr * rng.uniform(0.45, 0.70), rng.choice([8, 10, 12, 16]), rng.random() * math.tau)
            draw_soft_polygon(img, pts, fill=palette.pick(rng, alpha=max(20, 75 - ring * 8)), outline=_line_rgba(palette.foreground, max(40, 150 - ring * 12), line_visibility, line_lightness), width=_scaled_line_width(ss * 1.15, line_width_scale))
            if ring < 4:
                poly = regular_polygon(cx, cy, rr * 0.62, rng.choice([6, 8, 10, 12]), rng.random() * math.tau)
                draw_soft_polygon(img, poly, fill=None, outline=_line_rgba(palette.colors[1], max(35, 110 - ring * 12), line_visibility, line_lightness), width=_scaled_line_width(ss * 0.9, line_width_scale))
        ImageDraw.Draw(img).ellipse([cx - r * 0.07, cy - r * 0.07, cx + r * 0.07, cy + r * 0.07], fill=rgba(palette.foreground, 130), outline=_line_rgba(palette.colors[1], 160, line_visibility, line_lightness), width=_scaled_line_width(ss, line_width_scale))
    return downsample(img.convert("RGB"), ss)


def mandala_wallpaper(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    supersample: int = 2,
    line_width_scale: float = 1.0,
    line_visibility: float = 1.0,
    line_lightness: float = 0.0,
) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = new_gradient_canvas(w, h, palette, rng)
    img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=5))

    # Keep a strong, dominant focal mandala that occupies most of the canvas.
    dominant_cx = w * 0.5 + rng.uniform(-w * 0.03, w * 0.03)
    dominant_cy = h * 0.5 + rng.uniform(-h * 0.03, h * 0.03)
    dominant_r = min(w, h) * rng.uniform(0.46, 0.58)

    # Add a soft bright backdrop so the mandala feels luminous and foregrounded.
    glow_backdrop = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gbd = ImageDraw.Draw(glow_backdrop)
    for _ in range(rng.randint(4, 7)):
        rr = dominant_r * rng.uniform(0.55, 1.25)
        alpha = rng.randint(14, 30)
        gbd.ellipse(
            [dominant_cx - rr, dominant_cy - rr, dominant_cx + rr, dominant_cy + rr],
            fill=rgba((255, 255, 255), alpha),
        )
    glow_backdrop = glow_backdrop.filter(ImageFilter.GaussianBlur(rng.uniform(1.0, 2.0) * ss))
    img.alpha_composite(glow_backdrop)

    cx, cy, base_r = dominant_cx, dominant_cy, dominant_r
    rings = rng.randint(8, 13)
    samples = 880
    angle_offset = rng.random() * math.tau
    for ring in range(rings):
        t = (ring + 1) / rings
        radial = base_r * (0.10 + 0.95 * t)
        k1 = rng.choice([3, 4, 5, 6, 7, 8, 9, 10, 12])
        k2 = rng.choice([2, 3, 4, 5, 6, 7])
        a1 = rng.uniform(0.14, 0.34)
        a2 = rng.uniform(0.06, 0.20)
        a3 = rng.uniform(0.03, 0.09)
        phase1 = angle_offset + rng.uniform(-0.22, 0.22)
        phase2 = rng.uniform(0.0, math.tau)
        phase3 = rng.uniform(0.0, math.tau)

        pts: list[tuple[float, float]] = []
        for s in range(samples + 1):
            theta = math.tau * s / samples
            mod = (
                1.0
                + a1 * math.cos(k1 * theta + phase1)
                + a2 * math.sin(k2 * theta + phase2)
                + a3 * math.cos((k1 + k2) * theta + phase3)
            )
            rr = radial * max(0.12, mod)
            pts.append((cx + math.cos(theta) * rr, cy + math.sin(theta) * rr))

        ring_base = palette.colors[(ring + 1) % len(palette.colors)]
        ring_color = lerp_color(ring_base, (255, 255, 255), rng.uniform(0.18, 0.40))

        if ring % 2 == 0:
            fill = lerp_color(ring_color, (255, 255, 255), 0.28)
            draw_soft_polygon(
                img,
                pts,
                fill=rgba(fill, max(24, 78 - ring * 4)),
                outline=None,
                width=0,
            )

        draw_glow_line(
            img,
            pts,
            _line_rgba(ring_color, max(44, 154 - ring * 7), line_visibility, line_lightness),
            width=_scaled_line_width(ss * 0.72, line_width_scale),
            glow=max(1, int(round(ss * 0.95))),
        )

        if rng.random() < 0.70:
            rr = radial * rng.uniform(0.93, 1.07)
            ImageDraw.Draw(img).ellipse(
                [cx - rr, cy - rr, cx + rr, cy + rr],
                outline=_line_rgba(palette.foreground, max(30, 112 - ring * 6), line_visibility, line_lightness),
                width=_scaled_line_width(ss * 0.42, line_width_scale),
            )

    spokes = rng.choice([24, 30, 36, 48, 60])
    for k in range(spokes):
        theta = angle_offset + math.tau * k / spokes
        p0 = (cx + math.cos(theta) * base_r * 0.04, cy + math.sin(theta) * base_r * 0.04)
        p1 = (cx + math.cos(theta) * base_r * 1.12, cy + math.sin(theta) * base_r * 1.12)
        draw_glow_line(
            img,
            [p0, p1],
            _line_rgba(palette.colors[2 % len(palette.colors)], rng.randint(40, 82), line_visibility, line_lightness),
            width=_scaled_line_width(ss * 0.34, line_width_scale),
            glow=max(1, int(round(ss * 0.68))),
        )

    core = star_polygon(cx, cy, base_r * 0.11, base_r * 0.05, rng.choice([8, 10, 12, 16]), angle_offset)
    draw_soft_polygon(
        img,
        core,
        fill=rgba(lerp_color(palette.foreground, (255, 255, 255), 0.22), 178),
        outline=_line_rgba(palette.colors[1 % len(palette.colors)], 196, line_visibility, line_lightness),
        width=_scaled_line_width(ss * 0.86, line_width_scale),
    )

    halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    for _ in range(rng.randint(7, 12)):
        rr = dominant_r * rng.uniform(0.72, 1.42)
        ccx = dominant_cx + rng.uniform(-w * 0.06, w * 0.06)
        ccy = dominant_cy + rng.uniform(-h * 0.06, h * 0.06)
        hd.ellipse(
            [ccx - rr, ccy - rr, ccx + rr, ccy + rr],
            outline=_line_rgba(palette.foreground, rng.randint(12, 28), line_visibility, line_lightness),
            width=_scaled_line_width(ss * 0.45, line_width_scale),
        )
    halo = halo.filter(ImageFilter.GaussianBlur(rng.uniform(0.7, 1.4) * ss))
    img.alpha_composite(halo)

    return downsample(img.convert("RGB"), ss)


def spirograph_wallpaper(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    supersample: int = 2,
    line_width_scale: float = 1.0,
    line_visibility: float = 1.0,
    line_lightness: float = 0.0,
    detail: SpirographDetail = "high",
) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = new_gradient_canvas(w, h, palette, rng)
    img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=4))

    cx = w * 0.5 + rng.uniform(-w * 0.03, w * 0.03)
    cy = h * 0.5 + rng.uniform(-h * 0.03, h * 0.03)
    base_r = min(w, h) * rng.uniform(0.44, 0.57)

    back = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(back)
    for _ in range(rng.randint(4, 7)):
        rr = base_r * rng.uniform(0.48, 1.28)
        bd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=rgba((255, 255, 255), rng.randint(10, 20)))
    back = back.filter(ImageFilter.GaussianBlur(rng.uniform(0.9, 1.8) * ss))
    img.alpha_composite(back)

    resolved_detail = _resolve_spirograph_detail(detail, rng)
    if resolved_detail == "normal":
        main_layer_range = (4, 7)
        n_choices = [3, 4, 5, 6, 7, 8, 9, 10]
        turn_choices = [2, 3, 4]
        sample_base = int(1400 + 650 * ss)
        sample_step = 120
        fine_layer_range = (4, 7)
        fine_n_choices = [8, 9, 10, 11, 12]
        fine_turn_choices = [3, 4, 5]
        fine_samples = int(900 + 420 * ss)
        grid_range = (6, 10)
    elif resolved_detail == "extreme":
        main_layer_range = (12, 18)
        n_choices = [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]
        turn_choices = [4, 5, 6, 7]
        sample_base = int(4200 + 1500 * ss)
        sample_step = 280
        fine_layer_range = (18, 26)
        fine_n_choices = [10, 11, 12, 13, 14, 15, 16, 17, 18]
        fine_turn_choices = [5, 6, 7]
        fine_samples = int(2400 + 1100 * ss)
        grid_range = (14, 22)
    else:
        main_layer_range = (8, 13)
        n_choices = [3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
        turn_choices = [3, 4, 5, 6]
        sample_base = int(2800 + 1100 * ss)
        sample_step = 220
        fine_layer_range = (10, 16)
        fine_n_choices = [9, 10, 11, 12, 13, 14, 15, 16]
        fine_turn_choices = [4, 5, 6]
        fine_samples = int(1600 + 700 * ss)
        grid_range = (10, 16)

    layers = rng.randint(main_layer_range[0], main_layer_range[1])
    for i in range(layers):
        n = rng.choice(n_choices)
        r = base_r / (n + rng.uniform(0.20, 1.8))
        R = r * n
        d = r * rng.uniform(0.45, 2.90)
        curve_type = rng.choice(["hypo", "epi"])
        turns = n * rng.choice(turn_choices)
        tmax = math.tau * turns
        samples = int(sample_base + sample_step * i)
        phase = rng.uniform(0.0, math.tau)

        raw: list[tuple[float, float]] = []
        max_radius = 0.0
        for s in range(samples + 1):
            t = (tmax * s / samples) + phase
            if curve_type == "hypo":
                x = (R - r) * math.cos(t) + d * math.cos(((R - r) / max(1e-6, r)) * t)
                y = (R - r) * math.sin(t) - d * math.sin(((R - r) / max(1e-6, r)) * t)
            else:
                x = (R + r) * math.cos(t) - d * math.cos(((R + r) / max(1e-6, r)) * t)
                y = (R + r) * math.sin(t) - d * math.sin(((R + r) / max(1e-6, r)) * t)
            raw.append((x, y))
            max_radius = max(max_radius, math.hypot(x, y))

        scale = (base_r * rng.uniform(0.88, 1.22)) / max(1e-6, max_radius)
        pts = [(cx + x * scale, cy + y * scale) for x, y in raw]

        base_col = palette.colors[i % len(palette.colors)]
        col = lerp_color(base_col, (255, 255, 255), rng.uniform(0.16, 0.34))
        main_w = _scaled_line_width(ss * (0.42 + 0.07 * i), line_width_scale)
        main_glow = max(1, int(round(ss * (0.95 + 0.12 * i))))
        draw_glow_line(
            img,
            pts,
            _line_rgba(col, rng.randint(78, 150), line_visibility, line_lightness),
            width=main_w,
            glow=main_glow,
        )

        # Add a thin highlight pass to increase perceived detail density.
        if i % 2 == 0:
            hi_col = lerp_color(col, (255, 255, 255), 0.24)
            draw_glow_line(
                img,
                pts,
                _line_rgba(hi_col, rng.randint(40, 84), line_visibility, line_lightness),
                width=max(1, main_w - 1),
                glow=max(1, int(round(main_glow * 0.7))),
            )

    # Fine interference curves for high-frequency spirograph detail.
    fine_layers = rng.randint(fine_layer_range[0], fine_layer_range[1])
    for i in range(fine_layers):
        n = rng.choice(fine_n_choices)
        r = base_r / (n + rng.uniform(0.18, 1.2))
        R = r * n
        d = r * rng.uniform(0.35, 1.10)
        curve_type = rng.choice(["hypo", "epi"])
        turns = n * rng.choice(fine_turn_choices)
        tmax = math.tau * turns
        samples = fine_samples
        phase = rng.uniform(0.0, math.tau)

        raw: list[tuple[float, float]] = []
        max_radius = 0.0
        for s in range(samples + 1):
            t = (tmax * s / samples) + phase
            if curve_type == "hypo":
                x = (R - r) * math.cos(t) + d * math.cos(((R - r) / max(1e-6, r)) * t)
                y = (R - r) * math.sin(t) - d * math.sin(((R - r) / max(1e-6, r)) * t)
            else:
                x = (R + r) * math.cos(t) - d * math.cos(((R + r) / max(1e-6, r)) * t)
                y = (R + r) * math.sin(t) - d * math.sin(((R + r) / max(1e-6, r)) * t)
            raw.append((x, y))
            max_radius = max(max_radius, math.hypot(x, y))

        scale = (base_r * rng.uniform(0.76, 1.08)) / max(1e-6, max_radius)
        pts = [(cx + x * scale, cy + y * scale) for x, y in raw]
        col = lerp_color(palette.colors[(i + 2) % len(palette.colors)], (255, 255, 255), rng.uniform(0.12, 0.30))
        draw_glow_line(
            img,
            pts,
            _line_rgba(col, rng.randint(22, 62), line_visibility, line_lightness),
            width=_scaled_line_width(ss * 0.28, line_width_scale),
            glow=max(1, int(round(ss * 0.52))),
        )

    grid_count = rng.randint(grid_range[0], grid_range[1])
    for g in range(grid_count):
        rr = base_r * (0.08 + 0.085 * g)
        ImageDraw.Draw(img).ellipse(
            [cx - rr, cy - rr, cx + rr, cy + rr],
            outline=_line_rgba(palette.foreground, rng.randint(10, 30), line_visibility, line_lightness),
            width=_scaled_line_width(ss * 0.30, line_width_scale),
        )

    return downsample(img.convert("RGB"), ss)


def _hexagon_points(cx: float, cy: float, radius: float, angle: float = 0.0) -> list[tuple[float, float]]:
    return [
        (
            cx + math.cos(angle + math.tau * i / 6.0) * radius,
            cy + math.sin(angle + math.tau * i / 6.0) * radius,
        )
        for i in range(6)
    ]


def _palette_color_safe(palette: Palette, index: int) -> tuple[int, int, int]:
    return palette.colors[index % len(palette.colors)]


def _make_tessellation_base(w: int, h: int, palette: Palette) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w]
    xnorm = xx / max(1, w - 1)
    ynorm = yy / max(1, h - 1)
    grad = np.clip((0.65 * xnorm + 0.85 * (1.0 - ynorm)), 0.0, 1.0)
    under = gradient_lookup(grad.astype(np.float32), palette).astype(np.uint8)
    return Image.fromarray(under, mode="RGB").convert("RGBA")


def _draw_filled_polygon(draw: ImageDraw.ImageDraw, pts: list[tuple[float, float]], fill: tuple[int, int, int], alpha: int) -> None:
    draw.polygon(pts, fill=rgba(fill, alpha))


def _draw_outline_polygon(draw: ImageDraw.ImageDraw, pts: list[tuple[float, float]], outline: tuple[int, int, int], width: int, visibility: float = 1.0, lightness: float = 0.0) -> None:
    if width > 0:
        draw.line(pts + [pts[0]], fill=_line_rgba(outline, 255, visibility, lightness), width=width, joint="curve")


def _tessellation_line_style(palette: Palette, colors: list[tuple[int, int, int]]) -> tuple[tuple[int, int, int], int]:
    avg = sum(sum(c) for c in colors[: min(len(colors), 5)]) / (3 * max(1, min(len(colors), 5)))
    if avg > 180:
        return (32, 32, 32), 2
    if avg > 120:
        return (20, 20, 20), 2
    return palette.foreground, 1


def square_tessellation_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2, outline_scale: float = 1.0, line_width_scale: float = 1.0, line_visibility: float = 1.0, line_lightness: float = 0.0) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = _make_tessellation_base(w, h, palette)
    draw = ImageDraw.Draw(img)
    colors = _tessellation_colors(palette)
    step = max(24 * ss, min(w, h) / rng.uniform(16.0, 26.0))
    outline, outline_w = _tessellation_line_style(palette, colors)
    for y in np.arange(-step, h + step, step):
        for x in np.arange(-step, w + step, step):
            cx = float(x + step * 0.5)
            cy = float(y + step * 0.5)
            xn = cx / max(1, w)
            yn = cy / max(1, h)
            fill = _banded_tessellation_color(xn, yn, rng, colors)
            pts = [(x, y), (x + step, y), (x + step, y + step), (x, y + step)]
            _draw_filled_polygon(draw, pts, fill, rng.randint(220, 255))
            _draw_outline_polygon(draw, pts, outline, _scaled_line_width(outline_w * ss * 0.7 * outline_scale, line_width_scale), visibility=line_visibility, lightness=line_lightness)
    return downsample(img.convert("RGB"), ss)


def triangle_tessellation_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2, outline_scale: float = 1.0, line_width_scale: float = 1.0, line_visibility: float = 1.0, line_lightness: float = 0.0) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = _make_tessellation_base(w, h, palette)
    draw = ImageDraw.Draw(img)
    colors = _tessellation_colors(palette)
    side = max(28 * ss, min(w, h) / rng.uniform(18.0, 28.0))
    th = side * math.sqrt(3.0) / 2.0
    outline, outline_w = _tessellation_line_style(palette, colors)
    max_i = int(w / (side / 2.0)) + 4
    max_j = int(h / th) + 4
    for j in range(-2, max_j):
        y = j * th
        for i in range(-2, max_i):
            x = i * side / 2.0
            if (i + j) % 2 == 0:
                pts = [(x, y + th), (x + side / 2.0, y), (x + side, y + th)]
                cx, cy = x + side / 2.0, y + th * 0.67
            else:
                pts = [(x, y), (x + side, y), (x + side / 2.0, y + th)]
                cx, cy = x + side / 2.0, y + th * 0.33
            if cx < -side or cx > w + side or cy < -th or cy > h + th:
                continue
            fill = _banded_tessellation_color(cx / max(1, w), cy / max(1, h), rng, colors)
            _draw_filled_polygon(draw, pts, fill, rng.randint(220, 255))
            _draw_outline_polygon(draw, pts, outline, _scaled_line_width(outline_w * ss * 0.7 * outline_scale, line_width_scale), visibility=line_visibility, lightness=line_lightness)
    return downsample(img.convert("RGB"), ss)


def _octagon_points(cx: float, cy: float, side: float) -> list[tuple[float, float]]:
    box = side * (1.0 + math.sqrt(2.0))
    m = side / math.sqrt(2.0)
    x0 = cx - box / 2.0
    y0 = cy - box / 2.0
    x1 = cx + box / 2.0
    y1 = cy + box / 2.0
    return [
        (x0 + m, y0), (x1 - m, y0), (x1, y0 + m), (x1, y1 - m),
        (x1 - m, y1), (x0 + m, y1), (x0, y1 - m), (x0, y0 + m),
    ]


def square_octagon_tessellation_wallpaper(
    width: int,
    height: int,
    rng: random.Random,
    palette: Palette,
    supersample: int = 2,
    split_octagons: bool = False,
    outline_scale: float = 1.0,
    line_width_scale: float = 1.0,
    line_visibility: float = 1.0,
    line_lightness: float = 0.0,
    circle_mode: SquareOctagonCircleMode = "random",
    split_mode: SquareOctagonSplitMode = "random",
    gap_mode: SquareOctagonGapMode = "random",
) -> Image.Image:
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    colors = _tessellation_colors(palette)

    resolved_gap_mode = _resolve_square_octagon_gap_mode(gap_mode, rng)
    sheet_gap_color = _square_octagon_sheet_gap_color(rng, colors)
    if resolved_gap_mode == "sheet":
        bg_color = sheet_gap_color
    else:
        bg_color = lerp_color((246, 246, 246), colors[0], 0.08)
    bg = Image.new("RGBA", (w, h), rgba(bg_color, 255))
    draw = ImageDraw.Draw(bg)
    side = max(16 * ss, min(w, h) / rng.uniform(20.0, 30.0))
    pitch = side * (2.0 + math.sqrt(2.0))
    outline = _line_rgb((92, 92, 92), line_lightness)
    outline_w = _scaled_line_width(2 * ss * 0.75 * outline_scale, line_width_scale)

    cell_colors = [
        lerp_color(colors[0 % len(colors)], (255, 255, 255), 0.06),
        lerp_color(colors[1 % len(colors)], (255, 255, 255), 0.06),
        lerp_color(colors[2 % len(colors)], (255, 255, 255), 0.05),
        lerp_color(colors[3 % len(colors)], (255, 255, 255), 0.05),
        lerp_color(colors[4 % len(colors)], (255, 255, 255), 0.05),
        lerp_color(colors[5 % len(colors)], (255, 255, 255), 0.05),
        lerp_color(colors[6 % len(colors)], (255, 255, 255), 0.05),
    ]

    def choose_gap_fill(gx: float, gy: float) -> tuple[int, int, int]:
        if resolved_gap_mode == "white":
            shade = rng.randint(241, 252)
            return (shade, shade, shade)
        if resolved_gap_mode == "sheet":
            return sheet_gap_color
        return _square_octagon_per_gap_color(rng, colors, gx, gy, w, h)

    def draw_gap_patch(gx: float, gy: float) -> None:
        # These are the visible interstitial white-gap regions the user pointed out.
        if not split_octagons:
            return
        fill = choose_gap_fill(gx, gy)
        gap = side * (0.64 + 0.06 * rng.random())
        pts = [(gx, gy - gap), (gx + gap, gy), (gx, gy + gap), (gx - gap, gy)]
        _draw_filled_polygon(draw, pts, fill, rng.randint(236, 252))

    def choose_square_color(cx: float, cy: float, accent: bool = False) -> tuple[int, int, int]:
        if accent or rng.random() < 0.52:
            base = _banded_tessellation_color(cx / max(1, w), cy / max(1, h), rng, colors)
            return lerp_color(base, (255, 255, 255), 0.04 + 0.08 * rng.random())
        return _shift_color(rng.choice(cell_colors), rng.randint(-6, 10))

    def choose_octagon_fill(cx: float, cy: float) -> tuple[int, int, int]:
        return _square_octagon_open_fill(circle_mode, rng, colors, cx, cy, w, h)

    for j in range(-2, int(h / pitch) + 4):
        for i in range(-2, int(w / pitch) + 4):
            cx = i * pitch + pitch / 2.0
            cy = j * pitch + pitch / 2.0
            draw_gap_patch(cx + pitch / 2.0, cy + pitch / 2.0)
            oct_pts = _octagon_points(cx, cy, side)

            if split_octagons:
                oct_fill = choose_octagon_fill(cx, cy)
                resolved_split_mode = _resolve_square_octagon_split_mode(split_mode, rng)
                for k in range(8):
                    tri = [(cx, cy), oct_pts[k], oct_pts[(k + 1) % 8]]
                    if resolved_split_mode == "white":
                        fill = _shift_color(oct_fill, rng.randint(-10, 8)) if _resolve_square_octagon_circle_mode(circle_mode, rng) == "white" else (245, 245, 245)
                    else:
                        fill = _split_octagon_triangle_fill(
                            split_mode,
                            rng,
                            colors,
                            oct_fill,
                            cx + math.cos(k) * side * 0.42,
                            cy + math.sin(k) * side * 0.42,
                            w,
                            h,
                        )
                    _draw_filled_polygon(draw, tri, fill, rng.randint(232, 255))
                _draw_outline_polygon(draw, oct_pts, outline, outline_w, visibility=line_visibility, lightness=line_lightness)
                for p in oct_pts:
                    draw.line([(cx, cy), p], fill=_line_rgba(outline, 228, line_visibility, line_lightness), width=max(1, outline_w - 1))
            else:
                oct_fill = choose_octagon_fill(cx, cy)
                _draw_filled_polygon(draw, oct_pts, oct_fill, rng.randint(235, 255))
                _draw_outline_polygon(draw, oct_pts, outline, outline_w, visibility=line_visibility, lightness=line_lightness)

            # Right connector square: keep these colored as before.
            sx = cx + pitch / 2.0
            sy = cy
            sq = side
            pts = [(sx - sq / 2.0, sy - sq / 2.0), (sx + sq / 2.0, sy - sq / 2.0), (sx + sq / 2.0, sy + sq / 2.0), (sx - sq / 2.0, sy + sq / 2.0)]
            fill2 = choose_square_color(sx, sy, accent=rng.random() < 0.35)
            _draw_filled_polygon(draw, pts, fill2, rng.randint(232, 255))
            _draw_outline_polygon(draw, pts, outline, outline_w, visibility=line_visibility, lightness=line_lightness)
            if rng.random() < 0.55:
                draw.line([(sx - sq * 0.20, sy), (sx + sq * 0.20, sy)], fill=_line_rgba(outline, 220, line_visibility, line_lightness), width=max(1, outline_w - 1))

            # Bottom connector square: keep these colored as before.
            sx = cx
            sy = cy + pitch / 2.0
            pts = [(sx - sq / 2.0, sy - sq / 2.0), (sx + sq / 2.0, sy - sq / 2.0), (sx + sq / 2.0, sy + sq / 2.0), (sx - sq / 2.0, sy + sq / 2.0)]
            fill3 = choose_square_color(sx, sy, accent=rng.random() < 0.35)
            _draw_filled_polygon(draw, pts, fill3, rng.randint(232, 255))
            _draw_outline_polygon(draw, pts, outline, outline_w, visibility=line_visibility, lightness=line_lightness)
            if rng.random() < 0.55:
                draw.line([(sx, sy - sq * 0.20), (sx, sy + sq * 0.20)], fill=_line_rgba(outline, 220, line_visibility, line_lightness), width=max(1, outline_w - 1))

    if rng.random() < 0.65:
        bg.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=rng.randint(2, 5)))
    return downsample(bg.convert("RGB"), ss)


def trihexagonal_tessellation_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2, outline_scale: float = 1.0, line_width_scale: float = 1.0, line_visibility: float = 1.0, line_lightness: float = 0.0) -> Image.Image:
    """3.6.3.6-inspired pattern: hexagons with triangular facets between them."""
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = _make_tessellation_base(w, h, palette)
    draw = ImageDraw.Draw(img)
    colors = _tessellation_colors(palette)
    r = max(24 * ss, min(w, h) / rng.uniform(18.0, 27.0))
    dx = r * 3.0
    dy = r * math.sqrt(3.0)
    outline, outline_w = _tessellation_line_style(palette, colors)
    ow = _scaled_line_width(outline_w * ss * 0.75 * outline_scale, line_width_scale)
    angle = math.pi / 6.0
    for row in range(-2, int(h / dy) + 4):
        for col in range(-2, int(w / dx) + 4):
            cx = col * dx + (row & 1) * dx * 0.5
            cy = row * dy
            if cx < -2 * r or cx > w + 2 * r or cy < -2 * r or cy > h + 2 * r:
                continue
            hex_pts = _hexagon_points(cx, cy, r, angle)
            fill = _banded_tessellation_color(cx / max(1, w), cy / max(1, h), rng, colors)
            _draw_filled_polygon(draw, hex_pts, fill, rng.randint(225, 255))
            _draw_outline_polygon(draw, hex_pts, outline, ow, visibility=line_visibility, lightness=line_lightness)

            # Draw alternating triangular wedges around each hexagon. Overlaps are intentional:
            # they produce the characteristic trihexagonal mosaic rhythm.
            for k in range(0, 6, 2):
                p1 = hex_pts[k]
                p2 = hex_pts[(k + 1) % 6]
                mid = ((p1[0] + p2[0]) * 0.5, (p1[1] + p2[1]) * 0.5)
                a = angle + (k + 0.5) * math.tau / 6.0
                tip = (mid[0] + math.cos(a) * r * 0.72, mid[1] + math.sin(a) * r * 0.72)
                tri = [p1, p2, tip]
                fill2 = _banded_tessellation_color(tip[0] / max(1, w), tip[1] / max(1, h), rng, colors)
                _draw_filled_polygon(draw, tri, fill2, rng.randint(215, 250))
                _draw_outline_polygon(draw, tri, outline, max(1, ow - 1), visibility=line_visibility, lightness=line_lightness)
    if rng.random() < 0.6:
        img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=rng.randint(2, 5)))
    return downsample(img.convert("RGB"), ss)


def rhombille_tessellation_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2, outline_scale: float = 1.0, line_width_scale: float = 1.0, line_visibility: float = 1.0, line_lightness: float = 0.0) -> Image.Image:
    """Isometric rhombus tiling: three diamond directions forming cube-like cells."""
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = _make_tessellation_base(w, h, palette)
    draw = ImageDraw.Draw(img)
    colors = _tessellation_colors(palette)
    side = max(28 * ss, min(w, h) / rng.uniform(16.0, 24.0))
    dx = side * math.sqrt(3.0)
    dy = side * 1.5
    outline, outline_w = _tessellation_line_style(palette, colors)
    ow = _scaled_line_width(outline_w * ss * 0.72 * outline_scale, line_width_scale)

    def rhombus(cx: float, cy: float, direction: int) -> list[tuple[float, float]]:
        angles = [math.pi / 6, math.pi / 2, 5 * math.pi / 6]
        a = angles[direction]
        v1 = (math.cos(a) * side, math.sin(a) * side)
        v2 = (math.cos(a + math.pi / 3) * side, math.sin(a + math.pi / 3) * side)
        return [
            (cx - v1[0] * 0.5 - v2[0] * 0.5, cy - v1[1] * 0.5 - v2[1] * 0.5),
            (cx + v1[0] * 0.5 - v2[0] * 0.5, cy + v1[1] * 0.5 - v2[1] * 0.5),
            (cx + v1[0] * 0.5 + v2[0] * 0.5, cy + v1[1] * 0.5 + v2[1] * 0.5),
            (cx - v1[0] * 0.5 + v2[0] * 0.5, cy - v1[1] * 0.5 + v2[1] * 0.5),
        ]

    for row in range(-3, int(h / dy) + 5):
        for col in range(-3, int(w / dx) + 5):
            base_x = col * dx + (row & 1) * dx * 0.5
            base_y = row * dy
            for direction in range(3):
                cx = base_x + math.cos(direction * math.tau / 3.0) * side * 0.35
                cy = base_y + math.sin(direction * math.tau / 3.0) * side * 0.35
                if cx < -2 * side or cx > w + 2 * side or cy < -2 * side or cy > h + 2 * side:
                    continue
                pts = rhombus(cx, cy, direction)
                fill = _banded_tessellation_color(cx / max(1, w), cy / max(1, h), rng, colors)
                _draw_filled_polygon(draw, pts, fill, rng.randint(220, 255))
                _draw_outline_polygon(draw, pts, outline, ow, visibility=line_visibility, lightness=line_lightness)
    if rng.random() < 0.55:
        img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=rng.randint(2, 5)))
    return downsample(img.convert("RGB"), ss)


def cairo_tessellation_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2, outline_scale: float = 1.0, line_width_scale: float = 1.0, line_visibility: float = 1.0, line_lightness: float = 0.0) -> Image.Image:
    """Cairo-like pentagonal tiling approximation with alternating house-shaped cells."""
    ss = max(1, int(supersample))
    w, h = width * ss, height * ss
    img = _make_tessellation_base(w, h, palette)
    draw = ImageDraw.Draw(img)
    colors = _tessellation_colors(palette)
    cell = max(38 * ss, min(w, h) / rng.uniform(12.0, 19.0))
    outline, outline_w = _tessellation_line_style(palette, colors)
    ow = _scaled_line_width(outline_w * ss * 0.75 * outline_scale, line_width_scale)

    for row in range(-2, int(h / cell) + 4):
        for col in range(-2, int(w / cell) + 4):
            x = col * cell
            y = row * cell
            flip = (row + col) % 2 == 1
            if flip:
                pts = [
                    (x, y + cell * 0.15),
                    (x + cell * 0.50, y),
                    (x + cell, y + cell * 0.15),
                    (x + cell * 0.78, y + cell),
                    (x + cell * 0.22, y + cell),
                ]
            else:
                pts = [
                    (x, y + cell * 0.85),
                    (x + cell * 0.50, y + cell),
                    (x + cell, y + cell * 0.85),
                    (x + cell * 0.78, y),
                    (x + cell * 0.22, y),
                ]
            cx = x + cell * 0.5
            cy = y + cell * 0.5
            if cx < -cell or cx > w + cell or cy < -cell or cy > h + cell:
                continue
            fill = _banded_tessellation_color(cx / max(1, w), cy / max(1, h), rng, colors)
            if rng.random() < 0.28:
                fill = _shift_color(rng.choice(colors[: min(7, len(colors))]), rng.randint(-8, 12))
            _draw_filled_polygon(draw, pts, fill, rng.randint(220, 255))
            _draw_outline_polygon(draw, pts, outline, ow, visibility=line_visibility, lightness=line_lightness)
    if rng.random() < 0.55:
        img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=rng.randint(2, 5)))
    return downsample(img.convert("RGB"), ss)


def hexmosaic_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2, line_width_scale: float = 1.0, line_visibility: float = 1.0, line_lightness: float = 0.0) -> Image.Image:
    return tessellation_wallpaper(width, height, rng, palette, supersample, tiling="hex", outline_scale=1.0, line_width_scale=line_width_scale, line_visibility=line_visibility, line_lightness=line_lightness)


def tessellation_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2, tiling: TilingKind = "random", outline_scale: float = 1.0, line_width_scale: float = 1.0, line_visibility: float = 1.0, line_lightness: float = 0.0, circle_mode: SquareOctagonCircleMode = "random", split_mode: SquareOctagonSplitMode = "random", gap_mode: SquareOctagonGapMode = "random") -> Image.Image:
    mode = _resolve_tiling_kind(tiling, rng)
    if mode == "hex":
        ss = max(1, int(supersample))
        w, h = width * ss, height * ss
        img = Image.new("RGBA", (w, h), rgba(palette.background, 255))
        draw = ImageDraw.Draw(img)
        radius = max(26 * ss, min(w, h) / rng.uniform(14.0, 21.0))
        dx = radius * 1.5
        dy = radius * math.sqrt(3.0)
        colors = _tessellation_colors(palette)
        img = _make_tessellation_base(w, h, palette)
        draw = ImageDraw.Draw(img)
        angle = rng.choice([0.0, math.pi / 6.0])
        cols = int(w / dx) + 5
        rows = int(h / dy) + 5
        for q in range(-3, cols):
            for r in range(-3, rows):
                cx = q * dx
                cy = (r + 0.5 * (q & 1)) * dy
                if cx < -2 * radius or cx > w + 2 * radius or cy < -2 * radius or cy > h + 2 * radius:
                    continue
                col = _banded_tessellation_color(cx / max(1, w), cy / max(1, h), rng, colors)
                pts = _hexagon_points(cx, cy, radius * rng.uniform(0.98, 1.03), angle)
                draw.polygon(pts, fill=rgba(col, rng.randint(218, 255)))
        detail_count = rng.randint(18, 40)
        for _ in range(detail_count):
            cx = rng.uniform(-radius, w + radius)
            cy = rng.uniform(-radius, h + radius)
            if rng.random() < 0.55 and cy / max(1, h) > 0.58 - 0.32 * (cx / max(1, w)):
                col = colors[-2] if rng.random() < 0.55 else colors[6 % len(colors)]
            else:
                col = rng.choice(colors[: min(len(colors), 7)])
            pts = _hexagon_points(cx, cy, radius * rng.uniform(0.35, 0.55), angle)
            draw.polygon(pts, fill=rgba(_shift_color(col, rng.randint(-8, 12)), rng.randint(200, 245)))
        if rng.random() < 0.55:
            img.alpha_composite(noisy_alpha_overlay(w, h, rng, opacity=rng.randint(2, 5)))
        return downsample(img.convert("RGB"), ss)
    if mode == "square":
        return square_tessellation_wallpaper(width, height, rng, palette, supersample, outline_scale=outline_scale, line_width_scale=line_width_scale, line_visibility=line_visibility, line_lightness=line_lightness)
    if mode == "triangle":
        return triangle_tessellation_wallpaper(width, height, rng, palette, supersample, outline_scale=outline_scale, line_width_scale=line_width_scale, line_visibility=line_visibility, line_lightness=line_lightness)
    if mode == "square_octagon_triangles":
        return square_octagon_tessellation_wallpaper(width, height, rng, palette, supersample, split_octagons=True, outline_scale=outline_scale, line_width_scale=line_width_scale, line_visibility=line_visibility, line_lightness=line_lightness, circle_mode=circle_mode, split_mode=split_mode, gap_mode=gap_mode)
    if mode == "trihexagonal":
        return trihexagonal_tessellation_wallpaper(width, height, rng, palette, supersample, outline_scale=outline_scale, line_width_scale=line_width_scale, line_visibility=line_visibility, line_lightness=line_lightness)
    if mode == "rhombille":
        return rhombille_tessellation_wallpaper(width, height, rng, palette, supersample, outline_scale=outline_scale, line_width_scale=line_width_scale, line_visibility=line_visibility, line_lightness=line_lightness)
    if mode == "cairo":
        return cairo_tessellation_wallpaper(width, height, rng, palette, supersample, outline_scale=outline_scale, line_width_scale=line_width_scale, line_visibility=line_visibility, line_lightness=line_lightness)
    return square_octagon_tessellation_wallpaper(width, height, rng, palette, supersample, split_octagons=False, outline_scale=outline_scale, line_width_scale=line_width_scale, line_visibility=line_visibility, line_lightness=line_lightness, circle_mode=circle_mode, split_mode=split_mode, gap_mode=gap_mode)


def mixed_wallpaper(width: int, height: int, rng: random.Random, palette: Palette, supersample: int = 2, solid: SolidName | Literal["random", "mix"] = "random", polyhedra_render: PolyhedraRender = "wire", polyhedra_opacity: float | int | str = "random", tiling: TilingKind = "random", tess_outline_width: float = 1.0, line_width: float = 1.0, line_visibility: float = 1.0, line_lightness: float = 0.0, penrose_symmetry: int | str = "random", spirograph_detail: SpirographDetail = "high", square_octagon_circle_mode: SquareOctagonCircleMode = "random", square_octagon_split_mode: SquareOctagonSplitMode = "random", square_octagon_gap_mode: SquareOctagonGapMode = "random") -> Image.Image:
    base = fractal_wallpaper(width, height, rng, palette).convert("RGBA")
    resolved_penrose_symmetry = _resolve_penrose_symmetry(penrose_symmetry, rng)
    overlay_style = rng.choice(["tiling", "polyhedra", "geometric", "penrose", "hyperbolic", "lowpoly", "crystal", "rosette", "mandala", "spirograph", "tessellation"])
    if overlay_style == "tiling":
        overlay = islamic_inspired_tiling(width, height, rng, palette, supersample, line_width_scale=line_width, line_visibility=line_visibility, line_lightness=line_lightness).convert("RGBA")
        alpha = rng.randint(55, 92)
    elif overlay_style == "polyhedra":
        overlay = platonic_solid_wallpaper(width, height, rng, palette, supersample, solid, polyhedra_render, polyhedra_opacity).convert("RGBA")
        alpha = rng.randint(48, 86)
    elif overlay_style == "penrose":
        overlay = penrose_style_quasiperiodic_tiling(width, height, rng, palette, supersample, line_width_scale=line_width, line_visibility=line_visibility, line_lightness=line_lightness, symmetry=resolved_penrose_symmetry).convert("RGBA")
        alpha = rng.randint(42, 80)
    elif overlay_style == "hyperbolic":
        overlay = hyperbolic_tessellation_wallpaper(width, height, rng, palette, supersample, line_width_scale=line_width, line_visibility=line_visibility, line_lightness=line_lightness).convert("RGBA")
        alpha = rng.randint(44, 82)
    elif overlay_style == "lowpoly":
        overlay = lowpoly_wallpaper(width, height, rng, palette, supersample).convert("RGBA")
        alpha = rng.randint(36, 76)
    elif overlay_style == "crystal":
        overlay = crystal_wallpaper(width, height, rng, palette, supersample).convert("RGBA")
        alpha = rng.randint(42, 82)
    elif overlay_style == "rosette":
        overlay = rosette_wallpaper(width, height, rng, palette, supersample, line_width_scale=line_width, line_visibility=line_visibility, line_lightness=line_lightness).convert("RGBA")
        alpha = rng.randint(40, 76)
    elif overlay_style == "mandala":
        overlay = mandala_wallpaper(width, height, rng, palette, supersample, line_width_scale=line_width, line_visibility=line_visibility, line_lightness=line_lightness).convert("RGBA")
        alpha = rng.randint(38, 74)
    elif overlay_style == "spirograph":
        overlay = spirograph_wallpaper(width, height, rng, palette, supersample, line_width_scale=line_width, line_visibility=line_visibility, line_lightness=line_lightness, detail=spirograph_detail).convert("RGBA")
        alpha = rng.randint(36, 72)
    elif overlay_style == "tessellation":
        overlay = tessellation_wallpaper(width, height, rng, palette, supersample, tiling=tiling, outline_scale=tess_outline_width, line_width_scale=line_width, line_visibility=line_visibility, line_lightness=line_lightness, circle_mode=square_octagon_circle_mode, split_mode=square_octagon_split_mode, gap_mode=square_octagon_gap_mode).convert("RGBA")
        alpha = rng.randint(42, 82)
    else:
        overlay = geometric_wallpaper(width, height, rng, palette, supersample, line_width_scale=line_width, line_visibility=line_visibility, line_lightness=line_lightness).convert("RGBA")
        alpha = rng.randint(45, 82)
    blend = Image.blend(base, overlay, alpha / 255.0)
    return blend.convert("RGB")
