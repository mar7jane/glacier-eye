"""Runs all GPU passes: eye, glow, grading, symbols."""

import moderngl
import pygame

import config as cfg
from effects import MAX_TEARS
from eye import EyeRenderer
from glyphs import build_atlas, cell_size
from gpu import Pass, load_program, make_target, make_texture, prefer_fast_gpu, set_uniforms
from textures import build_clouds, build_frost, build_shards


class Display:
    def __init__(self, window):
        self.window = window
        self.ctx = moderngl.create_context(require=330)
        self.eye = EyeRenderer(self.ctx)
        self.clouds = make_texture(self.ctx, build_clouds())
        self.frost = make_texture(self.ctx, build_frost())
        self._build_shards()
        self.blur = Pass(self.ctx, "blur.frag")
        self.grade = Pass(self.ctx, "grade.frag")
        self.cells = Pass(self.ctx, "cells.frag")
        self.present = Pass(self.ctx, "present.frag")
        self.sized = []

    @staticmethod
    def open_window():
        prefer_fast_gpu()
        return pygame.Window(cfg.TITLE, cfg.WINDOW_SIZE, opengl=True)

    def resize(self, size):
        for item in self.sized:
            item.release()
        w, h = self.size = size
        self.ctx.screen.viewport = (0, 0, w, h)
        inner = max(round(w * cfg.RENDER_SCALE), 1), max(round(h * cfg.RENDER_SCALE), 1)
        self.cell = cw, ch = cell_size(h)

        def target(target_size, kind="f2"):
            fbo = make_target(self.ctx, target_size, kind)
            self.sized += [fbo, *fbo.color_attachments]
            return fbo

        self.sized = []
        self.scene = target(inner)
        self.near = [target((w // 4, h // 4)) for _ in range(2)]
        self.far = [target((w // 16, h // 16)) for _ in range(2)]
        self.picture = target(size)
        self.grid = target((-(-w // cw), -(-h // ch)))

        atlas, self.ink_light = build_atlas(self.cell)
        self.symbols = self.ctx.texture_array((cw, ch, len(atlas)), 1, atlas.tobytes(), alignment=1)
        self.symbols.filter = moderngl.NEAREST, moderngl.NEAREST
        self.sized.append(self.symbols)

    def _glow(self, source, targets, threshold, spread):
        first, second = targets
        w, h = first.size
        for target, step in ((first, (spread / w, 0.0)), (second, (0.0, spread / h))):
            self.blur.draw(
                target,
                {"source": source.color_attachments[0]},
                output_size=target.size,
                direction=step,
                threshold=threshold,
            )
            source, threshold = target, 0.0

    def _build_shards(self):
        corners = build_shards()
        self.shard_program = load_program(self.ctx, "shards.vert", "shards.frag")
        layout = (self.ctx.buffer(corners.tobytes()), "2f 2f 3f 1f")
        names = "corner", "center", "weights", "number"
        self.shards = self.ctx.vertex_array(self.shard_program, [(*layout, *names)])

    def _draw_shards(self, cold, camera):
        self.picture.use()
        self.frost.use(0)
        self.scene.color_attachments[0].use(1)
        set_uniforms(
            self.shard_program,
            frost_map=0,
            scene=1,
            size=self.size,
            camera=camera,
            frost=cold.frost,
            shatter=cold.shatter,
        )
        self.ctx.enable(moderngl.BLEND)
        # The alpha channel marks the eye and stays as it is.
        self.ctx.blend_func = (
            moderngl.SRC_ALPHA,
            moderngl.ONE_MINUS_SRC_ALPHA,
            moderngl.ZERO,
            moderngl.ONE,
        )
        self.shards.render(moderngl.TRIANGLES)
        self.ctx.disable(moderngl.BLEND)

    def draw(self, pose, glitch, cold, forest, camera, time):
        """camera is the center of the view in window heights and the zoom."""
        self.eye.render(self.scene, pose, cold, forest, camera, time)
        self._glow(self.scene, self.near, cfg.BLOOM_THRESHOLD, 1.2)
        self._glow(self.near[1], self.far, 0.0, 1.6)
        self.grade.draw(
            self.picture,
            {
                "scene": self.scene.color_attachments[0],
                "glow_near": self.near[1].color_attachments[0],
                "glow_far": self.far[1].color_attachments[0],
                "cloud_map": self.clouds,
                "frost_map": self.frost,
            },
            size=self.size,
            camera=camera,
            time=time,
            frost=cold.frost,
            shatter=cold.shatter,
            steam=cold.steam,
            split=glitch.shift if glitch.power else 0.0,
            power=min(glitch.power, 1.0),
            blocks=(glitch.blocks + [(0.0,) * 4] * 6)[:6],
            block_count=len(glitch.blocks),
        )
        if cold.shatter > 0.0:
            self._draw_shards(cold, camera)
        picture = self.picture.color_attachments[0]
        self.cells.draw(self.grid, {"picture": picture}, size=self.size, cell=self.cell)
        self.present.draw(
            self.ctx.screen,
            {
                "picture": picture,
                "cells": self.grid.color_attachments[0],
                "symbols": self.symbols,
                "glow_near": self.near[1].color_attachments[0],
                "glow_far": self.far[1].color_attachments[0],
            },
            size=self.size,
            camera=camera,
            cell=self.cell,
            time=time,
            gaze=(pose.yaw, pose.pitch),
            ink_light=self.ink_light,
            tears=(glitch.tears + [(0.0,) * 4] * MAX_TEARS)[:MAX_TEARS],
            tear_count=len(glitch.tears),
            swap=glitch.swap,
            swap_seed=glitch.seed,
            gap=max(round(cfg.TEAR_SPLIT * glitch.power * self.size[1]), 2),
        )

    def grab(self) -> pygame.Surface:
        pixels = self.ctx.screen.read((0, 0, *self.size), components=3, alignment=1)
        return pygame.image.frombytes(pixels, self.size, "RGB", True)
