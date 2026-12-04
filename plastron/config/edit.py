"""Edit mode: cutting the real video on the same timeline.

The left area is the media bin (Blender's file browser: thumbnails; drag a
file onto the timeline, or select files and press Add to Timeline). Dropped
clips go on the track under the drop; their sound goes on its own track.
"""

# A video's own sound goes on this audio track (made if missing).
VIDEO_SOUND_TRACK = "Video Sound"

# Footage and panels never share a track: footage meant for a track with
# panels on it (e.g. dropped on "Panels") goes on this video track instead
# (made if missing, on top).
VIDEO_TRACK = "Video"
VIDEO_TRACK_RIPPLE = True     # (like Panels: putting a clip in pushes later ones along)

# A still picture dropped on the timeline lasts this long.
STILL_SECONDS = 5.0

# How big the preview plays footage: 'PROXY_50' = from half-size copies
# (made in the background when a video is added: lighter for 4K), 'SCENE' =
# the project's own preview size.
PREVIEW_SIZE = 'PROXY_50'
PROXY_BUILD = ("build_50",)          # copies made for all footage (build_25 / 50 / 75 / 100);
                                     # other sizes only when chosen in the size menu
# The preview header's size menu: (Blender's proxy_render_size, label).
# A size with copies (PROXY_BUILD) plays from them; Ollie: 25 % "crashing
# plastron, especially at 1.5x": there were no 25 % copies, so Blender
# decoded his 4K footage at every frame. PROXY_100 = the original.
PREVIEW_SIZES = (("PROXY_25", "25%"), ("PROXY_50", "50%"), ("PROXY_100", "Full size"))
# Their JPEG quality (1-100). Blender's 50 made the preview blocky and soft
# next to the original (Ollie: "the resolution of the clip appears to be
# lower than the original"); copies made at a lower quality are made again.
PROXY_QUALITY = 90

# Where the media bin starts (the first time): the project's folder once
# saved, else the first of these that exists ("~" = your home folder).
MEDIA_START = ("~/Videos", "~")

# The Clip panel (the preview's sidebar): speed buttons.
SPEED_BUTTONS = (0.5, 1.0, 2.0)

# The box around the selected clip in the preview: drag inside = move, a
# corner = size, just outside = turn (Shift: in steps).
FRAME_BOX = {
    "handle_px": 10,          # how near a corner counts as grabbing it
    "rotate_px": 40,          # how far outside the box still turns it
    "rotate_snap_deg": 15,
}

# Info windows (preview header: Window): a clip with its own timeline inside
# a UI frame. Styles: PNG frames whose middle is see-through, from
# plastron/presets/windows/ and your own folder (in Plastron's settings).
WINDOW_NAME = "Window"
WINDOW_SECONDS = 5.0           # a new window lasts this long (then: as long as what's in it)
WINDOW_SCALE = 0.5             # its size in the picture (1 = the frame's width)
WINDOW_USER_FOLDER = "plastron_windows"
WINDOW_CLEAR_ALPHA = 0.5       # how see-through counts as the opening

# Shorts reframing (preview header: Shorts): a 9:16 box per shot, dragged
# left / right in the preview; the YouTube Shorts export follows it.
SHORTS_ASPECT = (9, 16)
SHORTS_DIM = (0.0, 0.0, 0.0, 0.55)   # outside the box

# Playback meter (video preview header while playing): the fps shows red
# below this share of the project's rate.
PLAYBACK_WARN = 0.9

# --- Copy / paste clip attributes (Ctrl+C / Ctrl+V over the timeline / preview) --
# What can be pasted, in the order the Paste Attributes box lists them;
# True = ticked the first time (after that the box remembers your ticks).
PASTE_ATTRIBUTES = (
    ("position", "Position", True),
    ("size", "Size", True),
    ("rotation", "Rotation", True),
    ("crop", "Crop", True),
    ("opacity", "Opacity & Blend", True),
    ("flip", "Flips", True),
    ("grade", "Grade", True),
    ("title", "Text Style", True),
    ("fades", "Fades", False),
    ("speed", "Speed", False),
    ("volume", "Volume", False),
    ("shorts", "Shorts Box", False),
)

# --- Titles (Text in the preview header / T: text clips over the picture) ----
TITLE_TRACK = "Titles"            # made on top of the video tracks if missing
TITLE_SECONDS = 4.0               # a new title's length
TITLE_TEXT = "Title"              # what a new title says (selected, so typing replaces it)
TITLE_STYLE = "Big Title"
TITLE_FONT = "Inter.woff2"        # Blender's own sans font (its text clips default to a monospace one)         # the style a new title starts with (presets/titles/)
TITLE_BOX = {                     # the move / size box around a selected title in the preview
    "color": "orange", "alpha": 0.9, "handle_px": 7, "grab_px": 10, "margin_px": 6,
}
TITLE_CLICK_PX = 4                # a click on a title's text that moves less than this types instead of moving

# --- Find Edges (Ollie: "DaVinci has a find edges filter I can layer over
# clips"): an effect clip over the clips below it (preview header: Find Edges).
EDGES_TRACK = "Effects"           # its own video track (made on top if missing)

# Tracks that only hold Plastron's own effect / title clips: footage and
# pictures (dropped, added, pasted) never go on them, even when one is the
# active track (Ollie: pasting a picture "stopped working": clicking a
# Find Edges / title clip made its track active, and the picture was sent
# there, where the effect clip left no room).
EFFECT_TRACKS = ("Effects", "Titles", "Grade", "Values")
EDGES_SECONDS = 5.0               # length when nothing is selected
# Looks (the Clip panel's Style buttons): background (a colour, or the
# picture itself: "picture"), line colour (linear RGBA), how much the lines
# take the picture's own colour ("from_picture", Ollie: "it inherits some of
# the colour from below"), and the clip's layer mode (Blender's blend_type:
# REPLACE, MULTIPLY, SCREEN, OVERLAY, SOFT_LIGHT, COLOR... as Resolve's
# composite modes).
EDGES_STYLES = {
    "INK":    {"label": "Ink",    "picture": 0.0, "background": (0.89, 0.86, 0.80, 1.0),
               "lines": (0.0, 0.0, 0.0, 1.0), "from_picture": 0.0, "mode": 'REPLACE'},
    "GLOW":   {"label": "Glow",   "picture": 0.0, "background": (0.0, 0.0, 0.0, 1.0),
               "lines": (1.0, 1.0, 1.0, 1.0), "from_picture": 0.0, "mode": 'REPLACE'},
    "COLOUR": {"label": "Colour", "picture": 0.0, "background": (0.0, 0.0, 0.0, 1.0),
               "lines": (1.0, 1.0, 1.0, 1.0), "from_picture": 1.0, "mode": 'REPLACE'},
    "OVER":   {"label": "Over",   "picture": 0.0, "background": (1.0, 1.0, 1.0, 1.0),
               "lines": (0.0, 0.0, 0.0, 1.0), "from_picture": 0.0, "mode": 'MULTIPLY'},
}
EDGES_DEFAULT = {"style": "INK", "method": "Sobel", "strength": 1.5, "amount": 1.0}
