// The realistic eye: eyeball, iris, tear film and skin, in linear light.
// Alpha marks the open eye.
#include lids.glsl

uniform vec2 size;
uniform vec3 camera; // center of the view, zoom
uniform float pupil; // in iris radii
uniform sampler2D iris_map;
uniform sampler2D vein_map;
uniform sampler2D skin_map;
uniform sampler2D field_map; // light, coverage by the near trees, mist
uniform sampler2D forest;
uniform vec4 powder; // x, top and foot of a fir, age of the snow that slides off it
uniform vec2 beam; // place and strength of the moonbeam
uniform vec2 look; // middle of the view in the panorama

uniform float time;
out vec4 color;

const float TAU = 6.2831853;
const vec3 KEY = normalize(vec3(0.50, -0.62, 0.72)); // window light, upper right
const vec3 GLINT_COLOR = vec3(0.70, 0.88, 1.0) * 1.6;
const vec3 KEY_COLOR = vec3(0.80, 0.91, 1.06) * 1.75;
const vec3 FILL_COLOR = vec3(0.045, 0.085, 0.17);

mat3 gazeMatrix() {
    // The eye turns directly toward its target, without rolling.
    float angle = length(gaze);
    vec2 d = angle > 1e-5 ? gaze / angle : vec2(1.0, 0.0);
    float c = cos(angle), s = sin(angle);
    return mat3(
        c * d.x * d.x + d.y * d.y, (c - 1.0) * d.x * d.y, -s * d.x,
        (c - 1.0) * d.x * d.y, c * d.y * d.y + d.x * d.x, -s * d.y,
        s * d.x, s * d.y, c);
}

// What the wet surface reflects: one soft uneven light, a weak lamp and a dim room.
// Alpha is the main light, the cornea draws it on its own.
vec4 room(vec3 dir, float soft) {
    // The lights follow the gaze a little, so reflections stay on the iris.
    vec3 follow = vec3(sin(gaze) * 0.55, 0.0);
    vec3 front = normalize(vec3(0.465, -0.435, 0.77) + follow);
    vec3 right = normalize(cross(front, vec3(0.0, 1.0, 0.0)));
    vec3 down = cross(right, front);
    float facing = dot(dir, front);
    vec3 light = vec3(0.012, 0.022, 0.040) * (1.0 - 0.6 * dir.y);
    float glow = 0.0;
    if (facing > 0.05) {
        vec2 w = vec2(dot(dir, right), dot(dir, down)) / facing;
        w.x += 0.25 * w.y;
        float uneven = textureLod(skin_map, w * 0.55 + 0.13, 4.0).b - 0.5;
        float d = length(w / vec2(0.27, 0.33)) + 0.7 * uneven;
        glow = smoothstep(1.25 + soft, 0.0, d);
    }
    float lamp = max(dot(dir, normalize(vec3(-0.62, 0.56, 0.62) + follow)), 0.0);
    light += vec3(0.55, 0.78, 1.0) * 7.0 * smoothstep(0.990 - soft * 0.1, 0.9985, lamp);
    return vec4(light, 26.0 * glow * glow);
}

float fresnel(float facing) {
    return 0.025 + 0.975 * pow(1.0 - clamp(facing, 0.0, 1.0), 5.0);
}

vec4 polar(sampler2D map, vec2 q, float t) {
    // Two angles avoid a seam where atan wraps around.
    float a = atan(q.y, q.x) / TAU;
    float b = fract(a);
    vec2 dx = vec2(abs(dFdx(a)) < abs(dFdx(b)) ? dFdx(a) : dFdx(b), dFdx(t));
    vec2 dy = vec2(abs(dFdy(a)) < abs(dFdy(b)) ? dFdy(a) : dFdy(b), dFdy(t));
    return textureGrad(map, vec2(a, t), dx, dy);
}

// Alpha is 1 inside the pupil.
vec4 irisColor(vec2 q, vec3 light) {
    float rho = length(q);
    float angle = atan(q.y, q.x);
    // A living pupil is never a perfect circle.
    float wave = 0.006 * sin(angle * 2.0 + 1.0) + 0.004 * sin(angle * 5.0 + 2.0) + 0.002 * sin(angle * 9.0);
    float edge = pupil * (1.0 + wave);
    float t = (rho - edge) / (1.0 - edge);
    vec4 fiber = polar(iris_map, q, clamp(t, 0.002, 0.995));

    // Relief from the height channel.
    vec2 out_dir = q / max(rho, 1e-4), around = vec2(-out_dir.y, out_dir.x);
    float e = 0.0016;
    vec2 q2 = q + around * e * TAU * rho;
    float side = polar(iris_map, q2, clamp(t, 0.002, 0.995)).r - fiber.r;
    float along = polar(iris_map, q, clamp(t + 0.008, 0.002, 0.995)).r - fiber.r;
    vec3 n = normalize(vec3(-around * side * 1.5 - out_dir * along * 0.9, 1.0));

    vec3 tint = mix(IRIS_BASE, IRIS_ICE * 0.62 + IRIS_BASE * 0.5, fiber.b * 0.75);
    tint = mix(tint, IRIS_VEIN, smoothstep(0.45, 1.0, fiber.b) * 0.32);
    vec3 c = tint * pow(fiber.g, 1.6) * 1.25;
    // Paler near the pupil, dark limbal ring outside.
    c = mix(c, c * 1.15 + IRIS_VEIN * 0.035, smoothstep(0.34, 0.05, t));
    c *= 1.0 - 0.90 * smoothstep(0.74, 1.0, rho + 0.03 * sin(angle * 7.0));

    // The cornea focuses light on the side opposite to the window.
    vec2 toward = normalize(light.xy);
    float caustic = 0.55 + 0.70 * smoothstep(-0.55, 0.95, dot(q, -toward));
    float diffuse = max(dot(n, normalize(vec3(light.xy * 0.8, light.z))), 0.0);
    c *= (0.18 + 1.25 * diffuse) * caustic;

    // Dark rim of the pupil, then the pupil itself with a soft edge.
    float px = fwidth(rho);
    c *= mix(0.25, 1.0, smoothstep(0.0, 0.055, t));
    float hole = 1.0 - smoothstep(-px, px + 0.030, rho - edge);
    return vec4(c * (1.0 - hole), hole);
}

// Soft oval on the iris, in iris radii. It stays outside the widest pupil.
float glintShape(vec2 q) {
    // Up and right. When the eye looks up it slides along the iris, out of the lid.
    float turn = -0.70 + 1.7 * max(-gaze.y, 0.0);
    vec2 away = vec2(cos(turn), sin(turn));
    float outward = dot(q, away) - GLINT_DISTANCE;
    float across = dot(q, vec2(-away.y, away.x));
    float uneven = textureLod(skin_map, q * 0.2 + 0.13, 4.0).b - 0.5;
    return smoothstep(1.30, 0.35, length(vec2(outward / 0.130, across / 0.180)) + 0.2 * uneven);
}

// Falling flakes, the near ones are larger and faster. Now and then a gust carries them aside.
float snowfall(vec2 at) {
    float beat = SNOW_GUST_RATE * time;
    // Integral of a speed that stays near zero and rises for a moment.
    float gust = SNOW_WIND * (1.5 * beat - 2.0 * sin(beat) + 0.25 * sin(2.0 * beat)) / SNOW_GUST_RATE;
    float light = 0.0;
    for (int layer = 0; layer < 3; layer++) {
        float near = 0.7 + 0.45 * float(layer);
        vec2 p = at * 2.6 / near;
        p.x += 0.15 * sin(0.5 * time + 2.0 * at.y + float(layer)) - gust * (0.7 + 0.3 * float(layer));
        p.y -= (0.30 + 0.09 * float(layer)) * time;
        vec2 cell = floor(p);
        vec3 dice = fract(sin(vec3(dot(cell, vec2(127.1, 311.7)), dot(cell, vec2(269.5, 183.3)), dot(cell, vec2(419.2, 371.9))) + float(layer) * 7.0) * 43758.5453);
        vec2 flake = p - cell - 0.25 - 0.5 * dice.xy;
        light += step(dice.z, SNOW_DENSITY) * smoothstep(0.115, 0.03, length(flake));
    }
    return min(light, 1.0);
}

// Snow slides off a fir, hangs in the air as fine dust and puffs up at the foot.
float powderAt(vec2 at) {
    float age = powder.w, tall = powder.z - powder.y;
    vec2 p = vec2(at.x - powder.x, at.y - powder.y) / tall; // y is 0 at the top, 1 at the foot
    if (age >= 1.0 || abs(p.x) > 0.9 || p.y < 0.0 || p.y > 1.3) return 0.0;
    float drop = min(age / 0.40, 1.0);
    float head = mix(0.22, 1.0, drop * drop), tail = mix(0.10, 1.05, smoothstep(0.12, 0.85, age));
    float grain = textureLod(skin_map, vec2(0.9 * p.x, 0.30 * p.y - 0.35 * age) + powder.x, 1.0).b;
    grain = smoothstep(0.30, 0.70, grain);
    float wide = 0.07 + 0.17 * p.y + 0.10 * age;
    float fall = exp(-p.x * p.x / (wide * wide)) * smoothstep(tail - 0.12, tail + 0.20, p.y) * (1.0 - smoothstep(head - 0.10, head + 0.04, p.y));
    float landed = smoothstep(0.32, 0.60, age);
    vec2 cloud = vec2(p.x / (0.16 + 0.34 * landed), (p.y - 0.97) / (0.05 + 0.11 * landed));
    float puff = smoothstep(0.30, 0.45, age) * exp(-dot(cloud, cloud));
    return max(fall, puff) * (0.35 + 0.65 * grain) * (1.0 - smoothstep(0.55, 1.0, age));
}

// Screen color of the winter forest in the pupil. q is in iris radii.
vec3 reflectionAt(vec2 q) {
    q /= pupil;
    float r2 = dot(q, q);
    // The round cornea bends the view, the gaze moves it.
    vec2 view = q * (1.22 - REFLECTION_BEND + REFLECTION_BEND * r2);
    vec2 at = view + look;
    vec3 field = texture(field_map, vec2(0.5 * at.x / FIELD_SPAN + 0.5, (at.y - FIELD_TOP) / (FIELD_BOTTOM - FIELD_TOP))).rgb;
    float above = 1.0 - smoothstep(0.4, 0.9, -look.y); // nothing but the dark above

    // The far trees move less. They stand on the same horizon.
    vec2 tree = vec2(view.x + FOREST_PAN * look.x, at.y);
    vec2 place = vec2(0.5 * tree.x / FOREST_SPAN + 0.5, (tree.y - FOREST_TOP) / (FOREST_BOTTOM - FOREST_TOP));
    float far = place.y > 0.0 && place.y < 1.0 ? texture(forest, place).r : 0.0;
    float solid = max(field.g, smoothstep(0.0, 0.15, field.r));
    float glow = smoothstep(HORIZON - 0.75, HORIZON, at.y);
    float sky = SKY_GLOW * glow * glow * above * (1.0 - far);
    float moonlit = REFLECTION_LIGHT * field.r * field.r;
    // Trees against the moon stay dark, tall trunks dissolve in the night.
    float tree_light = TREE_LIGHT * field.r * field.r * above * smoothstep(-0.95, -0.10, at.y);
    float near = moonlit * mix(1.0, tree_light, field.g);
    // The moonbeam shines behind the near trees and lies on the snow as a pale spot.
    float side = (at.x - beam.x - 0.45 * (at.y - HORIZON)) / (0.09 + 0.13 * smoothstep(-0.6, 0.4, at.y));
    float ray = beam.y * exp(-side * side);
    near *= 1.0 + BEAM_SNOW * ray * (1.0 - field.g) * smoothstep(0.85, 0.30, at.y);
    float light = mix(sky, near, solid);

    // Mist drifts between the trunks, thicker with the distance.
    float drift = textureLod(skin_map, vec2(0.16 * at.x - 0.006 * time, 0.42 * at.y + 0.002 * time), 3.0).b;
    float low = (at.y - HORIZON + 0.05) / (at.y < HORIZON - 0.05 ? 0.26 : 0.16);
    float mist = exp(-low * low) * smoothstep(0.25, 0.75, drift) * mix(1.0, field.b, solid);
    light = mix(light, MIST_LIGHT, MIST * mist * above);
    float air = smoothstep(-0.80, 0.0, at.y) * (1.0 - solid) * (1.0 - 0.8 * far);
    light += BEAM_LIGHT * ray * air * above * (0.6 + 0.8 * drift);

    light = mix(light, POWDER_LIGHT, powderAt(at));

    // Flakes fall in front of everything, a little brighter over the snow.
    light = mix(light, SNOWFALL + 0.5 * moonlit, snowfall(at));
    return REFLECTION * light * smoothstep(1.0, 0.80, sqrt(r2));
}

// Linear light that the tone curve in grade.frag turns into this screen color.
vec3 untone(vec3 screen) {
    vec3 y = pow(screen, vec3(2.2));
    vec3 a = 2.51 - 2.43 * y, b = 0.03 - 0.59 * y;
    return (sqrt(b * b + 0.56 * a * y) - b) / (2.0 * a) / EXPOSURE;
}

// Alpha marks the pupil, except where a highlight or the reflection covers it.
vec4 eyeball(vec2 p, float over, float under, Lids l) {
    vec2 s = p / EYEBALL_RADIUS;
    float r2 = dot(s, s);
    s *= min(1.0, 0.985 / sqrt(max(r2, 1e-6)));
    vec3 ball = vec3(s, sqrt(1.0 - dot(s, s)));

    mat3 turn = gazeMatrix();
    vec3 forward = turn[2];
    vec3 local = ball * turn; // transposed: world to eye

    float rim = IRIS_RADIUS / EYEBALL_RADIUS;
    float rim_z = sqrt(1.0 - rim * rim);
    float cornea_r = rim * 1.58;
    float cornea_z = rim_z - sqrt(cornea_r * cornea_r - rim * rim);

    // Sclera
    float speckle = texture(skin_map, local.xy * 1.3).b - 0.5;
    vec2 q = local.xy / (1.0 + local.z);
    vec2 veins = texture(vein_map, q / (2.0 * VEIN_SPAN) + 0.5).rg;
    float limbus = length(local.xy) / rim;
    vec3 sclera = SCLERA * (0.80 + 0.30 * speckle);
    float corner = smoothstep(0.35, 0.95, abs(p.x) / EYE_HALF_WIDTH);
    sclera = mix(sclera, VEIN_COLOR * 2.4, 0.16 * corner);
    float reach = mix(0.55, 1.0, corner);
    // Under strain the veins swell and darken.
    float swell = 1.0 + FACE_VEINS * strain;
    reach = mix(reach, 1.0, 0.7 * strain);
    sclera = mix(sclera, VEIN_COLOR * 1.7 / swell, clamp(veins.g * 0.62 * reach * swell, 0.0, 1.0));
    sclera = mix(sclera, VEIN_COLOR * 0.80 / swell, clamp(veins.r * 0.95 * reach * swell, 0.0, 0.85 + 0.10 * strain));

    float facing = dot(ball, KEY);
    vec3 lit = KEY_COLOR * pow(clamp((facing + 0.28) / 1.28, 0.0, 1.0), 1.7) * 0.55;
    lit += FILL_COLOR * (0.8 + 0.5 * ball.z);
    vec3 c = sclera * lit;

    // Iris seen through the refracting cornea.
    vec3 centre = forward * cornea_z;
    vec2 off = ball.xy - centre.xy;
    float inside = cornea_r * cornea_r - dot(p / EYEBALL_RADIUS - centre.xy, p / EYEBALL_RADIUS - centre.xy);
    vec3 surface = ball;
    float dome = 0.0;
    float hole = 0.0;
    float glint = 0.0;
    vec3 image = vec3(0.0);
    if (inside > 0.0) {
        vec3 hit = vec3(p / EYEBALL_RADIUS, centre.z + sqrt(inside));
        vec3 n = (hit - centre) / cornea_r;
        float height = dot(hit, forward);
        dome = smoothstep(rim_z - 0.012, rim_z + 0.022, height);
        surface = normalize(mix(ball, n, dome));
        vec3 ray = refract(vec3(0.0, 0.0, -1.0), n, 1.0 / 1.336);
        float plane = rim_z - 0.030;
        float travel = (plane - height) / dot(ray, forward);
        vec2 iq = ((hit + ray * travel) * turn).xy / (rim * 1.02);
        vec4 iris = irisColor(iq, KEY * turn);
        glint = GLINT * glintShape(iq);
        // Limbus: a soft dark transition instead of a hard edge.
        float cover = 1.0 - smoothstep(0.94, 1.03, limbus + 0.008 * sin(9.0 * atan(q.y, q.x)));
        c = mix(c, iris.rgb * (KEY_COLOR * 0.80 + FILL_COLOR), cover);
        hole = iris.a * cover;
        if (hole > 0.0) image = hole * reflectionAt(iq);
    }
    c *= 1.0 - 0.45 * exp(-pow((limbus - 1.01) / 0.050, 2.0));

    // Lids and lashes shade the ball; the shadow is deeper at the top.
    float shade = 1.0 - 0.93 * exp(-max(over, 0.0) / 0.040);
    shade *= 1.0 - LID_SHADOW * smoothstep(0.21, 0.03, over);
    shade *= 1.0 - 0.55 * exp(-max(under, 0.0) / 0.032);
    // The ball turns away from the viewer towards the corners.
    shade *= mix(1.0 - BALL_DEPTH, 1.0, smoothstep(0.30, 0.97, ball.z));
    shade *= 1.0 - 0.55 * smoothstep(0.55, 1.0, abs(p.x) / EYE_HALF_WIDTH);
    // The inner corner is shallow, so its shadow stays lighter.
    shade = mix(shade, pow(shade, 0.40), 0.75 * smoothstep(-0.32, -0.47, p.x));
    // Shadows are bluer than the lit side.
    c *= pow(vec3(shade), vec3(1.09, 1.02, 0.95));

    // Tear film: tiny ripples break the reflection up outside the cornea.
    vec2 grain = vec2(texture(skin_map, local.xy * 0.9).b, texture(skin_map, local.yx * 0.9 + 0.37).b) - 0.5;
    vec3 wet = normalize(surface + vec3(grain, 0.0) * mix(0.16, 0.006, dome));
    vec3 mirror = reflect(vec3(0.0, 0.0, -1.0), wet);
    float gloss = fresnel(wet.z) * smoothstep(0.0, 0.050, over);
    vec4 seen = room(mirror, mix(0.16, 0.022, dome));
    vec3 shine = seen.rgb * mix(0.07, 1.0, dome) + vec3(0.80, 0.92, 1.0) * seen.a * 0.07 * (1.0 - dome);
    c += shine * gloss * (1.0 - hole);
    float cover = smoothstep(0.0, 0.05, max(image.r, image.b));
    c = mix(c, untone(image), cover);
    hole *= 1.0 - cover;
    // The highlight is the top layer: it covers the iris and the pupil alike.
    glint *= dome * smoothstep(0.0, 0.050, over);
    c = mix(c, GLINT_COLOR, glint);
    return vec4(c, hole * (1.0 - glint));
}

float fleshLumps(vec2 p) {
    return textureLod(skin_map, p * 3.1, 3.0).b + 0.6 * textureLod(skin_map, p * 6.7 + 0.4, 3.0).b - 0.8;
}

float wetSpot(vec2 d, float slant, vec2 radius) {
    d = vec2(cos(slant) * d.x - sin(slant) * d.y, sin(slant) * d.x + cos(slant) * d.y) / radius;
    return exp(-dot(d, d));
}

// Fleshy corner with the tear duct. Returns color and coverage.
vec4 innerCorner(vec2 p, float over, float under) {
    vec2 d = p - vec2(-0.520, 0.037);
    // It fills the wedge between the lids: a low dome with small bumps.
    const float e = 0.002;
    float lump = fleshLumps(p);
    vec2 slope = vec2(fleshLumps(p + vec2(e, 0.0)) - lump, fleshLumps(p + vec2(0.0, e)) - lump) / e;
    float edge = d.x - 0.030 + 8.0 * d.y * d.y + 0.020 * lump;
    float cover = smoothstep(0.014, -0.012, edge);

    vec3 n = normalize(vec3(d * vec2(9.0, 15.0) - slope * 0.015, 1.0));
    float diffuse = clamp(dot(n, KEY) * 0.8 + 0.2, 0.0, 1.0);
    vec3 flesh = FLESH * (1.0 + 0.5 * lump) * (KEY_COLOR * diffuse * 0.26 + FILL_COLOR);
    flesh *= 1.0 - 0.55 * exp(-max(min(over, under), 0.0) / 0.006);
    flesh *= CARUNCLE_LIGHT;
    // One small soft wet glint.
    flesh += vec3(0.75, 0.90, 1.0) * 0.13 * wetSpot(d - vec2(0.001, -0.012), 0.9, vec2(0.0065, 0.0035));
    return vec4(flesh, cover);
}

// One uneven fold of the lowered lid: place runs from the lashes to the crease.
float lidFold(float x, float place, float at, float from, float to) {
    float wave = textureLod(skin_map, vec2(x * 0.35, at), 5.0).b - 0.5;
    float detail = textureLod(skin_map, vec2(x * 1.1, at + 0.3), 4.0).b;
    float off = place - at - 0.30 * wave - 0.05 * detail;
    float ends = smoothstep(from, from + 0.18, x) * smoothstep(to, to - 0.18, x);
    return exp(-pow(off / 0.022, 2.0)) * ends * mix(0.50, 1.0, smoothstep(0.35, 0.60, detail));
}

float lidFolds(vec2 p, float above, float fold) {
    float place = above / max(above - fold, 0.02);
    return lidFold(p.x, place, 0.28, -0.44, 0.30) + lidFold(p.x, place, 0.52, -0.34, 0.46)
         + 0.8 * lidFold(p.x, place, 0.76, -0.40, 0.28);
}

// Strained skin is drawn to the eye and crawls when the lids move.
// Returns the place on the relaxed face that this point shows.
vec2 relaxed(vec2 p) {
    float tight = strain * (0.65 + 0.35 * squint);
    return p * (1.0 + FACE_PULL * tight * exp(-dot(p, p) / 0.45));
}

float ridge(float d, float width) {
    return exp(-d * d / (width * width));
}

// Folds that appear only under strain: below the eye, above the lid, crow's feet.
float strainFolds(vec2 p, float above, float below, float fold, float soft) {
    float uneven = smoothstep(0.30, 0.62, textureLod(skin_map, p * vec2(1.1, 2.3) + 0.4, 4.0).b);
    float folds = 0.0;
    if (above > 0.0) {
        folds += 0.8 * ridge(fold - 0.045 - 0.10 * soft, 0.0075);
        folds += 0.6 * ridge(fold - 0.098 - 0.14 * soft + 0.04 * p.x, 0.0090);
    } else {
        folds += ridge(below - 0.058 - 0.08 * soft - 0.03 * p.x, 0.0060);
        folds += 0.8 * ridge(below - 0.112 - 0.12 * soft + 0.05 * p.x, 0.0085);
        folds += 0.5 * ridge(below - 0.195 - 0.16 * soft + 0.12 * p.x, 0.0110);
    }
    folds *= mix(0.35, 1.0, uneven) * exp(-pow(abs(p.x) / 0.56, 6.0));
    vec2 fan = p - vec2(EYE_HALF_WIDTH * 0.95, -EYE_TILT);
    float dist = length(fan), turn = atan(fan.y, fan.x);
    float feet = smoothstep(0.045, 0.120, dist) * smoothstep(0.32, 0.14, dist) * smoothstep(1.25, 0.85, abs(turn));
    folds += feet * pow(0.5 + 0.5 * sin(turn * 11.0 + soft * 14.0 + 0.6), 7.0);
    return strain * min(folds, 1.0);
}

float skinHeight(vec2 p) {
    Lids l = lidsAt(p.x);
    float above = l.top - p.y, below = p.y - l.bottom, fold = l.crease - p.y;
    float skin_fold = 0.0;
    p = relaxed(p);
    vec3 grain = texture(skin_map, p * vec2(4.3, 5.0)).rgb;
    float soft = textureLod(skin_map, p * 0.45 + 0.2, 5.0).b - 0.5; // smooth waves only
    float w = l.wide;
    if (strain > 0.0) {
        skin_fold = strainFolds(p, above, below, fold, soft);
        // Folds gather closer to the lid.
        below *= 1.0 + 0.30 * strain * (0.65 + 0.35 * squint) * step(0.0, below);
    }

    // Brow bone, cheek, nose and the lids stretched over the ball.
    float h = 0.13 * smoothstep(0.16, 0.52, -p.y) + 0.05 * smoothstep(0.20, 0.55, p.y);
    h += 0.20 * smoothstep(0.52, 0.98, -p.x);
    h += 0.20 * exp(-dot(p, p) * 3.6);
    // The cornea pushes the closed or half-closed lid forward.
    vec2 bulge = p - sin(gaze) * EYEBALL_RADIUS;
    h += 0.016 * exp(-dot(bulge, bulge) / 0.030) * w * step(0.0, above);

    if (above > 0.0) {
        // The iris stands out under the thin skin of the lowered lid.
        h += 0.026 * blink * w * exp(-pow(length(bulge) / 0.165, 3.0));
        h -= 0.0022 * blink * w * lidFolds(p, above, fold);
        h -= 0.016 * exp(-above / 0.009) * w;
        // The main crease smooths out while the lid is stretched.
        h -= 0.026 * (1.0 - min(0.85 * blink, 0.55)) * w * exp(-abs(fold + 0.004 * soft) / (0.0075 + 0.010 * blink));
        h += 0.026 * (1.0 - 0.95 * blink) * w * smoothstep(-0.002 - 0.05 * blink, 0.060 + 0.05 * blink, fold);
        // A second, weaker crease and fine folds of the lid.
        h -= 0.0022 * w * exp(-abs(fold - 0.040 - 0.09 * soft - 0.02 * p.x) / 0.008);
        float lines = sin(fold * 520.0 + soft * 16.0 + p.x * 9.0);
        h += 0.00045 * lines * w * smoothstep(0.09, 0.0, abs(fold));
    } else {
        h -= 0.012 * exp(-max(below - 0.012, 0.0) / 0.007) * w;
        h += 0.011 * (1.0 + 0.8 * strain) * w * exp(-pow((below - 0.040) / 0.022, 2.0));
        h -= 0.0075 * (1.0 + 1.2 * strain) * w * exp(-pow((below - 0.082 - 0.06 * soft - 0.02 * p.x) / 0.010, 2.0));
        h -= 0.020 * (1.0 + 0.7 * strain) * w * exp(-pow((below - 0.150 + 0.10 * p.x) / 0.036, 2.0));
        float lines = sin((below + 0.10 * p.x) * 330.0 + soft * 22.0);
        h += 0.00055 * lines * w * smoothstep(0.01, 0.04, below) * smoothstep(0.17, 0.07, below);
    }
    // Lines fan out from the outer corner.
    vec2 fan = p - vec2(EYE_HALF_WIDTH * 0.97, -EYE_TILT);
    float dist = length(fan), turn = atan(fan.y, fan.x);
    float feet = exp(-pow((dist - 0.13) / 0.075, 2.0)) * smoothstep(0.0, 0.05, fan.x);
    h -= 0.0030 * feet * pow(0.5 + 0.5 * sin(turn * 9.0 + soft * 26.0 + 1.2), 4.0);

    h -= 0.0075 * skin_fold;
    h += 0.00030 * grain.r - 0.0008 * grain.g + 0.007 * soft;
    return h;
}

vec3 skin(vec2 p, float above, float below, Lids l) {
    float e = 0.0011;
    float h = skinHeight(p);
    vec2 slope = vec2(skinHeight(p + vec2(e, 0.0)) - h, skinHeight(p + vec2(0.0, e)) - h) / e;
    vec3 n = normalize(vec3(-slope * 1.15, 1.0));
    vec2 place = p;
    p = relaxed(p);

    float mottle = texture(skin_map, p * 0.8 + 0.6).b - 0.5;
    float pores = texture(skin_map, p * vec2(4.3, 5.0)).g;
    vec3 base = SKIN * (1.0 + 0.55 * mottle) * (1.0 - 0.22 * pores);
    // Bruised, sunken look around the eye.
    float ring = exp(-pow(max(above, below) / 0.17, 2.0));
    base = mix(base, SKIN_DARK, 0.70 * ring);

    // Veins show faintly through the thin skin.
    vec2 veins = texture(vein_map, p * 0.42 + vec2(0.47, 0.50)).rg;
    base = mix(base, VEIN_COLOR * 1.3, clamp(0.30 * veins.r + 0.42 * veins.g, 0.0, 1.0) * (0.35 + 0.65 * ring));

    // The lid itself is thin, darker and full of small vessels.
    float lid = above > 0.0 ? smoothstep(0.004 + 0.09 * blink, -0.004 - 0.09 * blink, l.crease - p.y) * l.wide : 0.0;
    base *= 1.0 - 0.45 * lid - 0.25 * lid * blink * (0.5 + mottle);
    vec2 vessels = texture(vein_map, p * 0.62 + vec2(0.30, 0.44)).rg;
    base = mix(base, VEIN_COLOR * 0.8, lid * clamp(0.45 * vessels.r + 0.5 * vessels.g, 0.0, 1.0));

    p = place;
    float facing = dot(n, KEY);
    float diffuse = pow(clamp((facing + 0.18) / 1.18, 0.0, 1.0), 1.5);
    vec3 c = base * (KEY_COLOR * diffuse + FILL_COLOR * (0.55 + 0.45 * n.z));

    // The ball shows through the lowered lid: light in the middle, dark at the sides.
    float lowered = blink * l.wide * step(0.0, above) * smoothstep(0.24, -0.02, l.crease - p.y);
    float round_light = 1.70 - 1.30 * smoothstep(0.0, 1.0, length((p - vec2(0.02, 0.01)) / vec2(0.44, 0.30)));
    // A soft hollow rings the iris.
    float iris_ring = length(p - sin(gaze) * EYEBALL_RADIUS) - 0.200;
    round_light *= 1.0 - 0.30 * exp(-pow(iris_ring / 0.040, 2.0));
    c *= mix(1.0, round_light, lowered);
    c *= 1.0 - 0.65 * lowered * min(lidFolds(p, above, l.crease - p.y), 1.0);
    // The turned lashes shade the lower lid.
    float shade = smoothstep(0.55, 1.0, blink) * l.wide * step(above, 0.0);
    c *= 1.0 - 0.55 * shade * exp(-pow(max(below, 0.0) / 0.060, 2.0));

    // Oily sheen, broken up by the relief.
    vec3 mid = normalize(KEY + vec3(0.0, 0.0, 1.0));
    float sheen = pow(max(dot(n, mid), 0.0), 26.0) * 0.050 + pow(max(dot(n, mid), 0.0), 110.0) * 0.075;
    c += KEY_COLOR * sheen * (1.0 - 0.55 * lid);

    float fold = l.crease - p.y;
    if (above > 0.0) c *= 1.0 - 0.72 * (1.0 - min(0.80 * blink, 0.40)) * l.wide * exp(-abs(fold) / (0.0085 + 0.012 * blink));
    if (above > 0.0) c *= 1.0 - 0.85 * exp(-above / 0.0065) * smoothstep(0.0, 0.25, l.wide);

    if (strain > 0.0) {
        float soft = textureLod(skin_map, relaxed(p) * 0.45 + 0.2, 5.0).b - 0.5;
        c *= 1.0 - 0.45 * strainFolds(relaxed(p), above, below, fold, soft);
    }

    // Deeper shadow around the eye.
    float near_eye = max(max(above, below), 0.0);
    c *= 1.0 - EYE_SHADE * smoothstep(0.0, 0.05, near_eye) * exp(-pow(near_eye / 0.16, 2.0));

    // The face sinks into darkness.
    float r = length((p - vec2(0.05, -0.02)) / vec2(0.95, 0.60)) + 0.20 * mottle;
    return c * pow(1.0 - smoothstep(0.20, 1.10, r), 1.8);
}

void main() {
    vec2 p = (gl_FragCoord.xy - 0.5 * size) / size.y;
    p.y = -p.y;
    p = p / camera.z + camera.xy;
    float px = 1.0 / (size.y * camera.z);

    Lids l = lidsAt(p.x), next = lidsAt(p.x + 0.002);
    float over = (p.y - l.top) * slopeScale(l.top, next.top, 0.002);
    float under = (l.bottom - p.y) * slopeScale(l.bottom, next.bottom, 0.002);

    // The lower lid has a visible wet margin.
    float margin = 0.0125 * smoothstep(0.0, 0.45, l.wide) * (1.0 - 0.7 * blink);
    float depth = openDepth(over, under);
    float open = smoothstep(-0.7 * px, 0.7 * px, depth);
    open *= step(0.001, l.wide); // the lids meet at the corners

    vec3 c = vec3(0.0);
    float hole = 0.0;
    if (open < 1.0) {
        c = skin(p, -over, -under - margin, l);
        if (min(over, under) > 0.0) c *= 1.0 - 0.75 * exp(min(depth, 0.0) / 0.006);
        if (under < 0.0 && margin > 1e-4) {
            float m = clamp(-under / margin, 0.0, 1.0);
            float grain = texture(skin_map, vec2(p.x * 3.0, m * 0.05)).b;
            vec3 rim = FLESH * (KEY_COLOR * (0.20 + 0.20 * m) + FILL_COLOR);
            float shine = exp(-pow((m - 0.42) / 0.16, 2.0)) * smoothstep(0.35, 0.85, grain);
            rim += KEY_COLOR * 0.30 * shine * l.wide;
            rim *= 1.0 - 0.45 * smoothstep(0.45, 1.0, abs(p.x) / EYE_HALF_WIDTH);
            c = mix(rim, c, smoothstep(0.80, 1.15, -under / margin));
        }
    }
    if (open > 0.0) {
        vec4 seen = eyeball(p, over, under, l);
        vec3 ball = seen.rgb;
        vec4 flesh = innerCorner(p, over, under);
        ball = mix(ball, flesh.rgb, flesh.a);
        hole = seen.a * (1.0 - flesh.a);
        // Tears collect along the lower lid and catch the light.
        float broken = textureLod(skin_map, vec2(p.x * 5.0, 0.31), 4.0).b;
        float line = exp(-pow((under - 0.0042) / 0.0019, 2.0));
        // Uneven strength, or the pieces look like a dashed line.
        float uneven = textureLod(skin_map, vec2(p.x * 1.9, 0.67), 4.0).b;
        line *= mix(0.15, 1.0, smoothstep(0.38, 0.62, uneven)) * (1.0 - 0.7 * blink);
        line *= smoothstep(0.50, 0.62, broken) * smoothstep(0.1, 0.5, l.wide);
        hole *= 1.0 - min(line, 1.0);
        ball += KEY_COLOR * line * TEAR_LIGHT * (0.8 + 0.2 * smoothstep(-0.3, 0.35, p.x));
        ball *= mix(0.55, 1.0, smoothstep(0.0, 0.0022, under));
        c = mix(c, ball, open);
    }
    // Alpha: 0 is skin, 1 is the eye, 2 is the pupil.
    color = vec4(max(c, 0.0), open * (1.0 + hole));
}
