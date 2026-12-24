#include lids.glsl
#include frost.glsl

uniform float shadow;
in float across;
in float along;
in vec2 place;
out vec4 color; // premultiplied

void main() {
    float edge = 1.0 - abs(across);
    if (shadow > 0.5) {
        Lids l = lidsAt(place.x);
        float inside = smoothstep(0.0, 0.045, min(place.y - l.top, l.bottom - place.y));
        color = vec4(vec3(0.0), 0.10 * smoothstep(0.0, 1.0, edge) * inside * (1.0 - 0.7 * along));
        return;
    }
    float alpha = clamp(edge / max(fwidth(across), 1e-4), 0.0, 1.0) * (1.0 - 0.35 * along * along);
    // A thin highlight on the lit side.
    float shine = smoothstep(0.35, 0.0, abs(across - 0.25)) * smoothstep(0.1, 0.5, along);
    vec3 c = vec3(0.0016, 0.0026, 0.0052) + vec3(0.012, 0.022, 0.040) * shine;
    // Frost settles on the tips, thicker on some of them.
    float grains = 0.55 + 0.45 * sin(place.x * 47.0) * sin(place.x * 113.0 + 1.0);
    float tip = smoothstep(0.45, 1.0, along) * smoothstep(0.35, 0.95, frost) * grains;
    tip *= 1.0 - smoothstep(0.2, 1.0, shatter);
    c = mix(c, vec3(0.16, 0.28, 0.46), LASH_FROST * tip);
    color = vec4(c * alpha, alpha);
}
