"""Renders the winter forest for the reflection into assets. Run it after changing the forest:

python bake.py
"""

from pathlib import Path

import moderngl
import numpy as np

from panorama import (
    EYE_HEIGHT,
    FIELD_BOTTOM,
    FIELD_SPAN,
    FIELD_TOP,
    HORIZON,
    MAX_TREES,
    plant_trees,
    save_layers,
)

ROOT = Path(__file__).resolve().parent
SCALE = 400  # pixels per unit of the field
TILE = 96  # small tiles keep the driver from giving up on a long frame
MOON = (-0.45, 0.42, 0.79)  # ahead and to the left, so shadows reach for the viewer


def bake_field(scale: float = SCALE) -> np.ndarray:
    """Channels: light, coverage by the trees, mist."""
    ctx = moderngl.create_standalone_context()
    vertex = "#version 330\nin vec2 at; void main() { gl_Position = vec4(at, 0.0, 1.0); }"
    fragment = (ROOT / "shaders" / "bake.frag").read_text(encoding="utf-8")
    program = ctx.program(vertex_shader=vertex, fragment_shader=fragment)
    corners = ctx.buffer(np.array([-1, -1, 3, -1, -1, 3], "f4").tobytes())
    triangle = ctx.vertex_array(program, [(corners, "2f", "at")])

    width, height = 2.0 * FIELD_SPAN, FIELD_BOTTOM - FIELD_TOP
    size = round(width * scale), round(height * scale)
    trees = plant_trees()
    table = np.zeros((MAX_TREES, 4), "f4")
    table[: len(trees)] = trees
    program["trees"].write(table.tobytes())
    program["tree_count"] = len(trees)
    program["size"] = size
    program["window"] = -FIELD_SPAN, FIELD_TOP - HORIZON, width, height
    program["eye_height"] = EYE_HEIGHT
    program["moon"] = tuple(np.array(MOON) / np.linalg.norm(MOON))

    target = ctx.framebuffer([ctx.texture(size, 4, dtype="f4")])
    target.use()
    for x in range(0, size[0], TILE):
        for y in range(0, size[1], TILE):
            target.scissor = x, y, TILE, TILE
            triangle.render()
            ctx.finish()
    picture = np.frombuffer(target.read(components=4, dtype="f4"), "f4")
    return picture.reshape(size[1], size[0], 4)[..., :3]


if __name__ == "__main__":
    save_layers("field.png", bake_field())
