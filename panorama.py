"""The night field that the pupil reflects, seen by someone standing in the snow.

Everything is in pupil radii: x from the middle of the field, y down from the eye level.
"""

from pathlib import Path

import cv2
import numpy as np

from textures import ramp

ASSETS = Path(__file__).resolve().parent / "assets"
FIELD_SPAN = 2.7  # half of the width
FIELD_TOP, FIELD_BOTTOM = -1.20, 2.40
HORIZON = 0.12
EYE_HEIGHT = 1.6  # meters
MAX_TREES = 40
FOREST_SPAN = 2.1  # half of the width
FOREST_TOP, FOREST_BOTTOM = -0.60, 0.20
FOREST_SCALE = 420


def load_layers(name: str) -> np.ndarray:
    """A picture from bake.py, three separate channels."""
    pixels = cv2.imread(str(ASSETS / name))
    if pixels is None:
        raise FileNotFoundError(f"{ASSETS / name} is missing, run: python bake.py")
    return pixels[..., ::-1].copy()


def save_layers(name: str, layers: np.ndarray):
    pixels = np.round(np.clip(layers, 0.0, 1.0) * 255).astype(np.uint8)
    cv2.imwrite(str(ASSETS / name), pixels[..., ::-1])


def plant_trees(seed: int = 12) -> list[tuple[float, float, float, float]]:
    """A clearing ahead of the viewer, denser forest on both sides.

    Every tree is x, z, height and seed in meters. Firs have a negative height.
    """
    rng = np.random.default_rng(seed)
    trees = []
    for _ in range(4000):
        turn, away = rng.uniform(-2.6, 2.6), rng.uniform(1.65, 4.1) ** 2
        if abs(turn) < 0.14 + 1.25 / away or rng.random() > 0.35 + 0.65 * min(abs(turn), 1.0):
            continue
        x, z = away * np.sin(turn), away * np.cos(turn)
        is_fir = rng.random() < 0.45
        gap = 2.3 if is_fir else 1.5
        if any(np.hypot(x - a, z - b) < gap for a, b, *_ in trees):
            continue
        height = -rng.uniform(2.6, 6.0) if is_fir else rng.uniform(5.5, 10.0)
        trees.append((x, z, height, rng.uniform(0.0, 50.0)))
        if len(trees) == MAX_TREES:
            break
    return trees


def fir_places() -> list[tuple[float, float, float]]:
    """Firs as the viewer sees them: x, top and foot in pupil radii."""
    places = []
    for x, z, height, _ in plant_trees():
        if height < 0.0:
            away = np.hypot(x, z)
            top, foot = np.arcsinh((EYE_HEIGHT - np.array([-height, 0.0])) / away) + HORIZON
            places.append((float(np.arctan2(x, z)), float(top), float(foot)))
    return places


def _trunk(canvas, rng, x, base, height, width):
    """A bare crooked trunk with a few broken branches."""
    lean = rng.normal(0.0, 0.05)
    bend = rng.normal(0.0, 0.03)
    for t in np.linspace(0.0, 1.0, max(int(height * FOREST_SCALE / 2), 4)):
        at = x + height * (lean * t + bend * np.sin(3.0 * t)), base - height * t
        _dot(canvas, *at, width * (1.0 - 0.75 * t))
    for _ in range(rng.integers(2, 6)):
        t, side = rng.uniform(0.40, 0.95), rng.choice((-1.0, 1.0))
        x0, y0 = x + height * (lean * t + bend * np.sin(3.0 * t)), base - height * t
        length = height * rng.uniform(0.08, 0.20) * (1.25 - t)
        for s in np.linspace(0.0, 1.0, max(int(length * FOREST_SCALE), 3)):
            _dot(
                canvas,
                x0 + side * length * s,
                y0 - 0.7 * length * s * s,
                0.30 * width * (1 - 0.6 * s),
            )


def _fir(canvas, rng, x, base, height):
    """Sagging tiers of branches, wider toward the ground."""
    _trunk(canvas, rng, x, base, 0.15 * height, 0.03 * height)
    tiers = 9
    for i in range(tiers):
        t = i / tiers
        top, reach = base - height * (1.0 - t * 0.92), height * (0.03 + 0.21 * t)
        left, right = reach * rng.uniform(0.75, 1.15, 2)
        low = top + height * 0.16
        corners = (x, top), (x + right, low), (x, low - 0.03 * height), (x - left, low)
        cv2.fillPoly(canvas, [_forest_pixels(corners)], 255, cv2.LINE_AA, 4)


def _forest_pixels(points):
    corner = -FOREST_SPAN, FOREST_TOP
    return np.round((np.array(points) - corner) * FOREST_SCALE * 16).astype(np.int32)


def _dot(canvas, x, y, radius):
    center = _forest_pixels((x, y))
    size = max(round(radius * FOREST_SCALE * 16), 8)
    cv2.circle(canvas, tuple(map(int, center)), size, 255, -1, cv2.LINE_AA, 4)


def _edge_places(rng, count, clearing, gap):
    """Random places, denser away from the clearing in the middle."""
    places = []
    while len(places) < count:
        x = rng.uniform(-FOREST_SPAN, FOREST_SPAN)
        dense = rng.random() < ramp(abs(x), clearing, clearing + 0.75)
        if dense and all(abs(x - other) > gap for other in places):
            places.append(x)
    return places


def build_forest(seed: int = 35) -> np.ndarray:
    """Dark silhouettes along the horizon: a far edge, thin trees, a few large ones."""
    rng = np.random.default_rng(seed)
    shape = (
        round((FOREST_BOTTOM - FOREST_TOP) * FOREST_SCALE),
        round(2 * FOREST_SPAN * FOREST_SCALE),
    )
    far, middle, near = (np.zeros(shape, np.uint8) for _ in range(3))
    for x in np.arange(-FOREST_SPAN, FOREST_SPAN, 0.011):
        tall = 0.034 + 0.075 * ramp(abs(x), 0.10, 1.0)
        _fir(far, rng, x + rng.normal(0.0, 0.01), HORIZON + 0.012, tall * rng.uniform(0.6, 1.5))
    for x in _edge_places(rng, 54, 0.18, 0.030):
        height = rng.uniform(0.13, 0.27)
        if rng.random() < 0.22:
            _fir(middle, rng, x, HORIZON + 0.015, height)
        else:
            _trunk(middle, rng, x, HORIZON + 0.015, height, 0.0085)
    for x in _edge_places(rng, 17, 0.42, 0.10):
        height = rng.uniform(0.38, 0.60)
        if rng.random() < 0.25:
            _fir(near, rng, x, HORIZON + 0.025, 0.8 * height)
        else:
            _trunk(near, rng, x, HORIZON + 0.025, height, 0.019)
    # Distant trees dissolve in the glow.
    layers = [cv2.GaussianBlur(far, (0, 0), 1.6) * 0.86, middle * 0.90, near * 0.98]
    return np.round(np.max(layers, axis=0)).astype(np.uint8)[..., None]
