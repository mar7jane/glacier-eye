"""A ten second scene for recording: the eye opens, looks around, freezes and breaks."""

import config as cfg
from behavior import smoothstep


def _between(keys, t):
    """Value of a (time, value) timeline with smooth transitions."""
    for (start, a), (end, b) in zip(keys, keys[1:]):
        if t < end:
            return a + (b - a) * smoothstep(start, end, t)
    return keys[-1][1]


class Show:
    def __init__(self):
        self._time = None  # 0 when the recording should start

    @property
    def active(self) -> bool:
        return self._time is not None

    @property
    def waiting(self) -> bool:
        """The lid is closing, the first frame is ahead."""
        return self.active and self._time < 0.0

    @property
    def fit_starts(self) -> bool:
        return self.active and self._time >= cfg.SHOW_FIT[0]

    def start(self):
        if not self.active:
            self._time = -cfg.SHOW_LEAD

    def step(self, dt: float):
        if self.active:
            self._time += dt
            if self._time > cfg.SHOW_LENGTH + cfg.SHOW_TAIL:
                self._time = None

    @property
    def gaze(self) -> tuple[float, float]:
        """Shares of the largest turn."""
        past = [target for start, target in cfg.SHOW_GAZE if self._time >= start]
        return past[-1] if past else (0.0, 0.0)

    @property
    def lid(self) -> float:
        """Closed before the first frame and on the last one, so the video loops."""
        t, end = self._time, cfg.SHOW_LENGTH
        opening = smoothstep(*cfg.SHOW_OPEN, t)
        closed = smoothstep(-cfg.SHOW_LEAD, -cfg.SHOW_LEAD + 0.3, t) * (1.0 - opening)
        closed += smoothstep(end - 0.25, end - 0.03, t)
        blink = cfg.SHOW_BLINK
        closed += smoothstep(blink, blink + 0.12, t) - smoothstep(blink + 0.16, blink + 0.50, t)
        return closed - smoothstep(end, end + cfg.SHOW_TAIL, t)

    @property
    def pupil(self) -> float:
        return _between(cfg.SHOW_PUPIL, self._time)

    @property
    def frost(self) -> float:
        """The least frost on the glass. It thickens behind the closed lid."""
        return cfg.SHOW_FROST * smoothstep(-cfg.SHOW_LEAD, 0.0, self._time)

    @property
    def camera(self) -> tuple[float, float, float]:
        """Center and zoom."""
        if not self.active:
            return 0.0, 0.0, 1.0
        x, y, zoom = (
            _between([(start, key[i]) for start, key in cfg.SHOW_CAMERA], self._time)
            for i in range(3)
        )
        return x, y, zoom
