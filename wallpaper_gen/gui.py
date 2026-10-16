
from __future__ import annotations

import random
from pathlib import Path

from PIL import ImageTk

from .generators import GRADIENT_KINDS, GRADIENT_SHAPES, render_wallpaper
from .math3d import all_solid_names
from .palettes import all_pack_names, get_palette, palette_names, random_palette


def launch_gui() -> int:
    try:
        import tkinter as tk
        from tkinter import colorchooser, filedialog, messagebox, ttk
    except Exception as exc:
        raise SystemExit(f"Tkinter GUI is unavailable on this system: {exc}") from exc

    root = tk.Tk()
    root.title("Wallpaper Lab")
    root.geometry("1520x920")
    root.minsize(1180, 760)

    style_var = tk.StringVar(value="random")
    pack_var = tk.StringVar(value="random")
    palette_var = tk.StringVar(value="random")
    solid_var = tk.StringVar(value="random")
    tiling_var = tk.StringVar(value="random")
    tess_outline_var = tk.DoubleVar(value=1.0)
    line_width_var = tk.DoubleVar(value=1.0)
    line_visibility_var = tk.DoubleVar(value=1.0)
    line_lightness_var = tk.DoubleVar(value=0.0)
    penrose_symmetry_var = tk.StringVar(value="random")
    poly_mode_var = tk.StringVar(value="random")
    poly_opacity_var = tk.StringVar(value="random")
    spirograph_detail_var = tk.StringVar(value="high")
    circle_mode_var = tk.StringVar(value="random")
    split_mode_var = tk.StringVar(value="random")
    gap_mode_var = tk.StringVar(value="random")
    gradient_kind_var = tk.StringVar(value='random')
    gradient_shape_var = tk.StringVar(value='random')
    gradient_two_color_var = tk.BooleanVar(value=False)
    gradient_color_a_var = tk.StringVar(value='#19bad5')
    gradient_color_b_var = tk.StringVar(value='#ef5b6f')
    gradient_softness_var = tk.DoubleVar(value=1.0)
    gradient_softness_random_var = tk.BooleanVar(value=False)
    gradient_softness_text_var = tk.StringVar(value='1.00')

    width_var = tk.StringVar(value="2048")
    height_var = tk.StringVar(value="1152")
    brightness_var = tk.DoubleVar(value=1.12)
    saturation_var = tk.DoubleVar(value=1.0)
    supersample_var = tk.StringVar(value="2")
    preset_var = tk.StringVar(value="Desktop 2K balanced")

    seed_var = tk.StringVar(value="")
    batch_var = tk.StringVar(value="1")
    output_var = tk.StringVar(value=str(Path.cwd() / "wallpaper.png"))
    status_var = tk.StringVar(value="Ready")

    brightness_text_var = tk.StringVar(value="0.0")
    saturation_text_var = tk.StringVar(value="0.0")
    tess_outline_text_var = tk.StringVar(value="0.0")
    line_width_text_var = tk.StringVar(value="0.0")
    line_visibility_text_var = tk.StringVar(value="0.0")
    line_lightness_text_var = tk.StringVar(value="0.0")

    styles = [
        "random", "fractal", "tiling", "geometric", "polyhedra",
        "penrose", "hyperbolic", "lowpoly", "crystal", "rosette", "mandala", "spirograph",
        "tessellation", "hexmosaic", "mixed", "gradient"
    ]
    tiling_modes = [
        "random", "hex", "square", "triangle", "square_octagon",
        "square_octagon_triangles", "trihexagonal", "rhombille", "cairo"
    ]
    common_presets: dict[str, dict[str, str]] = {
        "Desktop 2K balanced": {"width": "2048", "height": "1152", "brightness": "1.12", "saturation": "1.0", "supersample": "2"},
        "Desktop QHD vivid": {"width": "2560", "height": "1440", "brightness": "1.10", "saturation": "1.25", "supersample": "2"},
        "Desktop 4K crisp": {"width": "3840", "height": "2160", "brightness": "1.08", "saturation": "1.10", "supersample": "2"},
        "Laptop 16:10": {"width": "2560", "height": "1600", "brightness": "1.12", "saturation": "1.0", "supersample": "2"},
        "Fast draft": {"width": "1600", "height": "900", "brightness": "1.08", "saturation": "1.0", "supersample": "1"},
        "Muted soft": {"width": "2048", "height": "1152", "brightness": "1.16", "saturation": "0.80", "supersample": "2"},
        "Bold saturated": {"width": "2048", "height": "1152", "brightness": "1.10", "saturation": "1.35", "supersample": "2"},
    }

    main = ttk.Frame(root, padding=12)
    main.pack(fill=tk.BOTH, expand=True)

    controls_host = ttk.Frame(main)
    controls_host.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))
    preview_frame = ttk.Frame(main)
    preview_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

    # Make controls scrollable.
    controls_canvas = tk.Canvas(controls_host, width=370, highlightthickness=0)
    controls_scroll = ttk.Scrollbar(controls_host, orient="vertical", command=controls_canvas.yview)
    controls = ttk.Frame(controls_canvas)
    controls.bind(
        "<Configure>",
        lambda e: controls_canvas.configure(scrollregion=controls_canvas.bbox("all"))
    )
    controls_window = controls_canvas.create_window((0, 0), window=controls, anchor="nw")
    controls_canvas.configure(yscrollcommand=controls_scroll.set)
    controls_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    controls_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _sync_canvas_width(event) -> None:
        controls_canvas.itemconfigure(controls_window, width=event.width)

    controls_canvas.bind("<Configure>", _sync_canvas_width)

    def _on_mousewheel(event) -> None:
        controls_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    controls_canvas.bind_all("<MouseWheel>", _on_mousewheel)

    # --- helpers -----------------------------------------------------------
    def add_labeled_entry(container, label: str, variable, row: int, width: int = 18) -> int:
        ttk.Label(container, text=label).grid(row=row, column=0, sticky="w", pady=(4, 2))
        ttk.Entry(container, textvariable=variable, width=width).grid(row=row + 1, column=0, sticky="ew")
        return row + 2

    def add_labeled_combo(container, label: str, variable, values, row: int, width: int = 18, state: str = "readonly") -> int:
        ttk.Label(container, text=label).grid(row=row, column=0, sticky="w", pady=(4, 2))
        ttk.Combobox(container, textvariable=variable, values=list(values), state=state, width=width).grid(
            row=row + 1, column=0, sticky="ew"
        )
        return row + 2

    def bind_decimal_label(source_var: tk.DoubleVar, text_var: tk.StringVar, decimals: int = 1) -> None:
        def _update(*_args) -> None:
            text_var.set(f"{source_var.get():.{decimals}f}")

        _update()
        source_var.trace_add("write", _update)

    def make_section(parent, title: str, expanded: bool = True):
        outer = ttk.Frame(parent)
        outer.pack(fill=tk.X, pady=(0, 10))
        header = ttk.Frame(outer)
        header.pack(fill=tk.X)

        state = {"expanded": expanded}
        btn_text = tk.StringVar()

        body = ttk.LabelFrame(outer, text=title, padding=10)
        body.columnconfigure(0, weight=1)

        def refresh() -> None:
            btn_text.set(("▾ " if state["expanded"] else "▸ ") + title)
            if state["expanded"]:
                body.pack(fill=tk.X, pady=(4, 0))
            else:
                body.pack_forget()

        def toggle() -> None:
            state["expanded"] = not state["expanded"]
            refresh()

        ttk.Button(header, textvariable=btn_text, command=toggle).pack(side=tk.LEFT, anchor="w")
        refresh()
        return body, refresh, state

    # --- sections ----------------------------------------------------------
    general_frame, _, _ = make_section(controls, "Pattern settings", expanded=True)
    style_specific_frame, _, _ = make_section(controls, "Style-specific settings", expanded=True)
    common_frame, _, _ = make_section(controls, "Common controls", expanded=True)
    output_frame, _, _ = make_section(controls, "Preview / output", expanded=True)

    # Pattern settings
    row = 0
    row = add_labeled_combo(general_frame, "Style", style_var, styles, row)
    row = add_labeled_combo(general_frame, "Palette pack", pack_var, ["random", *all_pack_names()], row)
    row = add_labeled_combo(general_frame, "Palette", palette_var, ["random", *palette_names()], row)

    # Style-specific subframes.
    poly_frame = ttk.Frame(style_specific_frame)
    poly_frame.columnconfigure(0, weight=1)
    tess_frame = ttk.Frame(style_specific_frame)
    tess_frame.columnconfigure(0, weight=1)
    penrose_frame = ttk.Frame(style_specific_frame)
    penrose_frame.columnconfigure(0, weight=1)
    spirograph_frame = ttk.Frame(style_specific_frame)
    spirograph_frame.columnconfigure(0, weight=1)
    gradient_frame = ttk.Frame(style_specific_frame)
    gradient_frame.columnconfigure(0, weight=1)
    gradient_row = add_labeled_combo(
        gradient_frame, 'Gradient blend', gradient_kind_var, GRADIENT_KINDS, 0
    )
    gradient_row = add_labeled_combo(
        gradient_frame, 'Gradient shapes', gradient_shape_var, GRADIENT_SHAPES, gradient_row
    )
    color_swatches = []

    def update_gradient_color_mode() -> None:
        state = tk.NORMAL if gradient_two_color_var.get() else tk.DISABLED
        for button in color_swatches:
            button.configure(state=state)

    ttk.Checkbutton(
        gradient_frame, text='A/B colours', variable=gradient_two_color_var,
        command=update_gradient_color_mode,
    ).grid(row=gradient_row, column=0, sticky='w', pady=(8, 2))
    gradient_row += 1
    swatch_frame = ttk.Frame(gradient_frame)
    swatch_frame.grid(row=gradient_row, column=0, sticky='ew')
    swatch_frame.columnconfigure((0, 1), weight=1)

    def choose_gradient_color(variable, button) -> None:
        _, color = colorchooser.askcolor(color=variable.get(), parent=root)
        if color:
            variable.set(color)
            button.configure(background=color, activebackground=color)

    for column, (label, variable) in enumerate((
        ('Colour A', gradient_color_a_var), ('Colour B', gradient_color_b_var)
    )):
        ttk.Label(swatch_frame, text=label).grid(row=0, column=column, sticky='w')
        button = tk.Button(
            swatch_frame, background=variable.get(), activebackground=variable.get(),
            width=12, height=2, relief='flat',
        )
        button.configure(
            command=lambda variable=variable, button=button: choose_gradient_color(variable, button)
        )
        button.grid(row=1, column=column, sticky='ew', padx=(0, 6))
        color_swatches.append(button)
    update_gradient_color_mode()
    gradient_row += 1
    ttk.Label(gradient_frame, text='Softness').grid(
        row=gradient_row, column=0, sticky='w', pady=(8, 2)
    )
    gradient_row += 1
    softness_frame = ttk.Frame(gradient_frame)
    softness_frame.grid(row=gradient_row, column=0, sticky='ew')
    softness_frame.columnconfigure(0, weight=1)
    softness_scale = ttk.Scale(
        softness_frame, from_=0.0, to=5.0, variable=gradient_softness_var, orient='horizontal'
    )
    softness_scale.grid(row=0, column=0, sticky='ew')
    ttk.Label(softness_frame, textvariable=gradient_softness_text_var, width=5).grid(
        row=0, column=1, padx=(6, 0)
    )
    ttk.Checkbutton(
        softness_frame, text='Random', variable=gradient_softness_random_var,
        command=lambda: softness_scale.configure(
            state=tk.DISABLED if gradient_softness_random_var.get() else tk.NORMAL
        ),
    ).grid(row=0, column=2, padx=(6, 0))
    bind_decimal_label(gradient_softness_var, gradient_softness_text_var, decimals=2)
    line_frame = ttk.Frame(style_specific_frame)
    line_frame.columnconfigure(0, weight=1)
    line_frame.columnconfigure(1, weight=1)
    mixed_hint = ttk.Label(
        style_specific_frame,
        text="These controls appear only when the current style can use them.",
        foreground="#666666",
        wraplength=320,
        justify="left",
    )
    mixed_hint.pack(fill=tk.X, pady=(0, 8))

    poly_row = 0
    poly_row = add_labeled_combo(poly_frame, "Solid", solid_var, ["random", "mix", *all_solid_names()], poly_row)
    poly_row = add_labeled_combo(poly_frame, "Polyhedra render", poly_mode_var, ["wire", "solid", "both", "random"], poly_row)
    poly_row = add_labeled_entry(poly_frame, "Polyhedra opacity", poly_opacity_var, poly_row)

    line_row = 0
    ttk.Label(line_frame, text="Line width").grid(row=line_row, column=0, sticky="w")
    ttk.Label(line_frame, text="Line visibility").grid(row=line_row, column=1, sticky="w")
    line_row += 1

    width_wrap = ttk.Frame(line_frame)
    width_wrap.grid(row=line_row, column=0, sticky="ew", padx=(0, 6))
    width_wrap.columnconfigure(0, weight=1)
    ttk.Scale(width_wrap, from_=0.20, to=5.00, variable=line_width_var, orient="horizontal").grid(row=0, column=0, sticky="ew")
    ttk.Label(width_wrap, textvariable=line_width_text_var, width=5).grid(row=0, column=1, padx=(6, 0))

    vis_wrap = ttk.Frame(line_frame)
    vis_wrap.grid(row=line_row, column=1, sticky="ew")
    vis_wrap.columnconfigure(0, weight=1)
    ttk.Scale(vis_wrap, from_=0.00, to=5.00, variable=line_visibility_var, orient="horizontal").grid(row=0, column=0, sticky="ew")
    ttk.Label(vis_wrap, textvariable=line_visibility_text_var, width=5).grid(row=0, column=1, padx=(6, 0))
    line_row += 1

    ttk.Label(line_frame, text="Line lightness", foreground="#444444").grid(row=line_row, column=0, sticky="w", pady=(8, 0))
    ttk.Label(line_frame, text="-1 = darker, +1 = lighter", foreground="#666666").grid(row=line_row, column=1, sticky="w", pady=(8, 0))
    line_row += 1

    light_wrap = ttk.Frame(line_frame)
    light_wrap.grid(row=line_row, column=0, columnspan=2, sticky="ew")
    light_wrap.columnconfigure(0, weight=1)
    ttk.Scale(light_wrap, from_=-1.00, to=1.00, variable=line_lightness_var, orient="horizontal").grid(row=0, column=0, sticky="ew")
    ttk.Label(light_wrap, textvariable=line_lightness_text_var, width=6).grid(row=0, column=1, padx=(6, 0))
    line_row += 1

    penrose_row = 0
    penrose_row = add_labeled_combo(
        penrose_frame,
        "Penrose symmetry",
        penrose_symmetry_var,
        ["random", "5", "6", "7", "8", "9", "10", "12"],
        penrose_row,
    )
    ttk.Label(
        penrose_frame,
        text="5 is classic. 6 gives a six-sided variant. Higher values are more experimental.",
        foreground="#666666",
        wraplength=320,
        justify="left",
    ).grid(row=penrose_row, column=0, sticky="w", pady=(2, 0))

    spiro_row = 0
    spiro_row = add_labeled_combo(
        spirograph_frame,
        "Spirograph detail",
        spirograph_detail_var,
        ["random", "normal", "high", "extreme"],
        spiro_row,
    )
    ttk.Label(
        spirograph_frame,
        text="Controls complexity for spirograph style and mixed spirograph overlays.",
        foreground="#666666",
        wraplength=320,
        justify="left",
    ).grid(row=spiro_row, column=0, sticky="w", pady=(2, 0))

    ttk.Label(
        line_frame,
        text="Applies to geometric, tiling, tessellation, penrose, hyperbolic, rosette, and mixed overlays.",
        foreground="#666666",
        wraplength=320,
        justify="left",
    ).grid(row=line_row, column=0, columnspan=2, sticky="w", pady=(8, 0))

    tess_row = 0
    tess_row = add_labeled_combo(tess_frame, "Tessellation tiling", tiling_var, tiling_modes, tess_row)
    ttk.Label(tess_frame, text="Tessellation outline width").grid(row=tess_row, column=0, sticky="w", pady=(4, 2))
    tess_row += 1
    tess_ow_wrap = ttk.Frame(tess_frame)
    tess_ow_wrap.grid(row=tess_row, column=0, sticky="ew")
    tess_ow_wrap.columnconfigure(0, weight=1)
    ttk.Scale(tess_ow_wrap, from_=0.00, to=5.00, variable=tess_outline_var, orient="horizontal").grid(row=0, column=0, sticky="ew")
    ttk.Label(tess_ow_wrap, textvariable=tess_outline_text_var, width=5).grid(row=0, column=1, padx=(6, 0))
    tess_row += 1
    ttk.Label(
        tess_frame,
        text="Extra tessellation-only outline multiplier. Global line width also applies.",
        foreground="#666666",
        wraplength=320,
        justify="left",
    ).grid(row=tess_row, column=0, sticky="w", pady=(2, 6))
    tess_row += 1
    tess_row = add_labeled_combo(tess_frame, "Open octagon fill", circle_mode_var, ["random", "white", "colours"], tess_row)
    tess_row = add_labeled_combo(tess_frame, "Split octagon triangles", split_mode_var, ["random", "white", "colours"], tess_row)
    tess_row = add_labeled_combo(tess_frame, "Split gap background", gap_mode_var, ["random", "white", "sheet", "per_octagon"], tess_row)

    # Common controls
    common_frame.columnconfigure(0, weight=1)
    common_frame.columnconfigure(1, weight=1)

    ttk.Label(common_frame, text="Preset").grid(row=0, column=0, sticky="w", columnspan=2)
    preset_combo = ttk.Combobox(common_frame, textvariable=preset_var, values=list(common_presets.keys()), state="readonly")
    preset_combo.grid(row=1, column=0, sticky="ew", padx=(0, 6))

    def apply_preset() -> None:
        preset = common_presets[preset_var.get()]
        width_var.set(preset["width"])
        height_var.set(preset["height"])
        brightness_var.set(preset["brightness"])
        saturation_var.set(preset["saturation"])
        supersample_var.set(preset["supersample"])
        status_var.set(f"Applied preset: {preset_var.get()}")
    ttk.Button(common_frame, text="Apply preset", command=apply_preset).grid(row=1, column=1, sticky="ew")

    ttk.Label(common_frame, text="Width").grid(row=2, column=0, sticky="w", pady=(8, 0))
    ttk.Label(common_frame, text="Height").grid(row=2, column=1, sticky="w", pady=(8, 0))
    ttk.Entry(common_frame, textvariable=width_var, width=10).grid(row=3, column=0, sticky="ew", padx=(0, 6))
    ttk.Entry(common_frame, textvariable=height_var, width=10).grid(row=3, column=1, sticky="ew")

    ttk.Label(common_frame, text="Brightness").grid(row=4, column=0, sticky="w", pady=(8, 0))
    ttk.Label(common_frame, text="Saturation").grid(row=4, column=1, sticky="w", pady=(8, 0))

    bright_wrap = ttk.Frame(common_frame)
    bright_wrap.grid(row=5, column=0, sticky="ew", padx=(0, 6))
    bright_wrap.columnconfigure(0, weight=1)
    ttk.Scale(bright_wrap, from_=0.50, to=1.80, variable=brightness_var, orient="horizontal").grid(row=0, column=0, sticky="ew")
    ttk.Label(bright_wrap, textvariable=brightness_text_var, width=5).grid(row=0, column=1, padx=(6, 0))

    sat_wrap = ttk.Frame(common_frame)
    sat_wrap.grid(row=5, column=1, sticky="ew")
    sat_wrap.columnconfigure(0, weight=1)
    ttk.Scale(sat_wrap, from_=0.00, to=2.00, variable=saturation_var, orient="horizontal").grid(row=0, column=0, sticky="ew")
    ttk.Label(sat_wrap, textvariable=saturation_text_var, width=5).grid(row=0, column=1, padx=(6, 0))

    ttk.Label(common_frame, text="Supersample").grid(row=6, column=0, sticky="w", pady=(8, 0))
    ttk.Entry(common_frame, textvariable=supersample_var, width=10).grid(row=7, column=0, sticky="ew", padx=(0, 6))
    ttk.Label(common_frame, text="Used by preview + final render", foreground="#666666").grid(row=7, column=1, sticky="w")

    # Output / preview settings
    output_frame.columnconfigure(0, weight=1)
    ttk.Label(output_frame, text="Seed (blank = random)").grid(row=0, column=0, sticky="w")
    ttk.Entry(output_frame, textvariable=seed_var, width=18).grid(row=1, column=0, sticky="ew")

    ttk.Label(output_frame, text="Batch size").grid(row=2, column=0, sticky="w", pady=(8, 0))
    ttk.Entry(output_frame, textvariable=batch_var, width=18).grid(row=3, column=0, sticky="ew")

    ttk.Label(output_frame, text="Output file").grid(row=4, column=0, sticky="w", pady=(8, 0))
    ttk.Entry(output_frame, textvariable=output_var).grid(row=5, column=0, sticky="ew")

    def browse_output() -> None:
        path = filedialog.asksaveasfilename(
            title="Save wallpaper as",
            defaultextension=".png",
            filetypes=[("PNG image", "*.png"), ("All files", "*.*")],
            initialfile=Path(output_var.get()).name,
        )
        if path:
            output_var.set(path)

    ttk.Button(output_frame, text="Browse...", command=browse_output).grid(row=6, column=0, sticky="ew", pady=(8, 0))

    # --- preview area ------------------------------------------------------
    preview_holder: dict[str, object] = {}
    preview_label = ttk.Label(preview_frame, anchor="center")
    preview_label.pack(fill=tk.BOTH, expand=True)
    ttk.Label(preview_frame, textvariable=status_var).pack(fill=tk.X, pady=(8, 0))

    def update_style_visibility(*_args) -> None:
        for frame in (
            poly_frame, tess_frame, penrose_frame, spirograph_frame, line_frame, gradient_frame
        ):
            frame.pack_forget()

        style = style_var.get()
        show_poly = style in {"random", "mixed", "polyhedra"}
        show_tess = style in {"random", "mixed", "tessellation"}
        show_penrose = style in {"random", "mixed", "penrose"}
        show_spiro = style in {"random", "mixed", "spirograph"}
        show_gradient = style in {'random', 'gradient'}
        show_line = style in {"random", "mixed", "geometric", "tiling", "tessellation", "hexmosaic", "rosette", "mandala", "spirograph", "penrose", "hyperbolic"}

        if show_poly:
            poly_frame.pack(fill=tk.X, pady=(0, 10))
        if show_penrose:
            penrose_frame.pack(fill=tk.X, pady=(0, 10))
        if show_spiro:
            spirograph_frame.pack(fill=tk.X, pady=(0, 10))
        if show_gradient:
            gradient_frame.pack(fill=tk.X, pady=(0, 10))
        if show_line:
            line_frame.pack(fill=tk.X, pady=(0, 10))
        if show_tess:
            tess_frame.pack(fill=tk.X, pady=(0, 10))

        if style == "hexmosaic":
            # hexmosaic is fixed hex mode; tess controls are not relevant.
            show_tess = False

        if not any((show_poly, show_tess, show_penrose, show_spiro, show_line, show_gradient)):
            mixed_hint.configure(text="No extra controls are needed for this style.")
        else:
            details = []
            if show_poly:
                details.append("polyhedra")
            if show_penrose:
                details.append("penrose")
            if show_spiro:
                details.append("spirograph")
            if show_gradient:
                details.append('gradient')
            if show_line:
                details.append("line")
            if show_tess:
                details.append("tessellation")
            mixed_hint.configure(text="Visible controls for: " + ", ".join(details))
        style_specific_frame.update_idletasks()

    style_var.trace_add("write", update_style_visibility)

    def current_settings() -> dict[str, object]:
        seed_text = seed_var.get().strip()
        return {
            "width": int(width_var.get()),
            "height": int(height_var.get()),
            "brightness": float(brightness_var.get()),
            "saturation": float(saturation_var.get()),
            "supersample": int(supersample_var.get()),
            "seed": int(seed_text) if seed_text else random.randrange(0, 2**63 - 1),
            "pack": pack_var.get(),
            "palette": palette_var.get(),
            "style": style_var.get(),
            "solid": solid_var.get(),
            "polyhedra_render": poly_mode_var.get(),
            "polyhedra_opacity": poly_opacity_var.get(),
            "square_octagon_circle_mode": circle_mode_var.get(),
            "square_octagon_split_mode": split_mode_var.get(),
            "square_octagon_gap_mode": gap_mode_var.get(),
            "tiling": tiling_var.get(),
            "spirograph_detail": spirograph_detail_var.get(),
            'gradient_kind': gradient_kind_var.get(),
            'gradient_shape': gradient_shape_var.get(),
            'gradient_color_a': gradient_color_a_var.get() if gradient_two_color_var.get() else None,
            'gradient_color_b': gradient_color_b_var.get() if gradient_two_color_var.get() else None,
            'gradient_softness': (
                'random' if gradient_softness_random_var.get() else float(gradient_softness_var.get())
            ),
            "penrose_symmetry": penrose_symmetry_var.get(),
            "tess_outline_width": float(tess_outline_var.get()),
            "line_width": float(line_width_var.get()),
            "line_visibility": float(line_visibility_var.get()),
            "line_lightness": float(line_lightness_var.get()),
        }

    def build_params(preview: bool = False, settings: dict[str, object] | None = None) -> tuple[dict[str, object], int]:
        settings = settings or current_settings()
        width = int(settings["width"])
        height = int(settings["height"])
        seed = int(settings["seed"])
        rng = random.Random(seed)

        pack_value = str(settings["pack"])
        palette_value = str(settings["palette"])
        if palette_value != "random":
            palette = get_palette(palette_value)
        elif pack_value != "random":
            palette = random_palette(rng, pack_value)
        else:
            palette = random_palette(rng)

        if preview:
            preview_max_w = 1100
            scale = min(1.0, preview_max_w / max(1, width))
            width = max(320, int(width * scale))
            height = max(180, int(height * scale))

        params = {
            "width": width,
            "height": height,
            "style": str(settings["style"]),
            "rng": rng,
            "palette": palette,
            "supersample": int(settings["supersample"]),
            "solid": str(settings["solid"]),
            "brightness": float(settings["brightness"]),
            "saturation": float(settings["saturation"]),
            "polyhedra_render": str(settings["polyhedra_render"]),
            "polyhedra_opacity": str(settings["polyhedra_opacity"]),
            "tiling": str(settings["tiling"]),
            "spirograph_detail": str(settings["spirograph_detail"]),
            'gradient_kind': str(settings['gradient_kind']),
            'gradient_shape': str(settings['gradient_shape']),
            'gradient_color_a': settings['gradient_color_a'],
            'gradient_color_b': settings['gradient_color_b'],
            'gradient_softness': str(settings['gradient_softness']),
            "penrose_symmetry": str(settings["penrose_symmetry"]),
            "tess_outline_width": float(settings["tess_outline_width"]),
            "line_width": float(settings["line_width"]),
            "line_visibility": float(settings["line_visibility"]),
            "line_lightness": float(settings["line_lightness"]),
            "square_octagon_circle_mode": str(settings["square_octagon_circle_mode"]),
            "square_octagon_split_mode": str(settings["square_octagon_split_mode"]),
            "square_octagon_gap_mode": str(settings["square_octagon_gap_mode"]),
        }
        return params, seed

    def numbered_path(path: Path, index: int, total: int) -> Path:
        if total <= 1:
            return path
        stem = path.stem
        suffix = path.suffix or ".png"
        return path.with_name(f"{stem}_{index:03d}{suffix}")

    def generate_preview() -> None:
        try:
            settings = current_settings()
            params, seed = build_params(preview=True, settings=settings)
            debug_info: dict[str, object] = {}
            img = render_wallpaper(**params, debug_info=debug_info)  # type: ignore[arg-type]
            img.thumbnail((1100, 760))
            tk_img = ImageTk.PhotoImage(img)
            preview_label.configure(image=tk_img)
            preview_label.image = tk_img
            preview_holder["settings"] = settings
            preview_holder["seed"] = seed
            preview_holder["palette_name"] = params["palette"].name
            resolved_style = str(debug_info.get("resolved_style", params["style"]))
            requested_style = str(params["style"])
            style_text = f"random -> {resolved_style}" if requested_style == "random" else resolved_style
            status_var.set(
                f"Preview seed={seed} palette={params['palette'].name} "
                f"style={style_text} size={settings['width']}x{settings['height']}"
            )
        except Exception as exc:
            messagebox.showerror("Preview failed", str(exc))

    def save_full() -> None:
        try:
            settings = preview_holder.get("settings")
            out = Path(output_var.get())
            batch_size = int(batch_var.get())
            if batch_size < 1:
                raise ValueError("Batch size must be at least 1.")

            settings_dict = settings if isinstance(settings, dict) else current_settings()
            base_seed = int(settings_dict["seed"])
            out.parent.mkdir(parents=True, exist_ok=True)

            first_out = out
            last_out = out
            first_seed = base_seed
            last_seed = base_seed
            last_palette = ""

            for i in range(batch_size):
                run_settings = dict(settings_dict)
                run_settings["seed"] = base_seed + i
                params, seed = build_params(preview=False, settings=run_settings)
                img = render_wallpaper(**params)  # type: ignore[arg-type]
                out_path = numbered_path(out, i + 1, batch_size)
                img.save(out_path, "PNG", optimize=True)
                if i == 0:
                    first_out = out_path
                    first_seed = seed
                last_out = out_path
                last_seed = seed
                last_palette = params["palette"].name

            if batch_size == 1:
                status_var.set(f"Saved {first_out} seed={first_seed} palette={last_palette}")
                messagebox.showinfo("Saved", f"Saved wallpaper to:\n{first_out}\n\nseed={first_seed}\npalette={last_palette}")
            else:
                status_var.set(
                    f"Saved {batch_size} wallpapers to {out.parent} seeds={first_seed}..{last_seed}"
                )
                messagebox.showinfo(
                    "Saved",
                    f"Saved {batch_size} wallpapers:\n"
                    f"first: {first_out}\n"
                    f"last:  {last_out}\n\n"
                    f"seeds: {first_seed}..{last_seed}\n"
                    f"last palette: {last_palette}",
                )
        except Exception as exc:
            messagebox.showerror("Save failed", str(exc))

    button_bar = ttk.Frame(controls)
    button_bar.pack(fill=tk.X, pady=(2, 0))
    ttk.Button(button_bar, text="Generate preview", command=generate_preview).pack(fill=tk.X, pady=(0, 6))
    ttk.Button(button_bar, text="Save wallpaper(s)", command=save_full).pack(fill=tk.X)

    bind_decimal_label(brightness_var, brightness_text_var, 1)
    bind_decimal_label(saturation_var, saturation_text_var, 1)
    bind_decimal_label(tess_outline_var, tess_outline_text_var, 1)
    bind_decimal_label(line_width_var, line_width_text_var, 1)
    bind_decimal_label(line_visibility_var, line_visibility_text_var, 1)
    bind_decimal_label(line_lightness_var, line_lightness_text_var, 1)

    update_style_visibility()
    generate_preview()
    root.mainloop()
    return 0
