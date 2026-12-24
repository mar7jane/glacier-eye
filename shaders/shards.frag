#include frost.glsl

uniform sampler2D scene;
uniform vec2 size;
in vec2 origin;
in vec3 side;
in float falling;
in float flash;
flat in vec2 middle;
out vec4 color;

void main() {
    float aspect = size.x / size.y;
    vec3 line = side / max(fwidth(side), 1e-5) / size.y; // distance to the sides
    float rim = smoothstep(0.0040, 0.0010, min(line.x, min(line.y, line.z)));
    // Only pieces that carry frost are visible.
    float icy = smoothstep(0.02, 0.25, frost - frostArrival(middle, aspect));
    float loose = smoothstep(0.0, 0.08, falling);
    float glass = icy * loose * (0.10 + 0.14 * flash);
    float edge = icy * rim * mix(0.30 * smoothstep(0.0, 0.2, shatter), 0.62, loose);
    float opacity = max(max(frostLayer(origin, aspect) * (1.0 - 0.35 * loose), glass), edge);
    opacity *= 1.0 - smoothstep(0.35, 0.90, falling);
    // The eye itself stays clear.
    opacity *= 1.0 - clamp(texelFetch(scene, ivec2(gl_FragCoord.xy * vec2(textureSize(scene, 0)) / size), 0).a, 0.0, 1.0);
    color = vec4(FROST, opacity);
}
