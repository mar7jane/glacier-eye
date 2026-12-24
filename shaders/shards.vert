// Thin splinters of frost: they crack, fall, tumble and melt.
in vec2 corner;
in vec2 center;
in vec3 weights; // 1 at one corner of the triangle, 0 at the others
in float number; // random, one per splinter
uniform vec2 size;
uniform vec3 camera; // center of the view, zoom
uniform float shatter;
out vec2 origin;
out vec3 side;
out float falling;
out float flash;
flat out vec2 middle;

void main() {
    float t = max(shatter - 0.25 - number * FROST_SHED, 0.0);
    float dice = fract(number * 57.31), other = fract(number * 113.7);
    // Tumbling in depth makes a flat piece narrow and wide again.
    float axis = 6.2831853 * other;
    vec2 along = vec2(cos(axis), sin(axis)), across = vec2(-along.y, along.x);
    float depth = cos((4.0 + 7.0 * dice) * t);
    float spin = (dice - 0.5) * 7.0 * t;
    vec2 arm = (corner - center) * (1.0 - 0.45 * smoothstep(0.30, 0.90, t));
    arm = along * dot(arm, along) + across * dot(arm, across) * depth;
    arm = mat2(cos(spin), sin(spin), -sin(spin), cos(spin)) * arm;
    vec2 p = center + arm + vec2((other - 0.5) * 0.10 * t, 0.5 * FROST_FALL * t * t);
    p = (p - camera.xy) * camera.z;
    float aspect = size.x / size.y;
    gl_Position = vec4(2.0 * p.x / aspect, -2.0 * p.y, 0.0, 1.0);
    origin = corner;
    middle = center;
    side = weights;
    falling = t;
    flash = pow(abs(depth), 12.0) * smoothstep(0.0, 0.1, t);
}
