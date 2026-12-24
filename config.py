"""Glacier Eye settings. Colors are (R, G, B)."""


def _hex(code: str) -> tuple[int, int, int]:
    code = code.lstrip("#")
    return tuple(int(code[i : i + 2], 16) for i in (0, 2, 4))


# Palette
BACKGROUND = _hex("#02050C")
FROST = _hex("#9CCBFA")
REFLECTION = _hex("#A6CCFA")
NOISE_DARK = _hex("#0B2A5B")
NOISE_LIGHT = _hex("#3D7FBF")
IRIS_BASE = _hex("#2F5F96")
IRIS_ICE = _hex("#4FC3F7")
IRIS_VEIN = _hex("#CFF4FF")
SCLERA = _hex("#CEDAE8")
VEIN_COLOR = _hex("#27396A")
SKIN = _hex("#99ACC4")
SKIN_DARK = _hex("#43536F")  # sunken area around the eye
FLESH = _hex("#7988A4")  # inner corner and lid margin

# Window
TITLE = "Glacier Eye"
WINDOW_SIZE = (1280, 720)
TARGET_FPS = 60  # used when the monitor refresh is unavailable
HIGH_PRIORITY = True  # fewer hitches when the system is busy
RENDER_SCALE = 1.0  # lower it if the GPU cannot keep up
SCREENSHOT_DIR = "screenshots"

# Eye geometry, in window heights
EYEBALL_RADIUS = 0.60
IRIS_RADIUS = 0.222
EYE_HALF_WIDTH = 0.60  # center to corner
EYE_TILT = 0.028  # outer corner sits slightly higher
LID_UPPER = 0.200  # above the eye axis
LID_LOWER = 0.195  # below the eye axis
LASHES_UPPER = 210
LASHES_LOWER = 110

# Tracking
# The eye sits behind the screen and looks at a point on it.
# A smaller depth makes it turn further.
GAZE_DEPTH = 0.80  # window heights
GAZE_MAX_DEG = (36.0, 16.0)  # horizontal and vertical limits
SPRING_HZ = 1.5  # lower is slower
SPRING_DAMPING = 0.95  # almost no overshoot

# Calm: without mouse movement the eye looks around on its own. Times in seconds
IDLE_WAKE_PIXELS = 3  # smaller moves are ignored
CALM_DELAY = 3.0
WAKE_DELAY = 0.5  # the eye notices the mouse this much later
WANDER_REACH = 0.75  # share of the largest turn
WANDER_HZ = 0.8  # softer than following the cursor
WANDER_TRAVEL = 0.9  # time to reach the next point
WANDER_PAUSE = (1.0, 4.0)
LEFT_CHANCE = 0.15  # how often it lingers on the left
LEFT_REACH = (0.80, 0.95)
LEFT_TIME = (8.0, 14.0)
STARE_CHANCE = 0.15  # how often the next point is the viewer
STARE_TIME = (6.0, 11.0)
STARE_PUPIL = 0.50  # in iris radii
STARE_PUPIL_HZ = 0.10

# Madness: a rare fit, then a frozen stare at the viewer. Times in seconds
MADNESS_INTERVAL = (40.0, 90.0)
MADNESS_LENGTH = (2.0, 3.0)
MADNESS_RISE = 0.6  # how gradually it starts
MADNESS_FALL = 0.4  # and fades out
MADNESS_FREEZE = 1.0  # stare at the viewer afterwards
MADNESS_DART = (0.07, 0.24)  # between jerks of the gaze
MADNESS_REACH = 0.95
MADNESS_HZ = 6.0  # speed of the jerks
MADNESS_PUPIL = (0.23, 0.50)  # in iris radii
MADNESS_PUPIL_STEP = (0.18, 0.40)  # between narrow and wide
MADNESS_PUPIL_HZ = 2.5
MADNESS_BLINK = (0.25, 0.60)  # between blinks
MADNESS_BLINK_STRETCH = 0.7  # below 1 is faster
MADNESS_TWITCH = 0.22  # how far the trembling lid drops
MADNESS_TWITCH_HZ = 7.0
MADNESS_GLITCH = 1.8  # strength compared to a usual glitch
MADNESS_SWAP = 0.35  # share of replaced symbols

# Blinking, in seconds
BLINK_CLOSE = 0.10
BLINK_HOLD = 0.04
BLINK_OPEN = 0.20
BLINK_INTERVAL = (9.0, 20.0)
BLINK_CALM_STRETCH = 2.5  # calm blinks last longer
BLINK_DIP_DEG = 1.5  # the eye dips under the lid

# Muscles around the eye during a fit. Times in seconds
FACE_SPASM = (0.14, 0.42)  # between wide open and clenched
FACE_HZ = 4.5  # speed of the lids
FACE_WIDE = 0.085  # how far the upper lid jumps up, window heights
FACE_SQUINT = 0.50  # share of the opening lost when clenched
FACE_QUIVER = 0.006  # tremble of the lower lid, window heights
FACE_QUIVER_HZ = 9.0
FACE_PULL = 0.16  # how far the skin is drawn to the eye
FACE_VEINS = 0.8  # how much darker the veins get
FACE_RELAX = 1.0  # the face lets go this long after the fit
FACE_STARE_WIDE = 0.35  # lids stay this wide during the final stare
FACE_RELEASE_HZ = 0.8  # then return slowly

# Pupil, in iris radii
PUPIL_MIN = 0.32
PUPIL_MAX = 0.46
PUPIL_NEAR = 0.10  # widest when the cursor is closer, window heights
PUPIL_FAR = 0.75  # smallest when farther
PUPIL_HZ = 0.25
PUPIL_DAMPING = 0.95

# Symbols
GRID_ROWS = 160
CELL_MIN = 7  # pixels; smaller symbols are unreadable
CELL_ASPECT = 0.667  # width to height
FONT_FILES = ("consolab.ttf", "consola.ttf", "courbd.ttf", "lucon.ttf")
CHARS_NOISE = " .'`,:;-~=+<>^*!?/|ilrcvxz17tfjLJ0234569abdeEFXZ"
CHARS_IRIS = ".:/\\|!()<>*+xXvVyYkKzZtfw7%&#$WMNHR8"
CHARS_WHITE = ".,:;~-=+*ocsuae0369OCSUQDGB8&%#@MNW"
GLYPH_LEVELS = 20
GLYPH_VARIANTS = 6  # symbols per brightness level
LEVEL_GAMMA = 0.80
IRIS_MIN_BLUE = 0.45  # brighter saturated cells count as iris
MUTATE_CALM = 0.10  # symbol swaps per second: most cells are near this
MUTATE_LIVELY = 0.90  # and a few are near this
MUTATE_FADE = 0.25  # seconds, the old symbol melts into the new one
FLICKER = 0.16  # how much single signs brighten and dim
FILL_DARK = 0.10  # light between the strokes
FILL_BRIGHT = 0.36
FILL_EYE = 0.38  # the same inside the eye
KEEP_DETAIL = 1.4  # inside the eye; above 1 exaggerates details
FILL_IRIS = 0.28
KEEP_IRIS = 1.15
IRIS_LIGHT = 1.22
IRIS_DENSITY = 0.78  # lower picks lighter, more separate signs
LASH_INK = 0.17  # light of the signs on lashes
INK_GAIN_MAX = 2.3  # how much ink may outshine its cell
DETAIL = 1.4  # local contrast for fibers and veins

# Frost and steam. Times in seconds
FROST_RIM = 0.20  # always stays along the edges of the frame
FROST_DELAY = 1.0  # without mouse movement
FROST_GROW = 36.0  # to reach the eye
FROST_MELT = 2.0
FROST_RETURN = 5.0  # the rim grows back after a fit
FROST_LIGHT = 0.68  # opacity of the crystals
FROST_POWDER = 0.30  # and of the fine powder between them
FROST_SHED = 1.5  # pieces fall off during this time
FROST_FALL = 1.6  # acceleration, window heights
LASH_FROST = 0.30
STEAM_INTERVAL = (25.0, 60.0)
STEAM_LENGTH = (7.0, 11.0)
STEAM = 0.36
EYE_SHADE = 0.24  # extra shadow around the eye

# Winter forest reflected in the pupil
REFLECTION_LIGHT = 0.52  # brightness of the snow on the screen, 1 is white
REFLECTION_PAN = (1.25, 1.15)  # how far a full turn moves the view, in pupil radii
REFLECTION_BEND = 0.50  # how strongly the cornea bends it
TREE_LIGHT = 2.8  # brightness of the moonlit snow on the trees
SKY_GLOW = 0.15  # faint light above the horizon, behind the trees
FOREST_PAN = 0.55  # the far trees move slower than the near ones, 1 is the same speed
MIST = 0.60  # how much it hides the far trunks
MIST_LIGHT = 0.16
SNOWFALL = 0.22  # brightness of the falling flakes
SNOW_DENSITY = 0.48  # share of the places with a flake
SNOW_WIND = 0.16  # speed of a gust
SNOW_GUST_RATE = 0.42  # a gust comes every 6.28 / rate seconds
POWDER_INTERVAL = (8.0, 16.0)  # snow slides off a fir
POWDER_TIME = 3.6  # how long it falls and settles
POWDER_LIGHT = 0.75
BEAM_LIGHT = 0.22  # moonbeam in the mist
BEAM_SNOW = 0.9  # how much brighter the snow under it gets
BEAM_REACH = 1.5  # how far it wanders to the sides
BEAM_PERIOD = 75.0  # seconds there and back

# Scene for a video, key V. Times in seconds from its first frame
SHOW_LENGTH = 10.0
SHOW_LEAD = 1.2  # the eye closes before it starts
SHOW_TAIL = 0.5  # and opens again after the end
SHOW_OPEN = (0.15, 1.25)  # the lids part
SHOW_BLINK = 6.1
SHOW_GAZE = (  # viewer, left, right, viewer
    (0.0, (0.0, 0.0)),
    (2.7, (-0.80, 0.10)),
    (4.2, (0.80, -0.12)),
    (5.9, (0.0, 0.0)),
)
SHOW_GAZE_HZ = 1.0
SHOW_PUPIL = ((0.9, 0.32), (2.6, 0.42), (4.2, 0.36), (6.0, 0.42))  # in iris radii
SHOW_CAMERA = (  # center in screen heights and zoom
    (0.7, (0.0, 0.0, 1.0)),
    (3.2, (-0.07, 0.0, 1.7)),
    (5.4, (0.09, 0.0, 1.7)),
    (7.0, (0.0, 0.0, 1.0)),
)
SHOW_FIT = (7.2, 1.8)  # start and length of the fit
SHOW_FROST = 0.80
SHOW_POWDER = 4.8  # snow falls off the fir on the right
SHOW_BEAM = 2.0  # moment in the period of the moonbeam

# Clouds
CLOUD_STRENGTH = 0.80
CLOUD_SPEED = (5.0, 1.6)

# Picture
EXPOSURE = 1.0
BLOOM = 0.03
BLOOM_THRESHOLD = 0.80
IRIS_GLOW = 8.0  # how much light the brightest fibers spread
IRIS_WAVE = 0.11  # slow waves of light over the iris
GLINT_GLOW = 14.0  # the same for highlights
CORNER_ROUND = 0.045  # how blunt the corners are, window heights
CARUNCLE_LIGHT = 0.48  # flesh in the inner corner, darker than the white of the eye
TEAR_LIGHT = 0.09  # glints of the tear along the lower lid
LID_FOLD_DROP = 0.075  # how far the crease slides down in a blink
LID_SHADOW = 0.80  # soft shadow of the upper lid
BALL_DEPTH = 0.75  # how dark the eyeball gets where it turns away
GLINT = 0.96  # opacity of the main highlight
GLINT_DISTANCE = 0.72  # from the pupil center, in iris radii
GLOW = 1.2  # light on the brightest symbols
HALO = 0.90  # soft light around highlights
GRAIN = 0.018
VIGNETTE = 0.55
SCANLINES = 0.08
ROLL_PERIOD = 7.0  # seconds per sweep
ROLL_STRENGTH = 0.10
GLITCH_INTERVAL = (7.0, 18.0)
GLITCH_LENGTH = (0.28, 0.60)
GLITCH_STEP = 0.050  # seconds between glitch patterns
GLITCH_SPLIT = 0.035  # color offset, window heights
TEAR_HEIGHT = (0.005, 0.080)  # torn bands, window heights
TEAR_SHIFT = 0.10  # how far they slide
TEAR_SPLIT = 0.010  # offset of blue and teal inside them
TEAR_SCRAMBLE = 0.40  # share of bands with random stretched symbols
