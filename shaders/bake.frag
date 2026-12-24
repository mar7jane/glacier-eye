#version 330

// Ray marched winter forest for the reflection. bake.py renders it into a picture once.
// Meters, the viewer stands at the origin, y is up, z points ahead.

const int MAX_TREES = 40;

uniform vec2 size;         // of the whole picture in pixels
uniform vec4 window;       // left, top, width, height: turn and height in the field units
uniform float eye_height;
uniform vec3 moon;         // direction to it
uniform vec4 trees[MAX_TREES]; // x, z, height, seed; firs have a negative height
uniform int tree_count;

out vec4 result; // light, coverage by the trees, mist

const float FAR = 60.0;
const vec2 GRASS[7] = vec2[](
    vec2(-0.75, 1.15), vec2(0.70, 1.75), vec2(-1.5, 2.3), vec2(1.7, 1.3), vec2(0.35, 3.1), vec2(-2.4, 1.0), vec2(2.6, 2.7)
);
const int SNOW = 0, BARK = 1, NEEDLES = 2;

float hash(vec3 p) {
    p = fract(p * 0.3183099 + 0.1) * 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float noise(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    vec2 o = vec2(0.0, 1.0);
    vec4 low = vec4(hash(i), hash(i + o.yxx), hash(i + o.xyx), hash(i + o.yyx));
    vec4 high = vec4(hash(i + o.xxy), hash(i + o.yxy), hash(i + o.xyy), hash(i + o.yyy));
    vec4 a = mix(low, high, f.z);
    vec2 b = mix(a.xy, a.zw, f.y);
    return mix(b.x, b.y, f.x);
}

float fbm(vec3 p) {
    return 0.5 * noise(p) + 0.25 * noise(p * 2.03 + 3.1) + 0.125 * noise(p * 4.1 + 7.0) + 0.0625 * noise(p * 8.2);
}

float join(float a, float b, float k) {
    float h = max(k - abs(a - b), 0.0) / k;
    return min(a, b) - 0.25 * h * h * k;
}

float cone(vec3 p, vec3 a, vec3 b, float ra, float rb) {
    vec3 pa = p - a, ba = b - a;
    float t = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
    return length(pa - ba * t) - mix(ra, rb, t);
}

float ground(vec2 p) {
    float h = 0.55 * (fbm(vec3(p * 0.22, 2.0)) - 0.47) * smoothstep(0.5, 4.0, length(p));
    h += 0.16 * (fbm(vec3(p * vec2(0.7, 1.1), 5.0)) - 0.47);
    // Ripples left by the wind
    float ripple = noise(vec3(p.x * 1.6 + 2.0 * noise(vec3(p * 0.8, 1.0)), p.y * 6.5, 3.0));
    return h + 0.035 * ripple + 0.005 * noise(vec3(p * 30.0, 1.0));
}

// A bare crooked trunk with broken branches
float bareTree(vec3 p, float height, float seed) {
    float t = clamp(p.y / height, 0.0, 1.0);
    vec2 bend = 0.045 * height * vec2(sin(2.3 * t + seed), cos(1.9 * t + 2.0 * seed)) * t;
    float thick = 0.0125 * height + 0.035;
    vec3 q = vec3(p.xz - bend, p.y);
    float angle = atan(q.x, q.y);
    float bark = noise(vec3(sin(angle) * 5.0, p.y * 1.5, cos(angle) * 5.0 + seed));
    float d = length(q.xy) - thick * (1.0 - 0.80 * t) - 0.10 * exp(-max(p.y, 0.0) * 5.0);
    d = max(d + 0.16 * thick * bark + 0.012 * noise(p * vec3(26.0, 7.0, 26.0)), p.y - height);
    for (int i = 0; i < 9; i++) {
        vec3 dice = vec3(hash(vec3(i, seed, 1.0)), hash(vec3(i, seed, 2.0)), hash(vec3(i, seed, 3.0)));
        float at = 0.26 + 0.70 * (float(i) + dice.x) / 9.0, turn = 6.283 * dice.y;
        vec2 start = 0.045 * height * vec2(sin(2.3 * at + seed), cos(1.9 * at + 2.0 * seed)) * at;
        vec3 a = vec3(start.x, at * height, start.y);
        float len = height * mix(0.05, 0.17, dice.z) * (1.25 - at);
        vec3 b = a + len * vec3(sin(turn), 0.25 + 0.5 * dice.x, cos(turn));
        float r = thick * 0.30 * (1.2 - at);
        d = join(d, cone(p, a, b, r, 0.5 * r), 0.03);
        vec3 c = b + 0.65 * len * vec3(sin(turn + 0.9), 0.7, cos(turn + 0.9));
        d = min(d, cone(p, b, c, 0.5 * r, 0.004));
        d = min(d, cone(p, mix(a, b, 0.55), b + 0.5 * len * vec3(sin(turn - 1.0), 0.2, cos(turn - 1.0)), 0.45 * r, 0.004));
    }
    return 0.75 * d;
}

// Tiers of sagging branches
float fir(vec3 p, float height, float seed) {
    float t = clamp(p.y / height, 0.0, 1.0), angle = atan(p.x, p.z), away = length(p.xz);
    float wide = 0.24 * height * pow(1.0 - t, 0.85) + 0.03;
    float d = 1e3;
    float tier = 0.085 * height * (1.0 - 0.45 * t);
    for (int k = 0; k < 2; k++) {
        float level = (p.y + 0.30 * away) / tier + 0.5 * float(k), i = floor(level), f = level - i;
        float turn = 6.283 * hash(vec3(i, seed, float(k)));
        float lobes = abs(cos(angle * (3.5 + float(k)) + turn));
        float reach = wide * (0.52 + 0.48 * sqrt(lobes)) * (0.80 + 0.35 * hash(vec3(i, seed, 5.0)));
        d = min(d, away - reach * mix(1.0, 0.36, pow(f, 0.7)));
    }
    d += 0.10 * wide * (noise(p * 9.0 + seed) - 0.5) + 0.05 * (noise(p * vec3(34.0, 20.0, 34.0)) - 0.5);
    d = max(d, max(p.y - height, 0.10 * height - p.y));
    return min(0.38 * d, 0.8 * max(away - 0.016 * height, p.y - 0.5 * height));
}

// Dry stems that stick out of the snow
float grass(vec3 p, float seed) {
    float away = length(p.xz) - 0.30;
    if (away > 0.3) return away;
    float d = 1e3;
    for (int i = 0; i < 11; i++) {
        vec3 dice = vec3(hash(vec3(i, seed, 1.0)), hash(vec3(i, seed, 2.0)), hash(vec3(i, seed, 3.0)));
        float turn = 6.283 * dice.x, tall = mix(0.14, 0.42, dice.y);
        vec3 side = vec3(sin(turn), 0.0, cos(turn));
        vec3 a = 0.07 * dice.z * side - vec3(0.0, 0.05, 0.0);
        vec3 b = a + vec3(0.0, tall, 0.0) + 0.22 * tall * side;
        vec3 c = b + 0.45 * tall * (side + vec3(0.35, 0.25 - dice.z, 0.0));
        d = min(d, min(cone(p, a, b, 0.0045, 0.0032), cone(p, b, c, 0.0032, 0.0015)));
    }
    return 0.8 * d;
}

// A broken branch, half sunk in the snow
float fallenBranch(vec3 p) {
    vec3 a = vec3(-0.62, 0.02, 1.62), b = vec3(-0.02, 0.07, 1.36), c = vec3(0.52, 0.03, 1.30);
    float away = length(p - b) - 0.85;
    if (away > 0.3) return away;
    float d = join(cone(p, a, b, 0.030, 0.023), cone(p, b, c, 0.023, 0.010), 0.02);
    d = min(d, cone(p, b, vec3(0.20, 0.20, 1.64), 0.014, 0.004));
    d = min(d, cone(p, mix(a, b, 0.5), vec3(-0.22, 0.10, 1.12), 0.013, 0.004));
    d = min(d, cone(p, mix(b, c, 0.5), vec3(0.46, 0.14, 1.08), 0.009, 0.003));
    return 0.8 * (d + 0.008 * noise(p * 45.0));
}

vec2 scene(vec3 p) {
    float snow = p.y - ground(p.xz);
    vec2 best = vec2(1e3, BARK);
    for (int i = 0; i < tree_count; i++) {
        float height = abs(trees[i].z), reach = 0.27 * height;
        vec3 q = p - vec3(trees[i].x, 0.0, trees[i].y);
        float away = length(q.xz) - reach;
        if (away > 0.5) {
            best.x = min(best.x, away);
            continue;
        }
        q.y -= ground(trees[i].xy);
        float d = trees[i].z > 0.0 ? bareTree(q, height, trees[i].w) : fir(q, height, trees[i].w);
        if (d < best.x) best = vec2(d, trees[i].z > 0.0 ? BARK : NEEDLES);
    }
    for (int i = 0; i < GRASS.length(); i++) {
        vec3 q = p - vec3(GRASS[i].x, ground(GRASS[i]), GRASS[i].y);
        float d = grass(q, float(i));
        if (d < best.x) best = vec2(d, BARK);
    }
    float branch = fallenBranch(p - vec3(0.0, ground(vec2(0.0, 1.4)), 0.0));
    if (branch < best.x) best = vec2(branch, BARK);
    return vec2(join(0.75 * snow, best.x, 0.02 + 0.08 * smoothstep(2.0, 4.0, length(p.xz))), snow < best.x + 0.004 ? float(SNOW) : best.y);
}

vec3 normalAt(vec3 p, float e) {
    vec2 k = vec2(1.0, -1.0);
    return normalize(k.xyy * scene(p + k.xyy * e).x + k.yyx * scene(p + k.yyx * e).x
                     + k.yxy * scene(p + k.yxy * e).x + k.xxx * scene(p + k.xxx * e).x);
}

float shadow(vec3 p) {
    float seen = 1.0, t = 0.03;
    for (int i = 0; i < 260 && t < 26.0 && seen > 0.01; i++) {
        float d = scene(p + moon * t).x;
        seen = min(seen, 22.0 * d / t);
        t += clamp(d, 0.004 + 0.004 * t, 1.5);
    }
    return clamp(seen, 0.0, 1.0);
}

float openness(vec3 p, vec3 n) {
    float closed = 0.0, weight = 1.0;
    for (int i = 1; i < 6; i++) {
        float h = 0.02 * float(i * i);
        closed += (h - scene(p + n * h).x) * weight;
        weight *= 0.62;
    }
    return clamp(1.0 - 1.1 * closed, 0.0, 1.0);
}

float mistAt(float t) { return 1.0 - exp(-0.0030 * t * t); }

vec4 shade(vec3 p, vec3 rd, float t, vec2 hit) {
    int m = int(hit.y + 0.5);
    vec3 n = normalAt(p, 0.0010 * t + 0.0005);
    float paint = 0.52 * (0.93 + 0.12 * noise(p * 80.0)), rough = fbm(p * 5.0) - 0.47;
    if (m != SNOW) {
        paint = m == BARK ? 0.055 * (0.5 + noise(p * vec3(50.0, 9.0, 50.0))) : 0.030 * (0.5 + noise(p * 40.0));
        // Snow lies on the branches and sticks to one side of the trunks.
        float settled = m == BARK ? max(n.y, 0.80 * dot(n, normalize(vec3(-0.9, 0.2, -0.3)))) : n.y + 0.22;
        paint = mix(paint, 0.50, smoothstep(0.55, 0.80, settled + 0.7 * rough));
    }
    float open = openness(p, n), lit = shadow(p + 0.01 * n);
    float light = 1.55 * max(dot(n, moon), 0.0) * lit + 0.23 * open * (0.6 + 0.4 * n.y);
    float c = paint * light;
    // Moonlight passes through the thin edges.
    c += (m == SNOW ? 0.0 : 0.10) * pow(1.0 - max(dot(n, -rd), 0.0), 3.0) * open;
    c = mix(c, 0.050, mistAt(t)) * 1.35;
    c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14);
    return vec4(pow(clamp(c, 0.0, 1.0), 1.0 / 2.2), m == SNOW ? 0.0 : 1.0, mistAt(t), 1.0);
}

void main() {
    vec4 sum = vec4(0.0);
    for (int i = 0; i < 4; i++) {
        vec2 at = (floor(gl_FragCoord.xy) + 0.25 + 0.5 * vec2(i % 2, i / 2)) / size;
        at = window.xy + at * window.zw;
        // Mercator view: shapes stay undistorted at any turn of the head.
        vec3 eye = vec3(0.0, eye_height, 0.0);
        vec3 rd = normalize(vec3(sin(at.x), -sinh(at.y), cos(at.x)));
        float t = 0.2;
        vec2 hit = vec2(1.0);
        for (int k = 0; k < 240 && t < FAR; k++) {
            hit = scene(eye + rd * t);
            if (hit.x < 0.0007 * t) break;
            t += 0.85 * hit.x;
        }
        if (t < FAR && hit.x < 0.004 * t) sum += shade(eye + rd * t, rd, t, hit);
        else if (rd.y < 0.0) sum += vec4(0.31, 0.0, 1.0, 1.0);
    }
    result = sum / 4.0;
}
