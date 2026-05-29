from __future__ import annotations

import math
import random
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

import numpy as np

SolidName = Literal["tetrahedron", "cube", "octahedron", "icosahedron", "dodecahedron"]


@dataclass(frozen=True)
class Solid:
    name: SolidName
    vertices: np.ndarray
    edges: tuple[tuple[int, int], ...]


def normalize_vertices(vertices: np.ndarray) -> np.ndarray:
    vertices = vertices.astype(np.float64)
    max_norm = np.linalg.norm(vertices, axis=1).max()
    return vertices / max_norm


def infer_edges(vertices: np.ndarray, tolerance: float = 1.04) -> tuple[tuple[int, int], ...]:
    distances: list[float] = []
    pairs: list[tuple[int, int, float]] = []
    for i, j in combinations(range(len(vertices)), 2):
        d = float(np.linalg.norm(vertices[i] - vertices[j]))
        distances.append(d)
        pairs.append((i, j, d))
    min_d = min(d for d in distances if d > 1e-9)
    cutoff = min_d * tolerance
    return tuple((i, j) for i, j, d in pairs if d <= cutoff)


def make_solid(name: SolidName) -> Solid:
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    if name == "tetrahedron":
        vertices = np.array([
            [1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]
        ], dtype=np.float64)
    elif name == "cube":
        vertices = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], dtype=np.float64)
    elif name == "octahedron":
        vertices = np.array([
            [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]
        ], dtype=np.float64)
    elif name == "icosahedron":
        vertices = np.array(
            [[0, s1, s2 * phi] for s1 in (-1, 1) for s2 in (-1, 1)] +
            [[s1, s2 * phi, 0] for s1 in (-1, 1) for s2 in (-1, 1)] +
            [[s1 * phi, 0, s2] for s1 in (-1, 1) for s2 in (-1, 1)],
            dtype=np.float64,
        )
    elif name == "dodecahedron":
        vertices = np.array(
            [[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)] +
            [[0, y / phi, z * phi] for y in (-1, 1) for z in (-1, 1)] +
            [[x / phi, y * phi, 0] for x in (-1, 1) for y in (-1, 1)] +
            [[x * phi, 0, z / phi] for x in (-1, 1) for z in (-1, 1)],
            dtype=np.float64,
        )
    else:
        raise ValueError(f"Unknown solid {name!r}")

    vertices = normalize_vertices(vertices)
    return Solid(name=name, vertices=vertices, edges=infer_edges(vertices))


def random_rotation(rng: random.Random) -> np.ndarray:
    ax = rng.random() * math.tau
    ay = rng.random() * math.tau
    az = rng.random() * math.tau
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    return rz @ ry @ rx


def rotate(vertices: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    return vertices @ matrix.T


def project(vertices: np.ndarray, cx: float, cy: float, scale: float, perspective: float = 2.8) -> np.ndarray:
    z = vertices[:, 2]
    factor = perspective / (perspective - z)
    x = cx + vertices[:, 0] * scale * factor
    y = cy + vertices[:, 1] * scale * factor
    return np.stack([x, y], axis=1)


def all_solid_names() -> tuple[SolidName, ...]:
    return "tetrahedron", "cube", "octahedron", "icosahedron", "dodecahedron"
