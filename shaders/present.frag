// Final output: the picture rebuilt from symbols.
uniform sampler2D picture;
uniform sampler2D cells;
uniform sampler2D glow_near;
uniform sampler2D glow_far;
uniform sampler2DArray symbols; // kinds x levels x variants
uniform float ink_light[GLYPH_LEVELS]; // average coverage of each level
uniform vec2 size;
uniform vec3 camera; // center of the view, zoom
uniform vec2 cell;
uniform float time;
uniform vec2 gaze;
uniform vec4 tears[12]; // top, height, offset in window heights, stretch of symbols
uniform int tear_count;
uniform float gap;
uniform float swap; // share of symbols replaced by a glitch
uniform float swap_seed;
out vec4 color;

const int NOISE = 0, IRIS = 1, WHITE = 2;

float random(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

float inkOf(ivec2 inside, int row, vec2 at, float turn) {
    int variant = int(random(at + turn * 1.37) * float(GLYPH_VARIANTS));
    return texelFetch(symbols, ivec3(inside, row * GLYPH_VARIANTS + variant), 0).r;
}

// stretch above 0 replaces symbols with random ones, that many cells wide.
vec3 symbolAt(vec2 pixel, float stretch) {
    ivec2 at = ivec2(floor(pixel / cell));
    vec4 mean = texelFetch(cells, at, 0);
    float blue = mean.b;

    // Exaggerate local contrast, otherwise fine details share one symbol.
    ivec2 last = textureSize(cells, 0) - 1;
    float around = 0.0;
    for (int i = 0; i < 4; i++) {
        ivec2 side = ivec2((i & 1) * 2 - 1, (i >> 1) * 2 - 1);
        around += texelFetch(cells, clamp(at + side, ivec2(0), last), 0).b * 0.25;
    }
    float value = clamp(blue + DETAIL * (blue - around), 0.0, 1.0);

    int kind = blue > IRIS_MIN_BLUE ? IRIS : NOISE;
    if (mean.r > 0.55 * blue && blue > 0.12) kind = WHITE;
    // Dense signs blur together, so the iris uses lighter ones.
    float iris = mean.a * smoothstep(0.52, 0.66, (blue - mean.r) / max(blue, 0.05));
    value *= mix(1.0, IRIS_DENSITY, iris);
    float bias = 0.05 + 0.9 * random(vec2(at) + 7.0);
    int level = clamp(int(pow(value, LEVEL_GAMMA) * float(GLYPH_LEVELS - 1) + bias), 0, GLYPH_LEVELS - 1);
    vec2 wide = vec2(max(stretch, 1.0), stretch > 2.5 ? 2.0 : 1.0);
    ivec2 inside = ivec2(floor(mod(pixel, cell * wide) / wide));
    inside.y = int(cell.y) - 1 - inside.y;
    // Madness replaces short runs of symbols. The light of the cell stays the same.
    if (swap > 0.0 && random(vec2(at.x / 5, at.y) + swap_seed) < swap) {
        float pick = random(vec2(at) + swap_seed);
        kind = int(pick * 3.0);
        level = int(mix(0.3, 1.0, fract(pick * 37.0)) * float(GLYPH_LEVELS - 1));
    }
    if (stretch > 0.0) {
        float pick = random(floor(pixel / cell / wide) + swap_seed);
        kind = int(pick * 3.0);
        level = int(mix(0.35, 0.95, fract(pick * 37.0)) * float(GLYPH_LEVELS - 1));
    }
    // Every cell swaps its symbol at its own pace, the old one melts into the new.
    float own = random(vec2(at)), pace = random(vec2(at) + 31.0);
    float rate = mix(MUTATE_CALM, MUTATE_LIVELY, pace * pace * pace);
    float clock = time * rate + own * 64.0;
    float turn = floor(clock);
    float fresh = smoothstep(0.0, MUTATE_FADE * rate, clock - turn);
    int row = kind * GLYPH_LEVELS + level;
    float ink = inkOf(inside, row, vec2(at), turn);
    if (fresh < 1.0) ink = mix(inkOf(inside, row, vec2(at), turn - 1.0), ink, fresh);

    // Inside the eye the background of a cell stays close to the picture.
    float fill = mix(mix(FILL_DARK, FILL_BRIGHT, blue), mix(FILL_EYE, FILL_IRIS, iris), mean.a);
    vec3 fine = texture(picture, pixel / size).rgb;
    vec3 tint = max(mix(mean.rgb, fine, mix(0.35, mix(KEEP_DETAIL, KEEP_IRIS, iris), mean.a)), 0.0);
    float coverage = fill + (1.0 - fill) * ink_light[level];
    float gain = min(1.0 / coverage, INK_GAIN_MAX);
    tint *= mix(1.0, IRIS_LIGHT, iris);
    // Single signs glimmer, the picture as a whole keeps its brightness.
    float pulse = 0.5 + 0.5 * sin(time * mix(0.9, 2.6, pace) + own * 6.2831853);
    float glimmer = 1.0 + FLICKER * (pulse * pulse * pulse - 0.3125);
    vec3 c = tint * gain * (fill + (1.0 - fill) * ink * glimmer);
    // Cells darker than their neighbors are lashes and folds: tint their signs.
    float lash = smoothstep(0.02, 0.14, around - blue) * (1.0 - mean.a);
    c += LASH_INK * lash * ink * vec3(0.30, 0.55, 1.0);
    c.b = max(c.b, max(c.r, c.g));
    // Scale all channels together, or highlights change hue.
    return c / max(max(c.r, max(c.g, c.b)), 1.0);
}

// Slow uneven light that spreads over the iris from the pupil. It only tints
// finished symbols, so they do not flip when it passes.
float irisWave(vec2 pixel) {
    vec2 p = (pixel - 0.5 * size) / size.y * vec2(1.0, -1.0) / camera.z + camera.xy;
    vec2 q = (p - sin(gaze) * EYEBALL_RADIUS) / IRIS_RADIUS;
    float rho = length(q);
    if (rho > 1.05) return 0.0;
    float angle = atan(q.y, q.x);
    float bend = 0.9 * sin(angle * 2.0 + time * 0.21) + 0.6 * sin(angle * 3.0 - time * 0.16 + 1.7);
    float spread = sin(rho * 8.0 - time * 1.25 + bend);
    float drift = sin(angle * 2.0 - time * 0.45 + rho * 3.0);
    return (0.65 * spread + 0.35 * drift) * smoothstep(1.05, 0.85, rho);
}

vec3 sampleAt(vec2 pixel, float stretch) {
    pixel.x = mod(pixel.x, size.x);
    vec4 near = texture(glow_near, pixel / size);
    vec4 far = texture(glow_far, pixel / size);
    vec4 glow = 0.55 * near + 0.45 * far;
    glow /= 0.6 + glow;
    vec3 c = symbolAt(pixel, stretch);
    // Only fibers lighter than their surroundings flare up, the gaps stay dark.
    vec4 base = texture(picture, pixel / size);
    float around = texture(cells, pixel / cell / vec2(textureSize(cells, 0))).g;
    float flare = smoothstep(0.02, 0.14, base.g - around) * smoothstep(0.35, 0.75, c.g);
    c += GLOW * glow.rgb * flare * (1.0 - c);
    // The wave skips the skin and the highlight.
    float open_eye = texelFetch(cells, ivec2(pixel / cell), 0).a;
    c *= 1.0 + IRIS_WAVE * irisWave(pixel) * open_eye * smoothstep(0.90, 0.60, c.r);
    // Highlights are wrapped in a soft halo. The signs under it stay readable.
    c += HALO * glow.a * vec3(0.62, 0.82, 1.0) * (0.25 + 0.75 * c.b) * (1.0 - c);
    float hole = clamp(2.0 * base.a - 1.0, 0.0, 1.0);
    // A highlight fades to blue over the pupil, not to gray.
    return c * pow(vec3(1.0 - hole), vec3(1.6, 1.15, 0.85));
}

void main() {
    vec2 pixel = gl_FragCoord.xy;
    float top = 1.0 - pixel.y / size.y;
    vec4 tear = vec4(0.0);
    for (int i = 0; i < tear_count; i++) {
        if (top >= tears[i].x && top < tears[i].x + tears[i].y) {
            tear = tears[i];
            break;
        }
    }
    pixel.x -= floor(tear.z * size.y);
    vec3 c = sampleAt(pixel, tear.w);
    if (tear.y > 0.0) {
        // Blue and teal slide apart. They replace the light of the band, not add to it.
        float blue = sampleAt(pixel + vec2(gap, 0.0), tear.w).b;
        vec2 teal = sampleAt(pixel - vec2(gap, 0.0), tear.w).gb;
        teal.x *= 0.94; // or white turns greenish
        c = vec3(min(c.r, teal.x), teal.x, max(mix(blue, max(blue, teal.y), 0.85), teal.x));
        if (tear.w > 0.0) c *= 0.90; // large random signs look brighter
    }
    float line = 0.5 + 0.5 * cos(6.2831853 * pixel.y / cell.y * 2.0);
    c *= 1.0 - SCANLINES * line;
    float roll = fract(time / ROLL_PERIOD) * 1.4 - 0.2;
    c *= 1.0 + ROLL_STRENGTH * exp(-pow((top - roll) / 0.07, 2.0));
    // Grain goes on top: under the symbols it would make them flip every frame.
    float grain = random(pixel + fract(time) * 317.0) - 0.5;
    c += grain * GRAIN * smoothstep(0.0, 0.08, c.b);
    color = vec4(clamp(c, 0.0, 1.0), 1.0);
}
