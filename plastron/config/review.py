"""Planning and review (stage 7): shot status, notes, framing guides, speed
playback, temp sounds, board view.
"""

# Shot status: a colour tag per panel (also the clip's colour on the timeline).
#   id, label, timeline colour tag (Blender's COLOR_01..09), swatch colour
STATUS = [
    ("SKETCH",   "Sketch",   'COLOR_09', "#9a9893"),
    ("BLOCKING", "Blocking", 'COLOR_03', "#e2c044"),
    ("ANIMATED", "Animated", 'COLOR_05', "#4d73b1"),
    ("FINAL",    "Final",    'COLOR_04', "#5aa55a"),
]
STATUS_DEFAULT = "SKETCH"

# Framing guides on the canvas (toggled in the options bar's Guides menu,
# remembered). Safe areas are fractions of the frame (centred).
GUIDES = [
    # id,        label
    ("THIRDS",   "Rule of thirds"),
    ("SAFE",     "YouTube safe areas"),
    ("SHORT",    "9:16 (Shorts)"),
]
SAFE_AREAS = [("Action safe", 0.93), ("Title safe", 0.90)]
GUIDE_COLOR = "#ffffff88"
SHORT_COLOR = "#de7520cc"

# Speed playback (timeline header): play the animatic faster with the voice
# at its normal pitch (the sound is time-stretched, the picture plays at
# fps x speed; everything is put back when playback stops).
SPEEDS = (1.0, 1.5, 2.0)
SPEED_CHUNK_SECONDS = 6      # sound mixed this much at a time (project seconds), a piece ahead
                             # while it plays (mixing a whole hour first took minutes)
SPEED_FEED_BUDGET = 0.15     # s: the most sound mixing done in one go while playing (then Blender gets a turn)

# Temp sounds (timeline header: Sounds): placeholder effects from a folder
# in Plastron's settings ("plastron_sounds/", subfolders = tags). Added at the
# playhead on this track, coloured and named so they're easy to find and
# replace later.
TEMP_SOUND_TRACK = "Temp Sounds"
TEMP_SOUND_PREFIX = "TEMP "
TEMP_SOUND_COLOR = 'COLOR_07'
SOUND_TYPES = (".wav", ".mp3", ".ogg", ".flac", ".aif", ".aiff", ".m4a")

# Board view (timeline header: Board): the panels as a grid of cards; drag a
# card to reorder (the panels close up in the new order), click one to go to
# it, double-click to go back to the timeline there.
BOARD = {
    "card_w": 190,          # card width in pixels (100 % UI scale); height follows 16:9
    "gap": 14,
    "caption": 34,          # room under each picture for the name / length / note
    "back": "#09201cff",    # board background (covers the timeline)
    "card": "#14302eff",
    "drop": "#de7520ff",    # where a dragged card will land
    "text": "#d6e2e0ff",
    "text_dim": "#83a4a0ff",
}

# Versions (Panel panel): keep the drawing as a version and carry on with a
# copy; flip between versions; Compare shows a kept version faintly over the
# current one.
COMPARE_ALPHA = 0.4
