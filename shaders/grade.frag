// Turns linear light into the final picture: glow, clouds, tone and glitch colors.
uniform sampler2D scene;
uniform sampler2D glow_near;
uniform sampler2D glow_far;
uniform sampler2D cloud_map;
uniform float steam;
uniform vec2 size;
uniform vec3 camera; // center of the view, zoom
uniform float time;
uniform float split;      // glitch color offset, window heights
uniform float power;      // glitch strength
uniform vec4 blocks[6];   // x, y, width, height
uniform int block_count;
out vec4 color;

#include frost.glsl

float random(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

vec3 tone(vec3 c) {
    c *= EXPOSURE;
    c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14);
    return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
}

vec3 cold(vec3 c) {
    // Red never leads and green never passes blue.
    c.b = max(c.b, max(c.r, c.g));
    return c;
}

vec3 cloudLayer(vec2 p) {
    vec2 q = p * 0.39;
    float n = texture(cloud_map, q + time * CLOUD_SPEED / 512.0).r;
    n += 0.75 * texture(cloud_map, q + time * CLOUD_SPEED * vec2(-0.6, 0.8) / 512.0).g;
    float room = smoothstep(0.72, 1.12, length(p / vec2(0.88, 0.50)));
    float body = smoothstep(-0.6, 3.0, n) * room * CLOUD_STRENGTH;
    return NOISE_DARK * body + NOISE_LIGHT * body * body * 0.8;
}

// Thin wisps that rise and sway.
float steamAt(vec2 p) {
    vec2 q = p * vec2(0.62, 0.30) + vec2(0.05 * sin(p.y * 7.0 + 0.5 * time), 0.030 * time);
    float n = texture(cloud_map, q).r + 0.5 * texture(cloud_map, q * 1.8 + vec2(0.3, 0.015 * time)).g;
    return STEAM * steam * smoothstep(0.1, 2.0, n) * smoothstep(0.14, 0.42, p.y);
}

void main() {
    vec2 uv = gl_FragCoord.xy / size;
    vec2 p = (gl_FragCoord.xy - 0.5 * size) / size.y;
    p.y = -p.y;
    vec2 screen = p;
    p = p / camera.z + camera.xy;

    vec4 base = texture(scene, uv);
    vec3 light = base.rgb;
    light += BLOOM * (0.5 * texture(glow_near, uv).rgb + 0.5 * texture(glow_far, uv).rgb);
    vec3 c = tone(light);

    c += cloudLayer(p);

    // The eye itself stays clear.
    float skin = 1.0 - clamp(base.a, 0.0, 1.0);
    // Broken frost is drawn later as separate splinters.
    if (frost > 0.0 && shatter == 0.0) c = mix(c, FROST, skin * frostLayer(p, size.x / size.y));
    if (steam > 0.0) c += (1.0 - c) * vec3(0.55, 0.76, 1.0) * skin * steamAt(p);

    if (power > 0.0) {
        vec2 shift = vec2(split * size.y / size.x, 0.0);
        float blue = tone(texture(scene, uv - shift).rgb).b;
        float teal = tone(texture(scene, uv + shift).rgb).b;
        vec3 ghosts = vec3(0.10 * teal, max(0.28 * blue, 0.66 * teal), max(blue, 0.92 * teal));
        c = max(c, ghosts * (0.55 + 0.35 * power));
        for (int i = 0; i < block_count; i++) {
            vec2 at = vec2(uv.x, 1.0 - uv.y) - blocks[i].xy;
            if (at.x > 0.0 && at.y > 0.0 && at.x < blocks[i].z && at.y < blocks[i].w) {
                float n = random(floor(gl_FragCoord.xy / size.y * 220.0) + blocks[i].xy * 97.0);
                c += n * n * 0.7 * power * vec3(0.31, 0.76, 0.97);
            }
        }
    }

    float edge = smoothstep(0.55, 1.10, sqrt(0.17 * screen.x * screen.x * 4.0 + 0.60 * screen.y * screen.y * 4.0));
    c *= 1.0 - VIGNETTE * edge;
    color = vec4(clamp(cold(c + BACKGROUND * (1.0 - c)), 0.0, 1.0), 0.5 * base.a);
}
