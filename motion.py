"""Eye motion: gaze, blinking and pupil size.

Angles are in radians, y points down.
"""

import math
import random
from dataclasses import dataclass

import config as cfg
from behavior import Face, Madness, Wander, smoothstep


class Spring:
    """Closed-form damped spring, independent of frame rate."""

    def __init__(self, hz: float, damping: float, value: float = 0.0):
        if not 0.0 < damping < 1.0:
            raise ValueError("damping must be between 0 and 1")
        self.hz = hz  # may change on the move
        self._damping = damping
        self.value = value
        self.velocity = 0.0

    def step(self, target: float, dt: float) -> float:
        offset = self.value - target
        omega = 2.0 * math.pi * self.hz
        a, w = self._damping * omega, omega * math.sqrt(1.0 - self._damping**2)
        k = (self.velocity + a * offset) / w
        fade = math.exp(-a * dt)
        c, s = math.cos(w * dt), math.sin(w * dt)
        moved = fade * (offset * c + k * s)
        self.velocity = -a * moved + fade * w * (k * c - offset * s)
        self.value = target + moved
        return self.value


@dataclass(frozen=True)
class EyePose:
    yaw: float  # right
    pitch: float  # down
    pupil: float  # in iris radii
    blink: float = 0.0  # 0 open, 1 closed
    strain: float = 0.0  # tension of the face, 0..1
    squint: float = 0.0  # -1 wide open, 1 clenched
    quiver: float = 0.0  # shift of the lower lid, window heights


def look_at(x: float, y: float) -> tuple[float, float]:
    """Gaze angles toward a screen point given in window heights from the eye."""
    dist = math.hypot(x, y)
    if dist < 1e-9:
        return 0.0, 0.0
    angle = math.atan(dist / cfg.GAZE_DEPTH)
    yaw, pitch = x / dist * angle, y / dist * angle
    # The vertical limit is tighter, otherwise the lid cuts off the pupil.
    lim_x, lim_y = map(math.radians, cfg.GAZE_MAX_DEG)
    load = math.hypot(yaw / lim_x, pitch / lim_y)
    soft = math.tanh(load) / load
    return yaw * soft, pitch * soft


class Blink:
    """Rare blinks, slow ones while the eye is calm."""

    def __init__(self, rng: random.Random):
        self._rng = rng
        self._phase = None  # seconds since the blink started
        self._stretch = 1.0
        self.postpone()

    def postpone(self):
        self._next = self._rng.uniform(*cfg.BLINK_INTERVAL)

    def trigger(self, stretch: float = 1.0):
        if self._phase is None:
            self._phase = 0.0
            self._stretch = stretch

    def step(self, dt: float, calm: bool = False) -> float:
        if self._phase is None:
            self._next -= dt
            if self._next > 0.0:
                return 0.0
            self.trigger(cfg.BLINK_CALM_STRETCH if calm else 1.0)
        self._phase += dt / self._stretch
        opening = self._phase - cfg.BLINK_CLOSE - cfg.BLINK_HOLD
        if opening >= cfg.BLINK_OPEN:
            self._phase = None
            self.postpone()
            return 0.0
        closed = smoothstep(0.0, cfg.BLINK_CLOSE, self._phase)
        return closed - smoothstep(0.0, cfg.BLINK_OPEN, opening)


def mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def turn_toward(direction: tuple[float, float]) -> tuple[float, float]:
    lim_x, lim_y = map(math.radians, cfg.GAZE_MAX_DEG)
    return direction[0] * lim_x, direction[1] * lim_y


class EyeMotion:
    def __init__(self, seed: int | None = None):
        rng = random.Random(seed)
        self._yaw = Spring(cfg.SPRING_HZ, cfg.SPRING_DAMPING)
        self._pitch = Spring(cfg.SPRING_HZ, cfg.SPRING_DAMPING)
        self._pupil = Spring(cfg.PUPIL_HZ, cfg.PUPIL_DAMPING, cfg.PUPIL_MIN)
        self._blink = Blink(rng)
        self._wander = Wander(rng)
        self.madness = Madness(rng)
        self._face = Face(random.Random(seed))
        self._lids = Spring(cfg.FACE_RELEASE_HZ, cfg.SPRING_DAMPING)
        self.still_for = 0.0  # seconds without mouse movement
        self._last_cursor = None
        self._calm = False
        self._wake_in = None  # seconds until the calm eye reacts to the mouse

    def blink(self):
        self._blink.trigger()

    def update(self, cursor: tuple[float, float], wake: float, dt: float, show=None) -> EyePose:
        """wake is the smallest cursor shift that counts as movement. A show replaces the cursor."""
        self._track_calm(cursor, wake, dt)
        self.madness.step(dt)
        yaw, pitch = self._step_gaze(cursor, dt, show)
        pupil = self._step_pupil(cursor, dt, show)
        closed = self._step_lid(dt)
        if show:
            self._blink.postpone()
            closed = max(closed, show.lid)
        dip = math.radians(cfg.BLINK_DIP_DEG) * closed
        self._face.step(self.madness, dt)
        self._lids.hz = cfg.FACE_HZ if self.madness.active else cfg.FACE_RELEASE_HZ
        squint = self._lids.step(self._face.squint, dt)
        return EyePose(
            yaw, pitch + dip, pupil, closed, self._face.strain, squint, self._face.quiver
        )

    def _track_calm(self, cursor, wake, dt):
        last = self._last_cursor
        moved = last is None or math.dist(cursor, last) > wake
        if moved:
            self._last_cursor = cursor
            self.still_for = 0.0
        else:
            self.still_for += dt

        if not self._calm:
            if self.still_for >= cfg.CALM_DELAY:
                self._calm = True
                self._wander.start()
            return
        # The calm eye notices the mouse a moment later.
        if moved and self._wake_in is None:
            self._wake_in = cfg.WAKE_DELAY
        if self._wake_in is not None:
            self._wake_in -= dt
            if self._wake_in <= 0.0:
                self._calm, self._wake_in = False, None
        elif not self.madness.active:
            self._wander.step(dt)

    def _step_gaze(self, cursor, dt, show):
        if show:
            (yaw, pitch), hz = turn_toward(show.gaze), cfg.SHOW_GAZE_HZ
        elif self._calm:
            (yaw, pitch), hz = turn_toward(self._wander.target), cfg.WANDER_HZ
        else:
            (yaw, pitch), hz = look_at(*cursor), cfg.SPRING_HZ

        fit = self.madness
        if fit.active:
            # The fit takes over gradually, closes in on the viewer and stops there.
            wild_yaw, wild_pitch = turn_toward(fit.target)
            yaw = mix(yaw, wild_yaw * fit.strength, fit.grip)
            pitch = mix(pitch, wild_pitch * fit.strength, fit.grip)
            hz = mix(hz, cfg.MADNESS_HZ, fit.grip)
        self._yaw.hz = self._pitch.hz = hz
        return self._yaw.step(yaw, dt), self._pitch.step(pitch, dt)

    def _step_pupil(self, cursor, dt, show):
        near = 1.0 - smoothstep(cfg.PUPIL_NEAR, cfg.PUPIL_FAR, math.hypot(*cursor))
        target, hz = mix(cfg.PUPIL_MIN, cfg.PUPIL_MAX, near), cfg.PUPIL_HZ
        if self._calm and self._wander.staring:
            target, hz = cfg.STARE_PUPIL, cfg.STARE_PUPIL_HZ
        if show:
            target, hz = show.pupil, 1.0
        if self.madness.active:
            target = mix(target, self.madness.pupil, self.madness.strength)
            # Slowing down too early would let a fast pupil fly past its limits.
            hz = mix(hz, cfg.MADNESS_PUPIL_HZ, self.madness.grip)
        self._pupil.hz = hz
        return self._pupil.step(target, dt)

    def _step_lid(self, dt):
        if self.madness.active:
            self._blink.postpone()
        if self.madness.wants_blink(dt):
            self._blink.trigger(cfg.MADNESS_BLINK_STRETCH)
        closed = self._blink.step(dt, self._calm)
        return mix(closed, 1.0, self.madness.twitch())
