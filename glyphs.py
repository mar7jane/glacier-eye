"""Draws the symbol atlas. The shader picks a symbol for every cell."""

import os
from pathlib import Path

import cv2
import numpy as np
import pygame

import config as cfg


def _font_path() -> str | None:
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for name in cfg.FONT_FILES:
        if (fonts / name).is_file():
            return str(fonts / name)
    return None  # pygame's built-in font


def _draw_masks(chars: str, cell: tuple[int, int]) -> dict[str, np.ndarray]:
    pygame.font.init()
    font = pygame.font.Font(_font_path(), 96)
    big = {}
    for ch in chars:
        surface = font.render(ch, True, (255, 255, 255), (0, 0, 0))
        big[ch] = pygame.surfarray.array3d(surface)[..., 0].T.astype(np.float32) / 255.0
    ink = np.maximum.reduce([m.max(1) for m in big.values()])
    rows = np.flatnonzero(ink > 0.2)
    masks = {}
    for ch, m in big.items():
        small = cv2.resize(m[rows[0] : rows[-1] + 1], cell, interpolation=cv2.INTER_AREA)
        # Downscaling fades the strokes.
        masks[ch] = np.clip(small / max(small.max(), 0.35), 0.0, 1.0) ** 0.85
    return masks


def cell_size(height: int) -> tuple[int, int]:
    h = max(round(height / cfg.GRID_ROWS), cfg.CELL_MIN)
    return max(round(h * cfg.CELL_ASPECT), 4), h


def build_atlas(cell: tuple[int, int]) -> tuple[np.ndarray, list[float]]:
    """Layers ordered by kind, level and variant, and the mean ink of each level."""
    sets = (cfg.CHARS_NOISE, cfg.CHARS_IRIS, cfg.CHARS_WHITE)
    masks = _draw_masks("".join(sorted(set("".join(sets)))), cell)
    density = {ch: float(m.mean()) for ch, m in masks.items()}
    top = max(density.values())

    layers, light = [], np.zeros(cfg.GLYPH_LEVELS)
    for chars in sets:
        for level, step in enumerate(np.linspace(0.0, 1.0, cfg.GLYPH_LEVELS)):
            near = sorted(set(chars), key=lambda c: abs(density[c] - step * top))
            picked = [masks[ch] for ch in near[: cfg.GLYPH_VARIANTS]]
            layers += picked
            light[level] += np.mean(picked) / len(sets)
    return np.round(np.stack(layers) * 255).astype(np.uint8), light.tolist()
