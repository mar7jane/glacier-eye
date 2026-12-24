// Average picture color of every symbol cell.
uniform sampler2D picture;
uniform vec2 size;
uniform vec2 cell;
out vec4 color;

void main() {
    // Bilinear taps, each covering a 2x2 pixel block.
    vec2 corner = floor(gl_FragCoord.xy) * cell;
    ivec2 taps = ivec2(ceil(cell / 2.0));
    vec4 sum = vec4(0.0);
    for (int y = 0; y < taps.y; y++)
        for (int x = 0; x < taps.x; x++)
            sum += texture(picture, (corner + (vec2(x, y) + 0.5) * cell / vec2(taps)) / size);
    color = sum / float(taps.x * taps.y);
    color.a = min(2.0 * color.a, 1.0); // the pupil counts as the eye
}
