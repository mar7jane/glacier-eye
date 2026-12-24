"""Frost that grows while the mouse is still, and rare puffs of steam."""

import math
import random

import config as cfg


class Cold:
    def __init__(self, seed=None):
        self._rng = random.Random(seed)
        self._speed = 0.0
        self._steam_in = self._rng.uniform(*cfg.STEAM_INTERVAL)
        self._steam_length = 1.0
        self.frost = cfg.FROST_RIM  # 0 none, 1 has reached the eye
        self.shatter = 0.0  # seconds since the frost cracked, 0 while it is whole
        self.steam = 0.0

    def puff(self):
        """Let the steam rise right now."""
        self._steam_in = 0.0

    def update(self, dt: float, still_for: float, fit: bool):
        """still_for is the time without mouse movement, fit is a fit of madness."""
        self._step_steam(dt)
        if fit:
            self.shatter += dt
            return
        if self.shatter > 0.0:
            # Everything has fallen off by now.
            self.shatter = self.frost = self._speed = 0.0
        self._step_frost(dt, still_for)

    def _step_frost(self, dt, still_for):
        if still_for >= cfg.FROST_DELAY:
            goal, speed = 1.0, (1.0 - cfg.FROST_RIM) / cfg.FROST_GROW
        else:
            goal = cfg.FROST_RIM
            speed = -1.0 / cfg.FROST_MELT if self.frost > goal else goal / cfg.FROST_RETURN
        self._speed += (speed - self._speed) * (1.0 - math.exp(-5.0 * dt))
        moved = self.frost + self._speed * dt
        # Stop at the goal instead of passing it.
        passed = (moved - goal) * (self.frost - goal) <= 0.0
        self.frost = goal if passed else min(max(moved, 0.0), 1.0)

    def _step_steam(self, dt):
        self._steam_in -= dt
        if self._steam_in > 0.0:
            return
        if self.steam == 0.0:
            self._steam_length = self._rng.uniform(*cfg.STEAM_LENGTH)
        t = -self._steam_in / self._steam_length
        if t >= 1.0:
            self.steam = 0.0
            self._steam_in = self._rng.uniform(*cfg.STEAM_INTERVAL)
        else:
            self.steam = max(math.sin(math.pi * t) ** 2, 1e-4)
