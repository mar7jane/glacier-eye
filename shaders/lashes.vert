// A lash is a curved strip that follows its lid.
#include lids.glsl

in vec2 corner; // along the lash 0..1, across -1..1
in vec4 shape;  // root position -1..1, length, lean, curl
in vec2 style;  // width, side: 1 upper, -1 lower
uniform vec2 size;
uniform vec3 camera; // center of the view, zoom
uniform float shadow; // 1 draws a soft shadow on the ball
out float across;
out float along;
out vec2 place;

vec2 curve(vec2 root, vec2 bend, vec2 tip, float t) {
    return mix(mix(root, bend, t), mix(bend, tip, t), t);
}

void main() {
    float x = shape.x * EYE_HALF_WIDTH;
    Lids l = lidsAt(x);
    float len = shape.y, lean = shape.z, curl = shape.w;
    // Lashes turn over together with the lid, each at its own moment.
    float late = 0.30 * fract(shape.w * 37.0);
    float turn = smoothstep(0.10 + late, 0.65 + late, blink);
    vec2 root, bend, tip;
    if (style.y > 0.0) {
        // Upper lashes grow outward, then sweep up. Halfway they point at the
        // viewer: bent and spread, but never flat.
        float lift = mix(1.0, -0.80, turn);
        lean += (lean < 0.0 ? -0.55 : 0.55) * sin(3.14159 * turn);
        root = vec2(x, upperEdge(x));
        bend = root + vec2(lean * 0.55, mix(-0.12, 0.32, smoothstep(0.25, 1.0, turn))) * len;
        tip = root + vec2(lean, -curl * lift) * len;
        // Where the lid rises towards the corner, the lash rises with it.
        bend.y += min(upperEdge(bend.x) - root.y, 0.0) * (1.0 - turn);
        tip.y += min(upperEdge(tip.x) - root.y, 0.0) * (1.0 - turn);
    } else {
        root = vec2(x, l.bottom + 0.0115);
        bend = root + vec2(lean * 0.25, 0.42) * len;
        tip = root + vec2(lean, curl) * len;
    }
    float t = corner.x;
    vec2 p = curve(root, bend, tip, t);
    vec2 dir = normalize(curve(root, bend, tip, t + 0.02) - curve(root, bend, tip, t - 0.02));
    float width = style.x * (1.0 - 0.88 * t * t) * mix(0.55, 1.0, smoothstep(0.0, 0.18, t)) + 0.7 / (size.y * camera.z);
    if (shadow > 0.5) {
        p += vec2(-0.012, 0.030) * (0.2 + 0.8 * t);
        width = width * 1.5 + 0.0075;
    }
    p += vec2(-dir.y, dir.x) * corner.y * width;
    // Lashes of the open eye never cross the edge of the lid.
    if (style.y > 0.0 && shadow < 0.5) p.y = mix(min(p.y, upperEdge(p.x)), p.y, smoothstep(0.0, 0.3, turn));
    across = corner.y;
    along = t;
    place = p;
    p = (p - camera.xy) * camera.z;
    gl_Position = vec4(p.x * 2.0 * size.y / size.x, -p.y * 2.0, 0.0, 1.0);
}
