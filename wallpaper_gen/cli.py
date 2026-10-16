from __future__ import annotations

import argparse
import random
import secrets
from pathlib import Path

from .drawing import save_png
from .generators import GRADIENT_KINDS, GRADIENT_SHAPES, Style, render_wallpaper
from .math3d import SolidName, all_solid_names
from .palettes import PALETTES, Palette, all_pack_names, random_palette


POLY_MODES = ("wire", "solid", "both", "random")
TILING_MODES = ("random", "hex", "square", "triangle", "square_octagon", "square_octagon_triangles", "trihexagonal", "rhombille", "cairo")
CIRCLE_MODES = ("random", "white", "colours")
SPLIT_MODES = ("random", "white", "colours")
GAP_MODES = ("random", "white", "sheet", "per_octagon")
SPIROGRAPH_DETAIL_MODES = ("random", "normal", "high", "extreme")


def _style(value: str) -> Style:
    allowed = {"random", "fractal", "tiling", "geometric", "polyhedra", "mixed", "penrose", "hyperbolic", "lowpoly", "crystal", "rosette", "mandala", "spirograph", "hexmosaic", "tessellation", "gradient"}
    if value not in allowed:
        raise argparse.ArgumentTypeError(f"style must be one of: {', '.join(sorted(allowed))}")
    return value  # type: ignore[return-value]


def _palette(value: str) -> Palette | None:
    if value in ("random", ""):
        return None
    for palette in PALETTES:
        if palette.name == value:
            return palette
    names = ", ".join(p.name for p in PALETTES)
    raise argparse.ArgumentTypeError(f"palette must be random or one of: {names}")


def _palette_pack(value: str) -> str | None:
    if value in ("random", ""):
        return None
    allowed = set(all_pack_names())
    if value not in allowed:
        raise argparse.ArgumentTypeError(f"palette pack must be random or one of: {', '.join(sorted(allowed))}")
    return value


def _solid(value: str) -> SolidName | str:
    allowed = set(all_solid_names()) | {"random", "mix"}
    if value not in allowed:
        raise argparse.ArgumentTypeError(f"solid must be one of: {', '.join(sorted(allowed))}")
    return value


def _poly_mode(value: str) -> str:
    if value not in POLY_MODES:
        raise argparse.ArgumentTypeError(f"polyhedra render must be one of: {', '.join(POLY_MODES)}")
    return value


def _poly_opacity(value: str) -> str:
    text = value.strip().lower()
    if text in ("random", "rand"):
        return "random"
    try:
        numeric = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("polyhedra opacity must be 'random', a 0..1 fraction, or a 0..255 alpha value") from exc
    if numeric < 0 or numeric > 255:
        raise argparse.ArgumentTypeError("polyhedra opacity must be between 0 and 1, between 0 and 255, or 'random'")
    return text


def _tiling(value: str) -> str:
    if value not in TILING_MODES:
        raise argparse.ArgumentTypeError(f"tiling must be one of: {', '.join(TILING_MODES)}")
    return value


def _circle_mode(value: str) -> str:
    if value not in CIRCLE_MODES:
        raise argparse.ArgumentTypeError(f"circle mode must be one of: {', '.join(CIRCLE_MODES)}")
    return value


def _split_mode(value: str) -> str:
    if value not in SPLIT_MODES:
        raise argparse.ArgumentTypeError(f"split mode must be one of: {', '.join(SPLIT_MODES)}")
    return value


def _gap_mode(value: str) -> str:
    if value not in GAP_MODES:
        raise argparse.ArgumentTypeError(f"gap mode must be one of: {', '.join(GAP_MODES)}")
    return value


def _spirograph_detail(value: str) -> str:
    if value not in SPIROGRAPH_DETAIL_MODES:
        raise argparse.ArgumentTypeError(f"spirograph detail must be one of: {', '.join(SPIROGRAPH_DETAIL_MODES)}")
    return value


def _line_width(value: str) -> float | str:
    text = value.strip().lower()
    if text in ("random", "rand"):
        return "random"
    try:
        v = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("line width must be 'random' or a positive number") from exc
    if v <= 0:
        raise argparse.ArgumentTypeError("line width must be greater than 0")
    return v


def _line_visibility(value: str) -> float | str:
    text = value.strip().lower()
    if text in ("random", "rand"):
        return "random"
    try:
        v = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("line visibility must be 'random' or a number") from exc
    if v < 0:
        raise argparse.ArgumentTypeError("line visibility must be 0 or greater")
    return v


def _line_lightness(value: str) -> float | str:
    text = value.strip().lower()
    if text in ("random", "rand"):
        return "random"
    try:
        v = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("line lightness must be 'random' or a number between -1 and 1") from exc
    if v < -1 or v > 1:
        raise argparse.ArgumentTypeError("line lightness must be between -1 and 1")
    return v


def _penrose_symmetry(value: str) -> int | str:
    text = value.strip().lower()
    if text in ("random", "rand", ""):
        return "random"
    try:
        v = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("penrose symmetry must be 'random' or an integer 5 or greater") from exc
    if v < 5:
        raise argparse.ArgumentTypeError("penrose symmetry must be 5 or greater")
    return v


def _gradient_softness(value: str) -> float | str:
    if value.strip().lower() == 'random':
        return 'random'
    try:
        softness = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Gradient softness must be random or 0..5.') from exc
    if not 0.0 <= softness <= 5.0:
        raise argparse.ArgumentTypeError('Gradient softness must be random or 0..5.')
    return softness


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate procedural desktop wallpapers: fractals, geometric patterns, Islamic-inspired tiling, rosettes, mandalas, spirographs, generalized tessellations, Penrose-style tiling, hyperbolic tessellation, low-poly facets, crystal facets, and Platonic solids.")
    parser.add_argument("--width", "--screen-width", dest="width", type=int, default=2048, help="Screen width / image width in pixels. Default: 2048")
    parser.add_argument("--height", "--screen-height", dest="height", type=int, default=1152, help="Screen height / image height in pixels. Default: 1152")
    parser.add_argument("--style", type=_style, default="random", help="random, gradient, fractal, tiling, geometric, polyhedra, penrose, hyperbolic, lowpoly, crystal, rosette, mandala, spirograph, tessellation, hexmosaic, or mixed")
    parser.add_argument(
        '--gradient-kind', choices=GRADIENT_KINDS, default='random',
        help='For gradient: random, linear, radial, square, or waves. Default: random',
    )
    parser.add_argument(
        '--gradient-shape', choices=GRADIENT_SHAPES, default='random',
        help='For gradient: random, none, circles, squares, lines, rings, or mixed.',
    )
    parser.add_argument(
        '--gradient-color-a', default=None,
        help='Gradient start colour as #RRGGBB. Requires --gradient-color-b.',
    )
    parser.add_argument(
        '--gradient-color-b', default=None,
        help='Gradient end colour as #RRGGBB. Requires --gradient-color-a.',
    )
    parser.add_argument(
        '--gradient-softness', type=_gradient_softness, default=1.0,
        help='Gradient softness: random or 0..5 (0 = hard, 5 = very soft). Default: 1',
    )
    parser.add_argument("--solid", type=_solid, default="random", help="For polyhedra: tetrahedron, cube, octahedron, icosahedron, dodecahedron, random, or mix")
    parser.add_argument("--tiling", type=_tiling, default="random", help="For tessellation: random, hex, square, triangle, square_octagon, square_octagon_triangles, trihexagonal, rhombille, or cairo. Default: random")
    parser.add_argument("--polyhedra-render", type=_poly_mode, default="random", help="For polyhedra: wire, solid, both, or random. Solid/both uses different palette colors on faces. Default: random")
    parser.add_argument("--polyhedra-opacity", type=_poly_opacity, default="random", help="For solid polyhedra faces: random, 0..1 opacity fraction, or 0..255 alpha. Default: random")
    parser.add_argument("--palette", type=_palette, default="random", help="random or a named palette")
    parser.add_argument("--palette-pack", type=_palette_pack, default="random", help="random or a named palette pack")
    parser.add_argument("--seed", type=int, default=None, help="Integer seed. Omit for a different wallpaper every run.")
    parser.add_argument("--supersample", type=int, default=2, help="Antialias scale for vector styles. 1 is fastest; 2 or 3 is smoother.")
    parser.add_argument("--brightness", type=float, default=1.12, help="Global brightness multiplier. 1.0 = unchanged, 1.12 = brighter default, 0.9 = darker.")
    parser.add_argument("--saturation", type=float, default=1.0, help="Global saturation multiplier. 1.0 = unchanged, 0.7 = muted, 1.35 = more colorful.")
    parser.add_argument("--tess-outline-width", type=float, default=1.0, help="Tessellation outline multiplier. 0 hides most outlines, 1.0 is normal, 2.0 is heavy.")
    parser.add_argument("--line-width", type=_line_width, default="random", help="Line thickness multiplier for line-driven styles (geometric/tiling/tessellation/rosette), or random. Typical range 0.2..5.0.")
    parser.add_argument("--line-visibility", type=_line_visibility, default="random", help="Line alpha multiplier, or random. Typical range 0..5.")
    parser.add_argument("--line-lightness", type=_line_lightness, default="random", help="Line color shift from -1..1, or random. Negative darkens lines, positive lightens lines.")
    parser.add_argument("--spirograph-detail", type=_spirograph_detail, default="high", help="For spirograph: random, normal, high, or extreme detail. Default: high")
    parser.add_argument("--penrose-symmetry", type=_penrose_symmetry, default="random", help="For penrose style: random or integer >= 5. Use 6 for a six-sided variant.")
    parser.add_argument("--square-octagon-circle-mode", type=_circle_mode, default="random", help="For square_octagon and square_octagon_triangles: controls the large open octagon fill: random, white, or colours. Default: random")
    parser.add_argument("--square-octagon-split-mode", type=_split_mode, default="random", help="For square_octagon_triangles: controls the triangle wedges inside split octagons: random, white, or colours. Default: random")
    parser.add_argument("--square-octagon-gap-mode", type=_gap_mode, default="random", help="For square_octagon_triangles: controls the white gap/background spaces: random, white, sheet, or per_octagon. Default: random")
    parser.add_argument("--out", type=Path, default=Path("wallpaper.png"), help="Output PNG path. Default: wallpaper.png")
    parser.add_argument("--batch", type=int, default=1, help="Generate N wallpapers. Output names get numbered when N > 1.")
    parser.add_argument("--gui", action="store_true", help="Launch the Tkinter GUI instead of running a CLI generation.")
    return parser


def numbered_path(path: Path, index: int, total: int) -> Path:
    if total <= 1:
        return path
    stem = path.stem
    suffix = path.suffix or ".png"
    return path.with_name(f"{stem}_{index:03d}{suffix}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.gui:
        from .gui import launch_gui
        return launch_gui()
    if args.width < 128 or args.height < 128:
        raise SystemExit("Width and height must be at least 128 pixels.")
    if args.supersample < 1 or args.supersample > 4:
        raise SystemExit("Supersample must be between 1 and 4.")
    if args.batch < 1:
        raise SystemExit("Batch must be at least 1.")
    if args.brightness <= 0:
        raise SystemExit("Brightness must be greater than 0.")
    if args.saturation < 0:
        raise SystemExit("Saturation must be 0 or greater.")

    base_seed = args.seed if args.seed is not None else secrets.randbits(63)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    for i in range(args.batch):
        seed = base_seed + i
        rng = random.Random(seed)
        palette = args.palette or random_palette(rng, args.palette_pack)
        img = render_wallpaper(width=args.width, height=args.height, style=args.style, rng=rng, palette=palette, supersample=args.supersample, solid=args.solid, brightness=args.brightness, polyhedra_render=args.polyhedra_render, polyhedra_opacity=args.polyhedra_opacity, tiling=args.tiling, saturation=args.saturation, tess_outline_width=args.tess_outline_width, line_width=args.line_width, line_visibility=args.line_visibility, line_lightness=args.line_lightness, penrose_symmetry=args.penrose_symmetry, spirograph_detail=args.spirograph_detail, square_octagon_circle_mode=args.square_octagon_circle_mode, square_octagon_split_mode=args.square_octagon_split_mode, square_octagon_gap_mode=args.square_octagon_gap_mode, gradient_kind=args.gradient_kind, gradient_shape=args.gradient_shape, gradient_color_a=args.gradient_color_a, gradient_color_b=args.gradient_color_b, gradient_softness=args.gradient_softness)
        out_path = numbered_path(args.out, i + 1, args.batch)
        save_png(img, str(out_path))
        print(f"saved={out_path} seed={seed} style={args.style} tiling={args.tiling} palette={palette.name} pack={palette.pack} solid={args.solid} polyhedra_render={args.polyhedra_render} polyhedra_opacity={args.polyhedra_opacity} brightness={args.brightness} saturation={args.saturation} tess_outline_width={args.tess_outline_width} line_width={args.line_width} line_visibility={args.line_visibility} line_lightness={args.line_lightness} spirograph_detail={args.spirograph_detail} penrose_symmetry={args.penrose_symmetry} square_octagon_circle_mode={args.square_octagon_circle_mode} square_octagon_split_mode={args.square_octagon_split_mode} square_octagon_gap_mode={args.square_octagon_gap_mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
