<div align="center">

# Glacier Eye

**A cold ASCII eye that follows your cursor, with a winter forest in its pupil.**

![Python](https://img.shields.io/badge/Python-3.12+-1b4f8f?style=flat-square&logo=python&logoColor=white)
![OpenGL](https://img.shields.io/badge/OpenGL-3.3-2f7fd0?style=flat-square&logo=opengl&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-4fa3e3?style=flat-square)
[![License: MIT](https://img.shields.io/badge/License-MIT-9ccbfa?style=flat-square)](LICENSE)

![The eye opens, looks around, freezes and breaks the frost](assets/glacier-eye.gif)

</div>

The eye is drawn as a realistic one first, then rebuilt from small ASCII symbols. Everything runs in real time in Python, ModernGL shaders and pygame-ce, at 120 FPS in 2560×1440 on a laptop GPU.

## Look into the pupil

![Snow slides off a fir in the forest inside the pupil](assets/forest.gif)

The pupil reflects a forest at night, as if someone stood in front of the eye. The view moves with the gaze: look to the sides for the trees, down for the snow, up for the dark. Snow always falls there, gusts of wind carry it aside, a moonbeam wanders between the trunks, and now and then snow slides off a fir.

## It behaves

| It watches | It freezes | It breaks |
| :---: | :---: | :---: |
| ![The eye looks to the side](assets/gaze.jpg) | ![Frost around the eye](assets/frost.jpg) | ![A glitch tears the picture](assets/fit.jpg) |
| The gaze follows the cursor on a smooth spring, even outside the window | Frost grows from the edges while the mouse is still and melts when it moves | Every 40 to 90 seconds a short fit tears the picture and shatters the frost |

- Leave the mouse alone for three seconds and the eye looks around as if searching. Sometimes it stops and stares at you while the pupil slowly widens.
- Move the mouse and it turns to the cursor half a second later.
- The pupil widens a little when the cursor comes close.
- After a fit the eye freezes, stares at you, and the face slowly relaxes.

## Run

You need Windows, Python 3.12 or later and a GPU with OpenGL 3.3.

```powershell
git clone https://github.com/mar7jane/glacier-eye.git
cd glacier-eye
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --fullscreen
```

Leave out `--fullscreen` to start in a window. If `py` picks an older Python, name the version you have: `py -3.12 -m venv .venv`. `py -0` lists them.

## Controls

| Input | Action |
| --- | --- |
| Move the mouse | Guide the gaze, even outside the window |
| Left click | Blink |
| G | Trigger a glitch |
| X | Trigger a fit of madness |
| V | Play a ten second scene for a video. The eye closes first, start the video when it opens |
| F | Toggle fullscreen |
| S | Save a screenshot to `screenshots/` |
| Esc | Quit |

![Fullscreen frame](assets/fullscreen.jpg)

## Performance

One frame is drawn per monitor refresh. Measured on a Core i5-11400H and GeForce RTX 3050 Laptop with a 120 Hz monitor:

| Mode | Average FPS | 1% low | Longest frame |
| --- | --- | --- | --- |
| Window, 1280×720 | 120.0 | 118.6 | 8.5 ms |
| Fullscreen, 2560×1440 | 120.0 | 118.0 | 8.6 ms |
| Fullscreen, nonstop fits and full frost | 120.0 | 118.4 | 8.9 ms |

Run `main.py --bench 12 --fullscreen` to measure your machine. The benchmark moves the cursor itself. If the GPU is too slow, lower `RENDER_SCALE` in `config.py`.

## Settings

Colors and all parameters are in `config.py`.

<details>
<summary>Good places to start</summary>

| Setting | Effect |
| --- | --- |
| `GRID_ROWS` | Fewer rows give larger symbols |
| `SPRING_HZ` | How quickly the eye follows the cursor |
| `CALM_DELAY`, `WANDER_*`, `LEFT_*`, `STARE_*` | What the eye does while the mouse is still |
| `MADNESS_*` | How often fits happen, how long and how strong they are |
| `BLINK_INTERVAL` | Pause between blinks |
| `FACE_*` | How the lids and skin tense up during a fit |
| `FROST_*`, `LASH_FROST`, `STEAM*` | Growth and look of the frost, puffs of steam |
| `REFLECTION_*`, `TREE_LIGHT`, `SKY_GLOW`, `FOREST_PAN`, `MIST*`, `SNOW*`, `BEAM_*`, `POWDER_*` | The winter forest in the pupil: brightness, mist, snowfall, wind, moonbeam and snow sliding off the firs |
| `SHOW_*` | Timeline of the scene for a video |
| `MUTATE_CALM`, `MUTATE_LIVELY` | How often symbols change |
| `FLICKER`, `IRIS_WAVE` | Glimmer of single signs, waves of light over the iris |
| `BLOOM`, `VIGNETTE`, `SCANLINES` | Effect strength |
| `TEAR_*` | Height, shift and symbols of the torn bands |
| `GLITCH_INTERVAL` | Pause between random glitches, in seconds |
| `RENDER_SCALE` | Lower it if the GPU is too slow |
| `HIGH_PRIORITY` | Run with high process priority for steadier frames |

</details>

## How it works

Every pixel of the eye is computed in shaders, Python only moves it. NumPy and OpenCV draw the textures at startup. The forest is modeled in 3D and rendered into a picture once, the mist, the snow and the light are added live. The last passes split the frame into cells and pick a symbol for each one.

<details>
<summary>Files</summary>

| File | Role |
| --- | --- |
| `behavior.py` | Calm wandering and fits of madness |
| `show.py` | Ten second scene for a video |
| `cold.py`, `shaders/frost.glsl` | Growth of the frost, steam |
| `reflection.py`, `panorama.py` | The winter forest in the pupil: view, far trees, loading of the picture |
| `bake.py`, `shaders/bake.frag` | 3D snow, trees, dry grass and a fallen branch. `python bake.py` renders them into `assets` in about half a minute, needed only after changing them |
| `shaders/shards.*` | Splinters of broken frost |
| `motion.py` | Gaze spring, blinking, pupil |
| `textures.py` | Iris, vein, skin, cloud and frost textures, built once at startup |
| `eye.py` | Sends the eye and lashes to the GPU |
| `shaders/eye.frag` | Eyeball, cornea, iris, tear film, skin |
| `shaders/lids.glsl`, `lashes.*` | Lid shape and lashes |
| `shaders/grade.frag`, `blur.frag` | Glow, clouds, tone, glitch colors |
| `shaders/cells.frag`, `present.frag` | Turn the picture into symbols |
| `glyphs.py` | Draws the symbol atlas |
| `effects.py` | Glitch timing |
| `display.py`, `gpu.py` | Order of GPU passes and ModernGL helpers |
| `pacing.py` | Waits for the monitor refresh, measures frame times |
| `main.py` | Window, input, main loop |

</details>

## Credits

The idea was inspired by [Crimson Eye](https://github.com/liamk900/crimson-eye). The code is written from scratch.

Released under the [MIT license](LICENSE).
