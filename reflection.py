"""The winter forest in the pupil: where the eye looks and what happens between the trees."""

import math
import random

import config as cfg
from panorama import fir_places


def view_center(yaw: float, pitch: float) -> tuple[float, float]:
    """Middle of the view in the field, in pupil radii. It follows the gaze."""
    x = yaw / math.radians(cfg.GAZE_MAX_DEG[0])
    y = pitch / math.radians(cfg.GAZE_MAX_DEG[1])
    return x * cfg.REFLECTION_PAN[0], y * cfg.REFLECTION_PAN[1]


class Forest:
    """Snow slides off a fir that the eye can see, a moonbeam wanders between the trunks."""

    def __init__(self, seed=None):
        self._random = random.Random(seed)
        self._firs = fir_places()
        self._fir = self._firs[0]
        self._clock = 0.0
        self._wait = self._random.uniform(*cfg.POWDER_INTERVAL)
        self._age = 1.0  # of the falling snow, 1 when it is gone
        self.look = 0.0, 0.0

    def update(self, dt: float, yaw: float, pitch: float):
        self.look = view_center(yaw, pitch)
        self._clock += dt
        self._age = min(self._age + dt / cfg.POWDER_TIME, 1.0)
        self._wait -= dt
        if self._wait <= 0.0:
            self.drop_snow()

    def drop_snow(self):
        """Nothing happens while there is no fir in the middle of the view."""
        x, y = self.look
        seen = [fir for fir in self._firs if abs(fir[0] - x) < 0.7 and abs(y) < 0.5]
        if seen and self._age >= 1.0:
            self._fir = max(seen, key=lambda fir: fir[2] - fir[1])
            self._age = 0.0
            self._wait = self._random.uniform(*cfg.POWDER_INTERVAL)

    def begin_scene(self):
        """The same moonlight in every video. Call it behind the closed lid."""
        self._clock = cfg.SHOW_BEAM
        self._age = 1.0
        self._wait = cfg.SHOW_POWDER

    @property
    def powder(self) -> tuple[float, float, float, float]:
        """Place of the fir, its top and foot, age of the falling snow."""
        return *self._fir, self._age

    @property
    def beam(self) -> tuple[float, float]:
        """Place and strength of the moonbeam. Clouds cover it from time to time."""
        turn = math.tau * self._clock / cfg.BEAM_PERIOD
        clouds = 0.5 + 0.5 * math.sin(2.7 * turn)
        return cfg.BEAM_REACH * math.sin(turn), clouds * clouds * (3.0 - 2.0 * clouds)
