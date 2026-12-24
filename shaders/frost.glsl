// Where the frost has grown, shared by the picture, the splinters and the lashes.
uniform float frost;   // 0 none, 1 has reached the eye
uniform float shatter; // seconds since it cracked
uniform sampler2D frost_map; // crystals, powder, time of growth

// 0 at the edge of the frame, 1 around the eye: when the frost gets there.
float frostArrival(vec2 p, float aspect) {
    float border = max(min(0.5 * aspect - abs(p.x), 0.5 - abs(p.y)), 0.0);
    float eye = max(length((p + vec2(0.0, 0.02)) / vec2(0.70, 0.34)) - 1.0, 0.0) * 0.34;
    return border / (border + eye + 1e-4);
}

// Opacity of the frost: dense at the edges, thin and clear toward the eye.
float frostLayer(vec2 p, float aspect) {
    vec3 ice = texture(frost_map, p / vec2(aspect, 1.0) + 0.5).rgb;
    float arrival = frostArrival(p, aspect);
    float thin = 1.0 - smoothstep(0.10, 1.0, arrival);
    float crystals = ice.r * smoothstep(0.0, 0.05, frost - ice.b) * mix(0.42, 1.0, thin);
    float powder = (0.45 + 0.55 * ice.g) * smoothstep(0.0, 0.40, frost - arrival) * thin * thin;
    return max(FROST_LIGHT * crystals, FROST_POWDER * powder);
}
