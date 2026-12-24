// One direction of a Gaussian blur. The first pass keeps highlights and the blue iris.
uniform sampler2D source;
uniform vec2 output_size;
uniform vec2 direction; // one step in texture coordinates
uniform float threshold;
out vec4 color;

void main() {
    vec2 uv = gl_FragCoord.xy / output_size;
    vec4 sum = vec4(0.0); // alpha carries the light of the highlights
    float total = 0.0;
    for (int i = -6; i <= 6; i++) {
        float weight = exp(-float(i * i) / 14.0);
        vec4 c = texture(source, uv + direction * float(i));
        vec4 glow = c;
        if (threshold > 0.0) {
            // The cap stops tiny glints from flickering in the glow.
            glow.rgb = min(max(c.rgb - threshold, 0.0), 4.0);
            float blue = smoothstep(0.75, 0.90, (c.b - c.r) / max(c.b, 0.02));
            // Only the lightest fibers glow.
            glow.rgb += IRIS_GLOW * c.rgb * blue * smoothstep(0.40, 0.90, c.b);
            // Highlights are the only bright and nearly white spots.
            float white = smoothstep(0.50, 0.70, c.r / max(c.b, 0.02));
            glow.a = GLINT_GLOW * white * smoothstep(0.24, 0.42, c.r) * min(c.a, 1.0);
        }
        sum += weight * glow;
        total += weight;
    }
    color = sum / total;
}
