"""Single source of truth for all tunable parameters and display constants.

The setup screen (panel.py) builds itself from PARAMS — one slider per entry —
and simulation.py consumes the chosen {key: value} dict.  To add a tunable
parameter you only touch this file; the UI and sim pick it up automatically.
"""

# Each entry: (key, label, min, max, default, is_integer)
PARAMS = [
    ("grid_w",         "Grid width (cells)",        20,  120,  80,  True),
    ("grid_h",         "Grid height (cells)",        20,  100,  60,  True),
    ("start_pop",      "Starting population",        10, 2000, 120,  True),
    ("food_rate",      "Food spawned per tick",       0,   60,  10,  True),
    ("move_cost",      "Health lost per move",        0,   10,   1,  True),
    ("food_gain",      "Health gained per food",      1,   80,  25,  True),
    ("repro_thresh",   "Repro health threshold",     10,  150,  60,  True),
    ("repro_cooldown", "Repro cooldown (ticks)",      0,  200,  30,  True),
    ("max_age_min",    "Max age min (ticks)",        20, 2000, 300,  True),
    ("max_age_max",    "Max age max (ticks)",        20, 2000, 500,  True),
    ("vision",         "Vision range (cells)",        0,   20,   6,  True),
    ("start_health",   "Starting health",            10,  200, 100,  True),
    ("repro_cost",     "Health cost to reproduce",    0,   80,  30,  True),
]


# Food-spawning modes (chosen on the setup screen, stored under key "food_mode").
#   RANDOM — food_rate cells scattered across the whole grid each tick (default).
#   MOUSE  — no automatic spawning; the user paints food by clicking / dragging
#            over the grid in the live window.
FOOD_MODE_RANDOM = "random"
FOOD_MODE_MOUSE = "mouse"
FOOD_MODES = [
    (FOOD_MODE_RANDOM, "Random spawn (food_rate / tick)"),
    (FOOD_MODE_MOUSE,  "Draw with mouse (click / drag)"),
]
FOOD_MODE_DEFAULT = FOOD_MODE_RANDOM


def defaults():
    """The {key: default} dict — handy for headless runs and tests."""
    d = {key: default for (key, _label, _lo, _hi, default, _is_int) in PARAMS}
    d["food_mode"] = FOOD_MODE_DEFAULT
    return d


# Parameters that only take effect at construction and therefore cannot change
# mid-run: you can't resize the grid or alter the initial population of a world
# that is already running.  These are set once on the setup screen; everything
# else is read by World.tick() each step, so the live in-sim panel (controls.py)
# can tweak it on the fly.
STRUCTURAL_KEYS = {"grid_w", "grid_h", "start_pop"}


def live_params():
    """The PARAMS entries that are safe to tweak while the sim is running."""
    return [spec for spec in PARAMS if spec[0] not in STRUCTURAL_KEYS]


# --- Display constants ---
CELL_PIXELS = 10
TARGET_FPS = 30
PANEL_W = 300          # width of the live control panel strip (pixels)

# --- Colour palette (R, G, B) ---
COLOR_BG     = (18, 18, 24)
COLOR_FOOD   = (60, 200, 80)     # green
COLOR_MALE   = (70, 130, 220)    # blue
COLOR_FEMALE = (230, 120, 170)   # pink
COLOR_TEXT   = (235, 235, 235)

# --- Panel / setup-screen UI colours ---
COLOR_PANEL_BG     = (30, 30, 38)
COLOR_SLIDER_TRACK = (70, 70, 85)
COLOR_SLIDER_FILL  = (110, 160, 230)
COLOR_SLIDER_KNOB  = (235, 235, 245)
COLOR_BUTTON       = (80, 170, 110)
COLOR_BUTTON_HOVER = (100, 200, 130)
COLOR_BUTTON_TEXT  = (15, 15, 20)
COLOR_RESET        = (200, 95, 80)
COLOR_RESET_HOVER  = (225, 115, 100)
