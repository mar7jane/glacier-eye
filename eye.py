"""Draws the realistic eye: eyeball, skin and lashes."""

import math

import moderngl
import numpy as np

import config as cfg
from cold import Cold
from gpu import Pass, load_program, make_texture, set_uniforms
from motion import EyePose
from panorama import build_forest, load_layers
from reflection import Forest
from textures import build_iris, build_skin, build_veins

LASH_STEPS = 14


def _lash_rows(rng, count, side):
    """Lashes grow in small clumps whose tips lean together."""
    clumps = max(count // 4, 1)
    root = np.linspace(-0.80, 0.96, count) + rng.normal(0.0, 0.006, count)
    clump = np.linspace(-0.80, 0.96, clumps)[np.arange(count) * clumps // count]
    lean = 0.95 * root + 0.12 * root**3 + (clump - root) * 9.0 + rng.normal(0.0, 0.18, count)
    # Longest toward the outer corner, a few short new ones everywhere.
    length = (0.088 + 0.046 * (root + 1) / 2) * rng.uniform(0.62, 1.12, count)
    length *= np.where(rng.random(count) < 0.18, 0.55, 1.0)
    length *= 1.0 - 0.5 * np.abs(root) ** 6
    curl = rng.uniform(0.50, 1.05, count)
    width = rng.uniform(0.0016, 0.0027, count)
    if side > 0:
        # At the outer corner they fan out sideways and get shorter.
        corner = np.clip((root - 0.62) / 0.34, 0.0, 1.0) ** 2
        lean, curl = lean + 0.45 * corner, curl * (1.0 - 0.45 * corner)
        length *= 1.0 - 0.40 * corner
    else:
        length, width, curl = length * 0.40, width * 0.62, rng.uniform(0.55, 0.95, count)
    return np.stack([root, length, lean, curl, width, np.full(count, side)], 1)


class EyeRenderer:
    def __init__(self, ctx):
        self.ctx = ctx
        edge = math.tan(math.asin(cfg.IRIS_RADIUS / cfg.EYEBALL_RADIUS) / 2)
        self.maps = {
            "iris_map": make_texture(ctx, build_iris(), repeat=(True, False)),
            "vein_map": make_texture(ctx, build_veins(edge), repeat=(False, False)),
            "skin_map": make_texture(ctx, build_skin()),
            "field_map": make_texture(ctx, load_layers("field.png"), repeat=(False, False)),
            "forest": make_texture(ctx, build_forest(), repeat=(False, False)),
        }
        self.surface = Pass(ctx, "eye.frag")
        self._build_lashes()

    def _build_lashes(self):
        rng = np.random.default_rng(8)
        rows = np.vstack(
            [_lash_rows(rng, cfg.LASHES_LOWER, -1.0), _lash_rows(rng, cfg.LASHES_UPPER, 1.0)]
        )
        t = np.linspace(0.0, 1.0, LASH_STEPS)
        strip = np.stack([np.repeat(t, 2), np.tile([-1.0, 1.0], LASH_STEPS)], 1)
        self.lash_program = load_program(self.ctx, "lashes.vert", "lashes.frag")
        self.lash_count = len(rows)
        self.lashes = self.ctx.vertex_array(
            self.lash_program,
            [
                (self.ctx.buffer(strip.astype("f4").tobytes()), "2f", "corner"),
                (self.ctx.buffer(rows.astype("f4").tobytes()), "4f 2f/i", "shape", "style"),
            ],
        )

    def render(self, target, pose: EyePose, cold: Cold, forest: Forest, camera, time):
        lids = {"gaze": (pose.yaw, pose.pitch), "blink": pose.blink, "strain": pose.strain}
        lids |= {"squint": pose.squint, "quiver": pose.quiver}
        self.surface.draw(
            target,
            self.maps,
            size=target.size,
            camera=camera,
            pupil=pose.pupil,
            look=forest.look,
            powder=forest.powder,
            beam=forest.beam,
            time=time,
            **lids,
        )

        set_uniforms(
            self.lash_program,
            size=target.size,
            camera=camera,
            frost=cold.frost,
            shatter=cold.shatter,
            **lids,
        )
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
        # Lashes must not change the alpha channel, which marks the open eye.
        target.color_mask = True, True, True, False
        for shadow in (1.0, 0.0):
            set_uniforms(self.lash_program, shadow=shadow)
            self.lashes.render(moderngl.TRIANGLE_STRIP, instances=self.lash_count)
        target.color_mask = True, True, True, True
        self.ctx.disable(moderngl.BLEND)
