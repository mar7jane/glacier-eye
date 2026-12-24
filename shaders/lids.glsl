// Lid shape, shared by the eye and the lashes.
// Coordinates are in window heights from the eye center, y points down.
uniform vec2 gaze;     // radians: right, down
uniform float blink;   // 0 open, 1 closed
uniform float strain;  // tension of the face, 0..1
uniform float squint;  // -1 wide open, 1 clenched
uniform float quiver;  // the lower lid trembles

struct Lids {
    float top;
    float bottom;
    float crease;
    float wide; // fades to 0 at the corners
};

Lids lidsAt(float x) {
    float u = clamp(x / EYE_HALF_WIDTH, -1.0, 1.0);
    // The inner corner (left) narrows into the tear duct.
    float duct = 1.0 - smoothstep(-1.0, -0.66, u);
    float upper = (1.0 - pow(abs(u), 2.3)) * (1.0 - 0.15 * u) * mix(1.0, 0.50, duct);
    float lower = pow(max(1.0 - u * u, 0.0), 1.10) * (1.0 + 0.22 * u) * mix(1.0, 0.62, duct);
    float axis = -EYE_TILT * u + 0.026 * duct;

    float up = clamp(LID_UPPER - 0.20 * gaze.y, 0.09, 0.31);
    float low = clamp(LID_LOWER + 0.17 * gaze.y, 0.12, 0.26);
    // A strained eye jumps wide open or clenches.
    float gape = max(-squint, 0.0), clench = max(squint, 0.0);
    up = (up + FACE_WIDE * gape) * (1.0 - FACE_SQUINT * clench);
    low = (low + 0.15 * FACE_WIDE * gape) * (1.0 - 0.8 * FACE_SQUINT * clench) - quiver;
    // The lower lid rises a little to meet the upper one.
    float shut = axis + 0.70 * low * lower;

    Lids l;
    l.wide = pow(1.0 - pow(abs(u), 3.0), 1.5);
    l.top = mix(axis - up * upper, shut, blink);
    l.bottom = mix(axis + low * lower, shut, blink * 0.96);
    l.crease = axis - (LID_UPPER * 0.6 + up * 0.4) * upper - 0.050 * l.wide + LID_FOLD_DROP * blink * l.wide;
    l.crease -= (0.40 * FACE_WIDE * gape - 0.020 * clench) * l.wide;
    return l;
}

float slopeScale(float a, float b, float gap) {
    float slope = (b - a) / gap;
    return inversesqrt(1.0 + slope * slope);
}

// Depth inside the opening from the distances to both lids.
// Smooth minimum: the corners end round instead of needle sharp.
float openDepth(float over, float under) {
    float narrow = CORNER_ROUND * (1.0 - blink);
    float blend = max(narrow - abs(over - under), 0.0) / max(narrow, 1e-4);
    return min(over, under) - 0.25 * narrow * blend * blend;
}

// Height where the upper lid touches the eye, round corner included.
float upperEdge(float x) {
    Lids l = lidsAt(x), next = lidsAt(x + 0.002);
    float top = slopeScale(l.top, next.top, 0.002), bottom = slopeScale(l.bottom, next.bottom, 0.002);
    float y = l.top;
    for (int i = 0; i < 4; i++) y -= openDepth((y - l.top) * top, (l.bottom - y) * bottom);
    return min(y, 0.5 * (l.top + l.bottom));
}
