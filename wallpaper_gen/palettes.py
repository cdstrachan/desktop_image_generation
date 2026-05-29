from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Sequence

import numpy as np

Color = tuple[int, int, int]
RGBA = tuple[int, int, int, int]


@dataclass(frozen=True)
class Palette:
    name: str
    colors: tuple[Color, ...]
    pack: str = "core"

    @property
    def background(self) -> Color:
        return self.colors[0]

    @property
    def foreground(self) -> Color:
        return self.colors[-1]

    def pick(self, rng: random.Random, alpha: int = 255) -> RGBA:
        r, g, b = rng.choice(self.colors)
        return int(r), int(g), int(b), int(alpha)


PALETTES: tuple[Palette, ...] = (
    Palette("deep_ocean", ((4, 16, 31), (13, 52, 84), (32, 101, 121), (111, 171, 169), (220, 235, 219)), pack="calm"),
    Palette("sage_gold", ((15, 25, 20), (50, 75, 62), (105, 123, 90), (190, 166, 93), (240, 225, 180)), pack="earth"),
    Palette("desert_twilight", ((25, 19, 31), (72, 45, 69), (139, 83, 84), (208, 143, 95), (246, 218, 171)), pack="sunset"),
    Palette("rose_mist", ((35, 25, 40), (89, 60, 86), (157, 98, 117), (219, 159, 143), (246, 221, 204)), pack="pastel"),
    Palette("indigo_calm", ((10, 15, 41), (38, 43, 88), (77, 82, 133), (145, 154, 190), (229, 232, 240)), pack="calm"),
    Palette("mineral", ((14, 25, 30), (33, 59, 65), (80, 116, 109), (155, 163, 127), (232, 220, 183)), pack="earth"),
    Palette("moonlit", ((5, 7, 18), (19, 28, 54), (56, 74, 115), (130, 148, 180), (235, 236, 231)), pack="night"),
    Palette("warm_ink", ((17, 13, 12), (54, 33, 29), (111, 67, 50), (193, 132, 89), (241, 211, 176)), pack="earth"),
    Palette("aurora_glass", ((16, 31, 49), (68, 123, 150), (143, 191, 201), (214, 232, 219), (248, 248, 240)), pack="calm"),
    Palette("soft_sherbet", ((58, 39, 71), (158, 104, 136), (244, 171, 150), (255, 219, 169), (255, 245, 220)), pack="pastel"),
    Palette("pearl_dawn", ((42, 47, 76), (111, 136, 173), (191, 210, 220), (243, 229, 214), (255, 248, 242)), pack="pastel"),
    Palette("moss_stone", ((28, 36, 32), (72, 97, 82), (129, 152, 123), (198, 190, 145), (244, 237, 212)), pack="earth"),
    Palette("citrus_pop", ((64, 33, 66), (171, 62, 108), (244, 116, 84), (255, 193, 97), (255, 245, 187)), pack="vibrant"),
    Palette("lagoon_sun", ((22, 48, 93), (48, 120, 161), (110, 196, 200), (255, 221, 132), (255, 247, 226)), pack="vibrant"),
    Palette("prism_bloom", ((190, 65, 83), (241, 112, 19), (249, 212, 35), (170, 225, 215), (105, 150, 218)), pack="lowpoly"),
    Palette("spectrum_facet", ((221, 81, 74), (249, 160, 63), (250, 215, 117), (185, 217, 213), (126, 160, 222)), pack="lowpoly"),
    Palette("pastel_facet", ((201, 108, 130), (236, 160, 114), (247, 218, 171), (201, 228, 219), (138, 175, 226)), pack="lowpoly"),
    Palette("cool_prism", ((85, 76, 158), (121, 116, 196), (160, 199, 221), (213, 236, 230), (253, 244, 228)), pack="lowpoly"),
    Palette("jewel_night", ((23, 15, 47), (69, 39, 106), (130, 71, 153), (214, 118, 174), (255, 221, 196)), pack="jewel"),
    Palette("teal_orchid", ((17, 43, 60), (44, 92, 120), (96, 149, 154), (188, 193, 180), (246, 236, 229)), pack="calm"),
    Palette("pixel_coral", ((25, 106, 125), (38, 184, 213), (239, 91, 111), (252, 161, 97), (255, 217, 105)), pack="abstract"),
    Palette("cyan_sunset", ((20, 103, 124), (27, 191, 213), (119, 88, 168), (245, 90, 117), (255, 203, 95)), pack="abstract"),
    Palette("crystal_neon", ((44, 24, 87), (117, 38, 168), (226, 51, 135), (255, 142, 54), (39, 190, 226)), pack="crystal"),
    Palette("crystal_day", ((230, 221, 203), (237, 84, 88), (244, 86, 163), (93, 105, 226), (25, 180, 224)), pack="crystal"),
    Palette("islamic_blue", ((16, 43, 91), (35, 84, 166), (73, 151, 198), (233, 242, 246), (249, 248, 240)), pack="islamic"),
    Palette("cobalt_tile", ((20, 54, 120), (43, 97, 188), (65, 170, 181), (224, 236, 239), (247, 243, 231)), pack="islamic"),
    Palette("cobalt_garden", ((30, 62, 144), (34, 131, 166), (191, 74, 69), (103, 145, 84), (248, 241, 228)), pack="islamic"),
    Palette("mosaic_earth", ((49, 66, 98), (73, 103, 120), (184, 110, 74), (216, 181, 132), (242, 236, 221)), pack="islamic"),
    Palette("mosaic_jewel", ((26, 41, 80), (30, 100, 122), (178, 148, 56), (234, 230, 214), (250, 248, 243)), pack="islamic"),
    Palette("moroccan_sand", ((89, 76, 58), (164, 122, 92), (53, 108, 145), (225, 206, 178), (247, 240, 227)), pack="islamic"),
    Palette("hex_autumn", ((151, 168, 91), (184, 136, 174), (121, 173, 194), (128, 193, 184), (247, 203, 134), (220, 150, 77), (179, 75, 69), (72, 83, 84), (58, 69, 76)), pack="hex"),
    Palette("hex_desert", ((143, 159, 101), (176, 138, 162), (122, 176, 187), (137, 193, 181), (239, 199, 139), (205, 137, 75), (161, 69, 65), (82, 79, 72), (62, 68, 70)), pack="hex"),
)


def palette_names(pack: str | None = None) -> tuple[str, ...]:
    if pack in (None, "", "random"):
        return tuple(p.name for p in PALETTES)
    return tuple(p.name for p in PALETTES if p.pack == pack)


def all_pack_names() -> tuple[str, ...]:
    return tuple(sorted({p.pack for p in PALETTES}))


def palettes_in_pack(pack: str | None) -> tuple[Palette, ...]:
    if pack in (None, "", "random"):
        return PALETTES
    matches = tuple(p for p in PALETTES if p.pack == pack)
    if not matches:
        raise ValueError(f"Unknown palette pack: {pack!r}")
    return matches


def get_palette(name: str) -> Palette:
    for palette in PALETTES:
        if palette.name == name:
            return palette
    raise ValueError(f"Unknown palette: {name!r}")


def random_palette(rng: random.Random, pack: str | None = None) -> Palette:
    return rng.choice(palettes_in_pack(pack))


def hex_to_rgb(hex_color: str) -> Color:
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Expected #RRGGBB, got {hex_color!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def lerp_color(a: Sequence[int], b: Sequence[int], t: float) -> Color:
    t = max(0.0, min(1.0, float(t)))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


def gradient_lookup(values: np.ndarray, palette: Palette) -> np.ndarray:
    values = np.clip(values.astype(np.float32), 0.0, 1.0)
    colors = np.array(palette.colors, dtype=np.float32)
    x = values * (len(colors) - 1)
    lo = np.floor(x).astype(np.int32)
    hi = np.clip(lo + 1, 0, len(colors) - 1)
    t = (x - lo)[..., None]
    rgb = colors[lo] * (1.0 - t) + colors[hi] * t
    return np.clip(rgb, 0, 255).astype(np.uint8)


def make_linear_gradient(width: int, height: int, palette: Palette, angle: float = 0.0) -> np.ndarray:
    y, x = np.mgrid[0:height, 0:width]
    nx = x / max(1, width - 1) - 0.5
    ny = y / max(1, height - 1) - 0.5
    c = np.cos(angle)
    s = np.sin(angle)
    values = nx * c + ny * s
    values = (values - values.min()) / max(1e-9, float(values.max() - values.min()))
    return gradient_lookup(values, palette)


def add_vignette(rgb: np.ndarray, strength: float = 0.35) -> np.ndarray:
    height, width = rgb.shape[:2]
    y, x = np.mgrid[0:height, 0:width]
    nx = (x / max(1, width - 1) - 0.5) * 2.0
    ny = (y / max(1, height - 1) - 0.5) * 2.0
    d = np.sqrt(nx * nx + ny * ny)
    mask = np.clip(1.0 - strength * d**1.55, 0.0, 1.0)
    out = rgb.astype(np.float32) * mask[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)
