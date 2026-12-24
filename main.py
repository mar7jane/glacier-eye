"""Glacier Eye: a live ASCII eye that follows the cursor."""

import argparse
import ctypes
import math
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# Must be set before importing pygame, or Windows scales the window and blurs it.
os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

import config as cfg
from cold import Cold
from display import Display
from effects import Glitch
from motion import EyeMotion
from pacing import FramePacer, FrameStats
from reflection import Forest
from show import Show

MAX_DT = 0.1  # seconds; avoids a jump after a stall
ROOT = Path(__file__).resolve().parent


def raise_priority():
    high_priority_class = 0x80
    kernel = ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
    kernel.SetPriorityClass(kernel.GetCurrentProcess(), high_priority_class)


def bench_path(t: float) -> tuple[float, float]:
    # Smooth loops, then hard jumps between corners.
    if t % 4.0 > 2.5:
        return (0.05, 0.2) if t % 0.8 < 0.4 else (0.95, 0.8)
    return 0.5 + 0.45 * math.sin(2.3 * t), 0.5 + 0.40 * math.sin(3.7 * t)


class App:
    def __init__(self, seed=None, cursor=None):
        pygame.init()
        self.fullscreen = False
        self.time = 0.0
        self.fixed_cursor = cursor  # window fractions, used by --cursor and --bench
        self.motion = EyeMotion(seed)
        self.glitch = Glitch(seed)
        self.cold = Cold(seed)
        self.forest = Forest(seed)
        self.show = Show()
        self.pacer = FramePacer()
        self.window = Display.open_window()
        self.display = Display(self.window)
        self._resize()

    def _resize(self):
        self.size = self.window.size
        self.display.resize(self.size)
        self._find_monitor()

    def _find_monitor(self):
        self.place = x, y = self.window.position
        w, h = self.size
        self.pacer.follow(x + w // 2, y + h // 2)

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window.set_fullscreen(desktop=True)
        else:
            self.window.set_windowed()
            self.window.size = cfg.WINDOW_SIZE
        pygame.event.pump()
        self._resize()

    def cursor(self) -> tuple[float, float]:
        """Cursor position relative to the eye center, in window heights."""
        w, h = self.size
        if self.fixed_cursor is not None:
            px, py = self.fixed_cursor[0] * w, self.fixed_cursor[1] * h
        else:
            # Desktop coordinates keep the eye tracking outside the window.
            mx, my = pygame.mouse.get_pos(desktop=True)
            wx, wy = self.window.position
            px, py = mx - wx, my - wy
        return (px - w / 2) / h, (py - h / 2) / h

    def handle_events(self) -> bool:
        for event in pygame.event.get():
            if event.type in (pygame.QUIT, pygame.WINDOWCLOSE):
                return False
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.motion.blink()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False
                if event.key == pygame.K_f:
                    self.toggle_fullscreen()
                elif event.key == pygame.K_g:
                    self.glitch.trigger()
                elif event.key == pygame.K_x:
                    self.motion.madness.trigger()
                elif event.key == pygame.K_v:
                    self.start_show()
                elif event.key == pygame.K_s:
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
                    self.screenshot(ROOT / cfg.SCREENSHOT_DIR / f"glacier_eye_{stamp}.png")
        return True

    def start_show(self):
        if self.show.active:
            return
        self.show.start()
        self._fit_shown = False
        self.motion.madness.postpone()
        self.glitch.stop()
        self.cold.shatter = 0.0
        self.cold.puff()
        pygame.mouse.set_visible(False)

    def _step_show(self, dt):
        waiting = self.show.waiting
        self.show.step(dt)
        if waiting and not self.show.waiting:
            self.forest.begin_scene()
        if not self.show.active:
            pygame.mouse.set_visible(True)
            return
        madness = self.motion.madness
        if madness.active:
            return
        if not self._fit_shown:
            self.cold.frost = max(self.cold.frost, self.show.frost)
        self.glitch.stop()
        madness.postpone()
        if self.show.fit_starts and not self._fit_shown:
            self._fit_shown = True
            madness.trigger(cfg.SHOW_FIT[1])

    def screenshot(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        # The back buffer is undefined after a flip, so draw again.
        self.draw()
        pygame.image.save(self.display.grab(), str(path))
        print(f"Saved {path}")

    def draw(self):
        self.display.draw(
            self.pose, self.glitch, self.cold, self.forest, self.show.camera, self.time
        )

    def step(self, dt: float):
        self.time += dt
        if self.show.active:
            self._step_show(dt)
        show = self.show if self.show.active else None
        wake = cfg.IDLE_WAKE_PIXELS / self.size[1]
        self.pose = self.motion.update(self.cursor(), wake, dt, show)
        madness = self.motion.madness
        if madness.frozen:
            self.glitch.stop()
        else:
            self.glitch.update(dt, madness.strength)
        still_for = math.inf if show else self.motion.still_for
        self.cold.update(dt, still_for, madness.active)
        self.forest.update(dt, self.pose.yaw, self.pose.pitch)
        self.draw()
        self.window.flip()

    def run(self, seconds: float | None = None, uncapped: bool = False) -> FrameStats:
        recent = FrameStats(maxlen=60)
        total = FrameStats(maxlen=None if seconds else 1)
        sweep = seconds is not None and self.fixed_cursor is None
        start = last = time.perf_counter()
        frame_time = 0.0
        title_at = start + 1.0
        while self.handle_events():
            if sweep:
                self.fixed_cursor = bench_path(last - start)
            self.step(min(frame_time, MAX_DT))
            if not uncapped:
                self.pacer.wait()
            now = time.perf_counter()
            frame_time, last = now - last, now
            if now - start > 0.5:  # skip warm-up
                recent.add(frame_time)
                total.add(frame_time)
            if now >= title_at:
                title_at = now + 0.5
                self.window.title = f"{cfg.TITLE}  {recent.fps:.0f} FPS"
                if self.window.position != self.place:
                    self._find_monitor()
            if seconds and now - start >= seconds:
                break
        return total

    def simulate(self, seconds: float, glitch: bool = False):
        """Run with a fixed time step so screenshots are reproducible."""
        frames = max(round(seconds * 60), 1)
        for i in range(frames):
            if glitch and i == max(frames - 6, 0):
                self.glitch.trigger()
            pygame.event.pump()
            self.step(1 / 60)


def parse_args():
    p = argparse.ArgumentParser(description="Glacier Eye: an ASCII eye that follows the cursor")
    p.add_argument("--fullscreen", action="store_true", help="start in fullscreen")
    p.add_argument("--bench", type=float, metavar="SEC", help="measure FPS and exit")
    p.add_argument("--uncapped", action="store_true", help="do not wait for the monitor")
    p.add_argument("--shot", type=Path, metavar="PNG", help="save one frame and exit")
    p.add_argument("--at", type=float, default=1.5, metavar="SEC", help="moment captured by --shot")
    p.add_argument(
        "--cursor",
        type=float,
        nargs=2,
        metavar=("X", "Y"),
        help="fixed cursor position, window fractions 0..1",
    )
    p.add_argument("--glitch", action="store_true", help="capture --shot during a glitch")
    return p.parse_args()


def main():
    args = parse_args()
    if cfg.HIGH_PRIORITY and sys.platform == "win32":
        raise_priority()
    app = App(seed=7 if args.shot else None, cursor=args.cursor)
    try:
        if args.fullscreen:
            app.toggle_fullscreen()
        if args.shot:
            app.simulate(args.at, args.glitch)
            app.screenshot(args.shot)
        else:
            stats = app.run(args.bench, args.uncapped)
            if args.bench:
                print(f"{app.size[0]}x{app.size[1]}: {stats.report()}")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
