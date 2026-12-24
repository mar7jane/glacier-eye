"""Iris, vein, skin, cloud and frost textures, drawn once at startup."""

import heapq
import math

import cv2
import numpy as np

VEIN_SPAN = 1.25  # the vein map covers -1.25 to 1.25 in both directions


def ramp(x, lo, hi):
    """Smoothstep for arrays."""
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def fbm(rng, size, slope, lowest=1.0, stretch=(1.0, 1.0)) -> np.ndarray:
    """Seamless noise with zero mean and unit deviation."""
    fy = np.fft.fftfreq(size)[:, None] * size * stretch[1]
    fx = np.fft.rfftfreq(size)[None, :] * size * stretch[0]
    f = np.hypot(fx, fy)
    f[0, 0] = 1.0
    spectrum = f**-slope * (f >= lowest) * np.exp(2j * np.pi * rng.random(f.shape))
    spectrum[0, 0] = 0.0
    noise = np.fft.irfft2(spectrum, s=(size, size))
    return (noise / noise.std()).astype(np.float32)


def _ring_noise(rng, shape, cells_r, cells_a):
    """Smooth 0..1 noise that wraps around the iris."""
    rows, cols = shape
    grid = rng.random((cells_r, cells_a), np.float32)
    pad = 4
    grid = np.hstack([grid[:, -pad:], grid, grid[:, :pad]])
    extra = round(cols * pad / cells_a)
    big = cv2.resize(grid, (cols + 2 * extra, rows), interpolation=cv2.INTER_CUBIC)
    return np.clip(big[:, extra : extra + cols], 0.0, 1.0)


def _fibers(rng, shape, count, start, end, wander, width, level):
    """Wavy fibers drawn over each other, so upper ones hide lower ones."""
    rows, cols = shape
    canvas = np.zeros((rows, cols * 3), np.uint8)
    steps = 24
    for _ in range(count):
        t = np.linspace(rng.uniform(*start), rng.uniform(*end), steps)
        path = np.cumsum(np.cumsum(rng.normal(0.0, wander, steps)) * 0.35)
        path -= np.linspace(0.0, path[-1], steps) * rng.uniform(0.5, 1.0)
        a = cols + rng.uniform(0, cols) + path * cols
        points = np.round(np.stack([a, t * rows], 1) * 16).astype(np.int32)
        thick = int(rng.integers(width[0], width[1] + 1))
        shade = rng.uniform(*level)
        # A dark edge separates the fiber from its neighbors.
        cv2.polylines(canvas, [points], False, int(shade * 0.35), thick + 3, cv2.LINE_AA, 4)
        cv2.polylines(canvas, [points], False, int(shade), thick, cv2.LINE_AA, 4)
    parts = [canvas[:, i * cols : (i + 1) * cols] for i in range(3)]
    return np.maximum.reduce(parts).astype(np.float32) / 255.0


def build_iris(seed: int = 11) -> np.ndarray:
    """Polar iris map: columns are angles, rows go from pupil to rim.

    Channels: fiber height, brightness, share of the light tint.
    """
    rng = np.random.default_rng(seed)
    shape = (768, 4096)
    t = np.linspace(0.0, 1.0, shape[0], dtype=np.float32)[:, None]

    deep = _fibers(rng, shape, 1500, (-0.1, 0.6), (0.6, 1.2), 0.00035, (2, 5), (70, 170))
    upper = _fibers(rng, shape, 620, (0.10, 0.45), (0.45, 1.1), 0.00045, (3, 8), (90, 255))
    inner = _fibers(rng, shape, 760, (-0.05, 0.02), (0.14, 0.32), 0.00030, (2, 5), (110, 255))
    upper *= 1.0 - 0.45 * ramp(t, 0.60, 1.0)

    broad = _ring_noise(rng, shape, 3, 22)
    medium = _ring_noise(rng, shape, 5, 70)

    # Collarette: a raised uneven ring between the inner and outer zones.
    edge = 0.25 + 0.10 * (_ring_noise(rng, shape, 1, 38) - 0.5)
    collar = np.exp(-(((t - edge) / 0.035) ** 2)) * (0.4 + 0.8 * medium)
    inner *= 1.0 - ramp(t, edge - 0.02, edge + 0.05)

    # Crypts: soft pits between the fibers.
    crypts = ramp(_ring_noise(rng, shape, 6, 54), 0.70, 1.0)
    crypts *= ramp(t, 0.24, 0.34) * (1.0 - ramp(t, 0.60, 0.80))

    height = np.maximum(0.55 * deep, 0.9 * upper * (1.0 - 0.5 * crypts))
    height = np.maximum(height, 0.8 * inner) + 0.30 * collar - 0.22 * crypts
    # Contraction furrows near the rim.
    furrow = np.sin((t * 34 + 5.0 * _ring_noise(rng, shape, 2, 9)) * 1.0)
    height += 0.05 * furrow * ramp(t, 0.5, 0.7) * (1.0 - ramp(t, 0.88, 0.98))

    light = 0.40 + 0.46 * height + 0.34 * (broad - 0.5) + 0.20 * (medium - 0.5)
    light *= 1.0 - 0.40 * crypts
    tint = np.clip(0.95 * upper + 0.7 * inner + 0.5 * collar - 0.3 * crypts, 0, 1)
    tint *= 0.45 + 0.75 * broad
    height = cv2.GaussianBlur(height, (0, 0), 1.0)
    return np.dstack([height, np.clip(light, 0.02, 1.4), np.clip(tint, 0, 1)]).astype(np.float16)


def build_veins(iris_edge: float, seed: int = 5) -> np.ndarray:
    """Vein map in stereographic projection. Channels: sharp and soft veins."""
    rng = np.random.default_rng(seed)
    size = 4096
    near, deep = np.zeros((size, size), np.uint8), np.zeros((size, size), np.uint8)
    to_px = size / (2 * VEIN_SPAN)

    def grow(canvas, angle, radius, stop, width, level, heading, depth):
        sway, phase = rng.uniform(0.25, 0.65), rng.uniform(0, math.tau)
        pitch = rng.uniform(22, 60)
        turn = heading
        while radius > stop and width > 0.45:
            x0, y0 = math.cos(angle) * radius, math.sin(angle) * radius
            turn = 0.93 * turn + rng.normal(0.0, 0.13)
            course = turn + sway * math.sin(pitch * radius + phase)
            step = 0.007
            angle += math.sin(course) * step / max(radius, 0.15)
            radius -= step * math.cos(course)
            x1, y1 = math.cos(angle) * radius, math.sin(angle) * radius
            ends = [
                (int((x * to_px + size / 2) * 16), int((y * to_px + size / 2) * 16))
                for x, y in ((x0, y0), (x1, y1))
            ]
            shade = int(level * min(width, 1.0))
            cv2.line(canvas, *ends, shade, max(round(width), 1), cv2.LINE_AA, 4)
            width *= 0.990
            if depth < 4 and rng.random() < 0.050:
                side = rng.choice((-1, 1)) * rng.uniform(0.5, 1.2)
                end = radius - (radius - stop) * rng.uniform(0.35, 1.0)
                grow(canvas, angle, radius, end, width * 0.68, level * 0.92, side, depth + 1)
                width *= 0.9

    for canvas, count, thick in ((near, 11, (4.5, 11.0)), (deep, 9, (9.0, 18.0))):
        for side in (0.0, math.pi):
            for spread in np.linspace(-0.95, 0.95, count):
                grow(
                    canvas,
                    side + spread + rng.normal(0.0, 0.06),
                    rng.uniform(0.75, 1.20),
                    iris_edge * rng.uniform(1.10, 1.9),
                    rng.uniform(*thick),
                    rng.uniform(130, 255),
                    0.0,
                    0,
                )
    near = cv2.GaussianBlur(near, (0, 0), 2.0)
    small = cv2.resize(deep, (1024, 1024), interpolation=cv2.INTER_AREA)
    deep = cv2.resize(cv2.GaussianBlur(small, (0, 0), 2.2), (size, size))
    return np.dstack([near, deep])


def build_skin(seed: int = 3) -> np.ndarray:
    """Seamless skin relief. Channels: small plates, pores, soft unevenness."""
    rng = np.random.default_rng(seed)
    size, side = 1024, 72
    # A jittered grid spreads the plates evenly.
    grid = np.stack(np.meshgrid(np.arange(side), np.arange(side)), -1).reshape(-1, 2)
    points = (grid + rng.uniform(0.0, 1.0, grid.shape)) * size / side
    seeds = np.full((size, size), 255, np.uint8)
    pores = np.zeros((size, size), np.float32)
    x, y = points.astype(int).T
    seeds[y, x] = 0
    pores[y[::5], x[::5]] = 1.0
    wrap = cv2.copyMakeBorder(seeds, 64, 64, 64, 64, cv2.BORDER_WRAP)
    dist = cv2.distanceTransform(wrap, cv2.DIST_L2, 5)[64:-64, 64:-64]
    plates = 1.0 - np.clip(dist / 11.0, 0.0, 1.0) ** 2
    pad = cv2.copyMakeBorder(pores, 16, 16, 16, 16, cv2.BORDER_WRAP)
    pores = cv2.GaussianBlur(pad, (0, 0), 2.2)[16:-16, 16:-16]
    soft = fbm(rng, size, 1.5, 2.0) * 0.16 + 0.5
    skin = np.dstack([plates, pores / pores.max(), np.clip(soft, 0, 1)])
    return np.round(skin * 255).astype(np.uint8)


def build_clouds(seed: int = 21) -> np.ndarray:
    """Two seamless cloud layers, stretched horizontally."""
    rng = np.random.default_rng(seed)
    layers = [fbm(rng, 512, 1.65, 2.5, stretch=(1.45, 0.70)) for _ in range(2)]
    return np.dstack(layers).astype(np.float16)


FROST_SIZE = (2048, 1152)


def _frost_time(x, y):
    """When the frost gets there: 0 at the edge of the frame, 1 around the eye.

    The same as frostArrival in frost.glsl, for texture pixels.
    """
    w, h = FROST_SIZE
    px, py = x / h - 0.5 * w / h, y / h - 0.5
    border = max(min(0.5 * w / h - abs(px), 0.5 - abs(py)), 0.0)
    eye = max(math.hypot(px / 0.70, (py + 0.02) / 0.34) - 1.0, 0.0) * 0.34
    return border / (border + eye + 1e-4)


def _frost_roots(rng):
    """Stems start all along the frame and point inward, larger ones in the corners."""
    w, h = FROST_SIZE
    for cx, cy in ((0, 0), (w, 0), (0, h), (w, h)):
        middle = math.atan2(h / 2 - cy, w / 2 - cx)
        for turn in (-0.45, 0.0, 0.45):
            yield cx, cy, middle + turn + rng.normal(0.0, 0.08), 900.0
    sides = (
        (w, 0.5 * math.pi, lambda s: (s, 0)),
        (w, -0.5 * math.pi, lambda s: (s, h)),
        (h, 0.0, lambda s: (0, s)),
        (h, math.pi, lambda s: (w, s)),
    )
    for side, inward, place in sides:
        at = rng.uniform(50, 130)
        while at < side - 50:
            # Uneven gaps, lengths and slants, or the stems look like a fence.
            yield *place(at), inward + rng.normal(0.0, 0.55), rng.uniform(130.0, 620.0)
            at += rng.uniform(35.0, 190.0)


def build_frost(seed: int = 31) -> np.ndarray:
    """Frost on a window: connected ferns that grow from the frame inward.

    Channels: crystals, powder, the time when each branch grows. Covers 16:9.
    """
    rng = np.random.default_rng(seed)
    w, h = FROST_SIZE
    canvas, taken, times = (np.zeros((h, w), np.uint8) for _ in range(3))
    # The earliest branch always grows first and blocks the way for others.
    queue, serial = [], 0
    for x, y, angle, length in _frost_roots(rng):
        heapq.heappush(queue, (rng.uniform(0.0, 0.14), serial, x, y, angle, length, 0))
        serial += 1
    while queue:
        time, _, x, y, angle, length, order = heapq.heappop(queue)
        step = (12.0, 9.0, 6.0, 5.0)[order]
        curl = rng.normal(0.0, (0.035, 0.030, 0.020, 0.0)[order])
        path = [(x, y, time)]
        for i in range(int(length / step)):
            curl = 0.97 * curl + rng.normal(0.0, 0.006)
            angle += curl
            x, y = x + math.cos(angle) * step, y + math.sin(angle) * step
            if not (0 <= x < w and 0 <= y < h) or (i > 1 and taken[int(y), int(x)]):
                break
            time = max(time + 0.0004 * step, _frost_time(x, y))
            if time > 0.97:
                break
            path.append((x, y, time))
        if len(path) < 3:
            continue
        light, width = ((255, 4.0), (215, 2.6), (165, 1.6), (120, 1.0))[order]
        for i in range(len(path) - 1):
            (ax, ay, start), (bx, by, _) = path[i], path[i + 1]
            ends = (round(ax * 16), round(ay * 16)), (round(bx * 16), round(by * 16))
            thick = max(round(width * (1.0 - 0.6 * i / len(path))), 1)
            cv2.line(canvas, *ends, light, thick, cv2.LINE_AA, 4)
            cv2.line(taken, *ends, 255, 5, cv2.LINE_8, 4)
            cv2.line(times, *ends, max(round(start * 255), 1), thick + 2, cv2.LINE_8, 4)
        if order == 3:
            continue
        spread = rng.uniform(0.80, 1.08)
        for i in range(1, len(path) - 1):
            ax, ay, start = path[i]
            along = math.atan2(path[i + 1][1] - ay, path[i + 1][0] - ax)
            left = step * (len(path) - i)
            reach = min(left * (0.62, 0.50, 0.45)[order], (210.0, 75.0, 22.0)[order])
            for side in (-1, 1):
                size = reach * rng.uniform(0.6, 1.0)
                branch = (start + 0.012, serial, ax, ay, along + side * spread, size, order + 1)
                heapq.heappush(queue, branch)
                serial += 1
    # Every pixel takes the time of the nearest branch.
    _, near = cv2.distanceTransformWithLabels(
        (times == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
    )
    grown = np.zeros(near.max() + 1, np.uint8)
    grown[near[times > 0]] = times[times > 0]
    powder = ramp(cv2.resize(fbm(rng, 1024, 0.35, 8.0), (w, h)), 0.2, 2.2)
    powder = np.round(powder * 255).astype(np.uint8)
    return np.dstack([canvas, powder, cv2.GaussianBlur(grown[near], (0, 0), 1.5)])


def build_shards(seed: int = 32) -> np.ndarray:
    """Splinters of broken frost that tile the frame.

    Each row is a corner of a triangle: position, center, corner weights, random number.
    """
    rng = np.random.default_rng(seed)
    # Points are sparser vertically here, so the splinters come out long and thin.
    width, height = 2.0, 0.62
    net = cv2.Subdiv2D((-2, -2, 6, 6))
    for x, y in rng.uniform((0.0, 0.0), (width, height), (520, 2)):
        net.insert((float(x), float(y)))
    for x in np.linspace(0.0, width, 14):
        net.insert((float(x), 0.0))
        net.insert((float(x), height))
    corners = net.getTriangleList().reshape(-1, 3, 2)
    inside = (corners >= -1e-4).all((1, 2)) & (corners <= (width + 1e-4, height + 1e-4)).all((1, 2))
    corners = (corners[inside] / (width, height) - 0.5) * (1.9, 1.06)
    count = len(corners)
    centers = np.repeat(corners.mean(1, keepdims=True), 3, 1)
    weights = np.broadcast_to(np.eye(3), (count, 3, 3))
    numbers = np.repeat(rng.random((count, 1, 1)), 3, 1)
    return np.concatenate([corners, centers, weights, numbers], 2).astype("f4").reshape(-1, 8)
