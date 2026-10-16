from __future__ import annotations

import subprocess
import sys
from pathlib import Path

styles = ["fractal", "tiling", "geometric", "polyhedra", "mixed"]
out_dir = Path("outputs")
out_dir.mkdir(exist_ok=True)

for style in styles:
    cmd = [
        sys.executable,
        "-m",
        "wallpaper_gen",
        "--width",
        "1920",
        "--height",
        "1080",
        "--style",
        style,
        "--solid",
        "mix",
        "--out",
        str(out_dir / f"{style}.png"),
    ]
    subprocess.run(cmd, check=True)
