
## New in v21

- started again from v19
- added a separate `Split gap background` control for the visible white gap/background spaces in `square_octagon_triangles`
- this is separate from:
  - `Open octagon fill`
  - `Split octagon triangles`

Modes:
- `white`
- `sheet` — one palette-derived light color for the whole sheet
- `per_octagon` — varying light palette-derived colors across the gap spaces
- `random`

CLI:
```bash
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --square-octagon-gap-mode white --out split_gaps_white.png
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --square-octagon-gap-mode sheet --out split_gaps_sheet.png
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --square-octagon-gap-mode per_octagon --out split_gaps_per_octagon.png
```


## New in v19

- added a separate option for the triangle wedges inside `square_octagon_triangles`
- the split-octagon wedges can now be:
  - `white`
  - `colours`
  - `random`
- the existing `white / colours / random` option still controls the large open octagons

Examples:
```bash
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --square-octagon-circle-mode white --square-octagon-split-mode white --out split_all_white.png
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --square-octagon-circle-mode white --square-octagon-split-mode colours --out split_coloured_triangles.png
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --square-octagon-circle-mode colours --square-octagon-split-mode random --out split_random_triangles.png
```


## New in v18

- reduced heavy black and dark gray usage in generated images
- tessellation shadow regions are now smaller and lighter
- hex palettes no longer use near-black cells
- dark palette-derived tessellation colors are lifted to a readable luminance floor
- square-octagon outlines are softened so cells remain easier to distinguish


## New in v17

- reverted the square-octagon connector squares to stay colored
- moved the `white / colours / random` option so it applies to the large open octagons instead
- softened the darkest outlines in square-octagon tessellations to improve visibility

Examples:
```bash
python -m wallpaper_gen --style tessellation --tiling square_octagon --square-octagon-circle-mode white --out square_octagon_white_open_octagons.png
python -m wallpaper_gen --style tessellation --tiling square_octagon --square-octagon-circle-mode colours --out square_octagon_coloured_open_octagons.png
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --square-octagon-circle-mode random --out square_octagon_triangles_random_open_octagons.png
```


## New in v16

- any control that offers `random` now defaults to `random`
- brightness and saturation in the GUI are now sliders
- added square-octagon inside-circle color mode:
  - `random`
  - `white`
  - `colours`

### Square-octagon inside circles

Applies to:
- `square_octagon`
- `square_octagon_triangles`

CLI:
```bash
python -m wallpaper_gen --style tessellation --tiling square_octagon --square-octagon-circle-mode colours --out sq_oct_colours.png
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --square-octagon-circle-mode white --out sq_oct_white.png
```


## New in v15

- added collapsible GUI sections
- added common-control presets
- added per-style show/hide for irrelevant controls
- grouped the interface into clearer sections and made the control panel scrollable

### GUI additions

Sections:
- `Pattern settings`
- `Style-specific settings`
- `Common controls`
- `Preview / output`

Common presets:
- Desktop 2K balanced
- Desktop QHD vivid
- Desktop 4K crisp
- Laptop 16:10
- Fast draft
- Muted soft
- Bold saturated

Style-aware visibility:
- polyhedra controls appear only for `random`, `mixed`, `polyhedra`, and `platonic`
- tessellation controls appear only for `random`, `mixed`, and `tessellation`
- irrelevant controls are hidden for the other styles


## New in v14

- reworked polyhedra face transparency so solid faces render on a separate alpha layer
- rechecked `--polyhedra-opacity` handling
- reorganized the GUI so common controls are grouped together
- grouped width, height, brightness, saturation, and supersample into a `Common controls` section


## New in v13

- added tessellation variants: `trihexagonal`, `rhombille`, and `cairo`
- added `--tess-outline-width`
- added GUI control for tessellation outline width
- added samples for the new tiling modes


## New in v12

- fixed and made polyhedra opacity more obvious
- added `--saturation`
- added GUI saturation control
- added tessellation variant `square_octagon_triangles`
- made square-octagon tessellation more colorful by default

# Wallpaper Fractals Project

Procedural Python wallpaper generator for:

- fractals
- geometric patterns
- Islamic-inspired tiling motifs
- rosette medallions
- Penrose-style quasi-periodic tiling
- hyperbolic tessellation
- Platonic solids / polyhedra
- low-poly faceted wallpapers
- crystal facets
- generalized tessellation wallpapers (hex, square, triangle, square-octagon)
- hexagonal mosaic / honeycomb band wallpapers
- mixed styles

Each run produces a different wallpaper unless you pass a fixed `--seed`.

## New in v10

- added a generalized `tessellation` style
- added `--tiling` with `hex`, `square`, `triangle`, `square_octagon`, or `random`
- kept `hexmosaic` as a backward-compatible alias for the hex tessellation
- added GUI control for tessellation tiling

## New in v8

- fixed GUI save so it saves the same generated design shown in preview by reusing the preview seed
- preview scaling now preserves aspect ratio
- removed `pixelcloud` from public styles, GUI, random mode, and mixed mode

## New in v7

- added `--polyhedra-opacity`
- `--polyhedra-opacity random` chooses a different suitable face opacity each run
- `--polyhedra-opacity 0.85` uses fractional opacity
- `--polyhedra-opacity 220` uses direct 0..255 alpha
- `--polyhedra-render random` now randomly chooses `wire`, `solid`, or `both`
- solid / both polyhedra keep different palette colors on different faces

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## CLI examples

Random wallpaper:

```bash
python -m wallpaper_gen --out wallpaper.png
```

Random polyhedra render mode and opacity:

```bash
python -m wallpaper_gen --style polyhedra --solid random --polyhedra-render random --polyhedra-opacity random --out polyhedra_random.png
```

Opaque solid polyhedra:

```bash
python -m wallpaper_gen --style polyhedra --solid icosahedron --polyhedra-render solid --polyhedra-opacity 1.0 --out polyhedra_opaque.png
```

Semi-transparent faces plus wireframe edges:

```bash
python -m wallpaper_gen --style polyhedra --solid dodecahedron --polyhedra-render both --polyhedra-opacity 0.65 --out polyhedra_both.png
```

Rosette medallion:

```bash
python -m wallpaper_gen --style rosette --palette-pack islamic --out rosette.png
```

Tessellation examples:

```bash
python -m wallpaper_gen --style tessellation --tiling hex --palette-pack hex --out tess_hex.png
python -m wallpaper_gen --style tessellation --tiling square --palette-pack hex --out tess_square.png
python -m wallpaper_gen --style tessellation --tiling triangle --palette-pack hex --out tess_triangle.png
python -m wallpaper_gen --style tessellation --tiling square_octagon --out tess_square_octagon.png
```

GUI:

```bash
python -m wallpaper_gen --gui
```

## Available styles

```text
random
fractal
tiling
geometric
polyhedra
platonic
penrose
hyperbolic
lowpoly
crystal
rosette
tessellation
hexmosaic
mixed
```

## Polyhedra controls

```text
--polyhedra-render wire
--polyhedra-render solid
--polyhedra-render both
--polyhedra-render random

--polyhedra-opacity random
--polyhedra-opacity 0.35
--polyhedra-opacity 0.85
--polyhedra-opacity 180
--polyhedra-opacity 255
```

## Line clarity controls

For line-focused styles such as `geometric`, `tiling`, `tessellation`, and `rosette`:

```text
--line-width 1.0        # stroke thickness multiplier
--line-visibility 1.0   # stroke alpha multiplier
--line-lightness 0.0    # -1 darken, +1 lighten stroke color
```

Examples:

```bash
python -m wallpaper_gen --style geometric --line-width 1.8 --line-visibility 1.25 --out geometric_bold.png
python -m wallpaper_gen --style geometric --line-width 1.4 --line-lightness 0.35 --out geometric_lighter_lines.png
python -m wallpaper_gen --style tessellation --tiling square_octagon --line-width 1.5 --line-visibility 1.3 --out tess_bolder_lines.png
```

## Palette packs

Available packs include:

- `calm`
- `earth`
- `sunset`
- `pastel`
- `vibrant`
- `lowpoly`
- `night`
- `jewel`
- `abstract`
- `crystal`
- `islamic`

## Notes

- `--width` / `--screen-width` defaults to `2048`
- `--height` / `--screen-height` defaults to `1152`
- `--brightness` defaults to `1.12`
- `--supersample 2` is a good balance of quality and speed
- Reuse the printed seed to reproduce a wallpaper you like

## Hex mosaic example

```bash
python -m wallpaper_gen --style hexmosaic --palette-pack hex --out hexmosaic.png
```

## Tessellation controls

```text
--tiling random
--tiling hex
--tiling square
--tiling triangle
--tiling square_octagon
```

## Saturation

```bash
python -m wallpaper_gen --saturation 0.75 --out muted.png
python -m wallpaper_gen --saturation 1.35 --out colorful.png
```

## Split octagon tessellation

```bash
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --saturation 1.25 --out octagon_triangles.png
```

## Additional tessellations

```bash
python -m wallpaper_gen --style tessellation --tiling trihexagonal --palette-pack hex --out trihexagonal.png
python -m wallpaper_gen --style tessellation --tiling rhombille --palette-pack hex --out rhombille.png
python -m wallpaper_gen --style tessellation --tiling cairo --palette-pack hex --out cairo.png
```

## Tessellation outline width

```bash
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --tess-outline-width 0.5 --out thin_lines.png
python -m wallpaper_gen --style tessellation --tiling square_octagon_triangles --tess-outline-width 2.0 --out heavy_lines.png
```

## GUI organization

The GUI now groups frequently used controls into:

- `Pattern settings`
- `Common controls`
- `Preview / output`

## Polyhedra opacity examples

```bash
python -m wallpaper_gen --style polyhedra --polyhedra-render solid --polyhedra-opacity 0.10 --out very_transparent.png
python -m wallpaper_gen --style polyhedra --polyhedra-render solid --polyhedra-opacity 0.50 --out medium.png
python -m wallpaper_gen --style polyhedra --polyhedra-render solid --polyhedra-opacity 1.00 --out opaque.png
```
# desktop_image_generation
