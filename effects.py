"""Glitch timing and its random patterns."""

import math
import random

import config as cfg

MAX_TEARS = 12  # the same in present.frag


class Glitch:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.left = 0.0
        self.length = 1.0
        self.wait = self.rng.uniform(*cfg.GLITCH_INTERVAL)
        self.reroll_in = 0.0
        self.power = 0.0
        self.shift = 0.0
        self.swap = 0.0  # share of replaced symbols
        self.seed = 0.0
        self.tears = []
        self.blocks = []

    def trigger(self):
        self.length = self.left = self.rng.uniform(*cfg.GLITCH_LENGTH)
        self.reroll_in = 0.0

    def stop(self):
        self.left = self.power = self.swap = 0.0
        self.tears, self.blocks = [], []
        self.wait = self.rng.uniform(*cfg.GLITCH_INTERVAL)

    def update(self, dt, madness=0.0):
        """madness is the strength of the fit, 0..1. It keeps the glitch going."""
        if madness > 0.0:
            self.left = self.length = 1.0
        elif self.left <= 0.0:
            self.wait -= dt
            if self.wait > 0.0:
                return
            self.trigger()

        self.left -= dt
        if self.left <= 0.0:
            self.stop()
            return
        # Hold each pattern for a few frames, otherwise it reads as noise.
        self.reroll_in -= dt
        if self.reroll_in <= 0.0:
            self.reroll_in = cfg.GLITCH_STEP
            self._reroll(madness)

    def _reroll(self, madness):
        rng = self.rng
        if madness > 0.0:
            self.power = madness * rng.uniform(0.45, 1.0) * cfg.MADNESS_GLITCH
        else:
            self.power = math.sqrt(self.left / self.length) * rng.uniform(0.45, 1.0)
        # A fit begins and ends with fewer torn bands.
        amount = madness if madness > 0.0 else 1.0
        self.swap = madness * rng.uniform(0.4, 1.0) * cfg.MADNESS_SWAP
        self.seed = rng.uniform(0.0, 100.0)
        self.shift = rng.choice((-1, 1)) * rng.uniform(0.5, 1.0) * cfg.GLITCH_SPLIT * self.power
        self.tears = [self._tear() for _ in range(round(amount * rng.randint(7, MAX_TEARS)))]
        self.blocks = [
            (rng.random(), rng.random(), rng.uniform(0.05, 0.30), rng.uniform(0.01, 0.04))
            for _ in range(round(amount * rng.randint(2, 6)))
        ]

    def _tear(self):
        """(top, height, offset, stretch), the first three in screen heights."""
        rng = self.rng
        thin, tall = cfg.TEAR_HEIGHT
        height = thin + (tall - thin) * rng.random() ** 2.4  # mostly thin
        # Some bands get random symbols, stretched this many times.
        stretch = rng.randint(2, 5) if rng.random() < cfg.TEAR_SCRAMBLE else 0
        if stretch:
            height = max(height, 2.0 / cfg.GRID_ROWS)  # room for a whole symbol
        # Tall bands move less, so the iris stays recognizable.
        reach = cfg.TEAR_SHIFT * self.power * min(1.0, math.sqrt(0.02 / height))
        return rng.random(), height, rng.uniform(-reach, reach), stretch
