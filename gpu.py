"""Small helpers around ModernGL: context, shaders and render targets."""

import ctypes
import re
import sys
from pathlib import Path

import moderngl
import numpy as np

import config as cfg
import panorama
from textures import VEIN_SPAN

SHADERS = Path(__file__).resolve().parent / "shaders"
LINEAR_COLORS = ("SCLERA", "VEIN_COLOR", "IRIS_BASE", "IRIS_ICE", "IRIS_VEIN")
LINEAR_COLORS += ("SKIN", "SKIN_DARK", "FLESH")
PANORAMA_NAMES = (
    "HORIZON",
    "FIELD_SPAN",
    "FIELD_TOP",
    "FIELD_BOTTOM",
    "FOREST_SPAN",
    "FOREST_TOP",
    "FOREST_BOTTOM",
)
SCREEN_COLORS = ("BACKGROUND", "FROST", "REFLECTION", "NOISE_DARK", "NOISE_LIGHT")


def prefer_fast_gpu():
    """Loading the NVIDIA library makes laptops use the discrete GPU."""
    if sys.platform == "win32":
        try:
            ctypes.WinDLL("nvapi64.dll")
        except OSError:
            pass  # no NVIDIA card


def _constant(name, value) -> str:
    if isinstance(value, int):
        return f"const int {name} = {value};"
    if isinstance(value, float):
        return f"const float {name} = {value!r};"
    numbers = ", ".join(repr(float(v)) for v in value)
    return f"const vec{len(value)} {name} = vec{len(value)}({numbers});"


def _constants() -> str:
    """Numeric settings from config.py become shader constants."""
    lines = [_constant("VEIN_SPAN", VEIN_SPAN)]
    for name in PANORAMA_NAMES:
        lines.append(_constant(name, getattr(panorama, name)))
    for name, value in vars(cfg).items():
        if name in LINEAR_COLORS:
            lines.append(_constant(name, [(c / 255) ** 2.2 for c in value]))
        elif name in SCREEN_COLORS:
            lines.append(_constant(name, [c / 255 for c in value]))
        elif name.isupper() and type(value) in (int, float):
            lines.append(_constant(name, value))
    lines.append(_constant("CLOUD_SPEED", cfg.CLOUD_SPEED))
    return "\n".join(lines)


def load_program(ctx, vertex: str, fragment: str) -> moderngl.Program:
    header = "#version 330\n" + _constants() + "\n"

    def source(name):
        text = (SHADERS / name).read_text(encoding="utf-8")
        include = r"^#include (\S+)$"
        text = re.sub(include, lambda m: (SHADERS / m[1]).read_text("utf-8"), text, flags=re.M)
        return header + text

    return ctx.program(vertex_shader=source(vertex), fragment_shader=source(fragment))


def set_uniforms(program, **values):
    for name, value in values.items():
        if name in program:  # unused uniforms are removed by the driver
            program[name].value = value


class Pass:
    """Draws a full-screen shader into a target."""

    def __init__(self, ctx, fragment: str):
        self.program = load_program(ctx, "quad.vert", fragment)
        self._quad = ctx.vertex_array(self.program, [])

    def draw(self, target, textures=(), **uniforms):
        target.use()
        for unit, (name, texture) in enumerate(dict(textures).items()):
            texture.use(unit)
            uniforms[name] = unit
        set_uniforms(self.program, **uniforms)
        self._quad.render(moderngl.TRIANGLES, vertices=3)


def make_target(ctx, size, kind="f2"):
    texture = ctx.texture(size, 4, dtype=kind)
    texture.repeat_x = texture.repeat_y = False
    return ctx.framebuffer([texture])


def make_texture(ctx, pixels: np.ndarray, repeat=(True, True)):
    """Upload an image with mipmaps."""
    h, w = pixels.shape[:2]
    kind = "f2" if pixels.dtype == np.float16 else "f1"
    texture = ctx.texture((w, h), pixels.shape[2], pixels.tobytes(), alignment=1, dtype=kind)
    texture.build_mipmaps()
    texture.filter = moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR
    texture.anisotropy = 8.0
    texture.repeat_x, texture.repeat_y = repeat
    return texture
