"""What the eye does on its own: calm wandering and rare fits of madness.

Gaze directions are fractions of the largest turn, y points down.
"""

import math

import config as cfg

VIEWER = (0.0, 0.0)


def smoothstep(lo: float, hi: float, x: float) -> float:
    t = min(max((x - lo) / (hi - lo), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def random_direction(rng, reach, away_from, distance):
    """A random direction that is not too close to the previous one."""
    while True:
        angle, r = rng.uniform(0.0, math.tau), reach * math.sqrt(rng.random())
        point = r * math.cos(angle), r * math.sin(angle)
        if math.dist(point, away_from) >= distance * reach:
            return point


class Wander:
    """Looks around as if searching, lingers on the left, stares at the viewer."""

    def __init__(self, rng):
        self._rng = rng
        self.start()

    def start(self):
        self.target = VIEWER
        self.staring = False
        self._left = 0.0

    def step(self, dt: float):
        self._left -= dt
        if self._left > 0.0:
            return
        rng = self._rng
        self.staring = not self.staring and rng.random() < cfg.STARE_CHANCE
        if self.staring:
            self.target = VIEWER
            self._left = rng.uniform(*cfg.STARE_TIME)
        elif self.target[0] > -0.5 and rng.random() < cfg.LEFT_CHANCE:
            self.target = -rng.uniform(*cfg.LEFT_REACH), rng.uniform(-0.15, 0.15)
            self._left = cfg.WANDER_TRAVEL + rng.uniform(*cfg.LEFT_TIME)
        else:
            self.target = random_direction(rng, cfg.WANDER_REACH, self.target, 0.5)
            self._left = cfg.WANDER_TRAVEL + rng.uniform(*cfg.WANDER_PAUSE)


class Madness:
    """A rare fit: darting gaze, jumping pupil, twitching lid. Then a frozen stare."""

    def __init__(self, rng):
        self._rng = rng
        self._wait = rng.uniform(*cfg.MADNESS_INTERVAL)
        self._time = None  # seconds since the fit started
        self._length = 0.0
        self.strength = 0.0  # rises, then fades out
        self.grip = 0.0  # rises and holds until the eye is released

    @property
    def active(self) -> bool:
        return self._time is not None

    @property
    def frozen(self) -> bool:
        return self.active and self._time >= self._length

    def postpone(self):
        self._time = None
        self.strength = self.grip = 0.0
        self._wait = self._rng.uniform(*cfg.MADNESS_INTERVAL)

    def trigger(self, length: float | None = None):
        if self.active:
            return
        self._time = 0.0
        self._length = length or self._rng.uniform(*cfg.MADNESS_LENGTH)
        self._dart_in = self._pupil_in = 0.0
        self._blink_in = cfg.MADNESS_RISE
        self.target = VIEWER
        self.pupil = cfg.MADNESS_PUPIL[0]

    def step(self, dt: float):
        if not self.active:
            self._wait -= dt
            if self._wait > 0.0:
                return
            self.trigger()
        self._time += dt
        if self._time >= self._length + cfg.MADNESS_FREEZE:
            self.postpone()
            return
        left = self._length - self._time
        self.grip = smoothstep(0.0, cfg.MADNESS_RISE, self._time)
        self.strength = self.grip * smoothstep(0.0, cfg.MADNESS_FALL, left)
        if self.frozen:
            self.target = VIEWER
            return
        self._dart_in -= dt
        if self._dart_in <= 0.0:
            self._dart_in = self._rng.uniform(*cfg.MADNESS_DART)
            self.target = random_direction(self._rng, cfg.MADNESS_REACH, self.target, 0.8)
        self._pupil_in -= dt
        if self._pupil_in <= 0.0:
            self._pupil_in = self._rng.uniform(*cfg.MADNESS_PUPIL_STEP)
            narrow, wide = cfg.MADNESS_PUPIL
            self.pupil = wide if self.pupil == narrow else narrow

    def tension(self) -> float:
        """Strain of the face: grows until the end of the fit, then lets go."""
        if not self.active:
            return 0.0
        if self.frozen:
            relax = min(cfg.FACE_RELAX, cfg.MADNESS_FREEZE)
            return 1.0 - smoothstep(0.0, relax, self._time - self._length)
        return self.grip * (0.7 + 0.3 * self._time / self._length)

    def wants_blink(self, dt: float) -> bool:
        """Several blinks in a row, but the eye must be open for the final stare."""
        if not self.active or self._length - self._time < cfg.MADNESS_FALL:
            return False
        self._blink_in -= dt
        if self._blink_in > 0.0:
            return False
        self._blink_in = self._rng.uniform(*cfg.MADNESS_BLINK)
        return True

    def twitch(self) -> float:
        """How far the trembling lid drops, 0..1."""
        if not self.active:
            return 0.0
        t = self._time * math.tau * cfg.MADNESS_TWITCH_HZ
        return cfg.MADNESS_TWITCH * self.strength * max(math.sin(t) * math.sin(0.37 * t + 1.0), 0.0)


class Face:
    """Muscles around the eye during a fit."""

    def __init__(self, rng):
        self._rng = rng
        self._spasm_in = 0.0
        self._spasm = 0.0
        self._time = 0.0
        self.strain = 0.0
        self.squint = 0.0  # where the lids are pulled: -1 wide open, 1 clenched
        self.quiver = 0.0  # tremble of the lower lid, window heights

    def step(self, fit: Madness, dt: float):
        self.strain = fit.tension()
        if not fit.active:
            self.squint = self.quiver = self._spasm_in = 0.0
            return
        if fit.frozen:
            self.squint = -cfg.FACE_STARE_WIDE
        else:
            self._spasm_in -= dt
            if self._spasm_in <= 0.0:
                self._spasm_in = self._rng.uniform(*cfg.FACE_SPASM)
                pull = self._rng.uniform(0.6, 1.0)
                self._spasm = pull if self._spasm < 0.0 else -pull
            self.squint = self._spasm * self.strain
        self._time += dt
        t = self._time * math.tau * cfg.FACE_QUIVER_HZ
        wave = 0.6 * math.sin(t) + 0.4 * math.sin(1.57 * t + 1.0)
        self.quiver = cfg.FACE_QUIVER * self.strain * wave
