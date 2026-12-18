"""Timeline behaviour and track header look.

Default tracks for new projects are in project_defaults.py.
"""

# New panel length, in seconds.
NEW_PANEL_SECONDS = 2.0

# Panels from the script (File > Import Script / Panels from Script): one
# panel per line of the script (blank lines skipped). Each lasts about as
# long as it takes to read its line, between the min and max.
SCRIPT_PANELS = {
    "seconds_per_word": 0.4,         # reading aloud
    "pause_seconds": 1.0,            # + a pause after each line (the script bar's Pause slider; remembered)
    "pause_range": (0.0, 3.0),       # (the slider's range, seconds)
    "sentence_pause_share": 0.5,     # + this share of it for each other sentence end (. ! ?) in the line
    "auto_panels_after": 1.5,        # s after a script edit stops: new lines get panels (at the end)
    "min_seconds": 2.0,
    "max_seconds": 10.0,
    "file_types": "*.txt;*.md;*.fountain",
    # Ollie: "I really need space between the lines": a blank line is kept
    # between every two script lines (added on paste / import and after
    # typing settles; extra blank lines you add stay). False: left as typed.
    "blank_line_between": True,
}

# How close (in screen pixels) the mouse must be to a clip edge to grab it,
# and to a snap target (playhead, clip edge, marker) to snap to it.
EDGE_GRAB_PX = 8
EDGE_GRAB_INSIDE_PX = 16      # ...and this far inside a clip (at most a third of it)
SNAP_PX = 10

# Dragging a whole clip on a ripple track: the gap it leaves closes and room
# is made where it lands on EVERY ripple track (like resizing), or only on
# the tracks it leaves / lands on (False).
RIPPLE_MOVE_ALL_TRACKS = True
# Dragging a clip along its own ripple track (Ollie: "ripple move, so I don't
# have to select the entire timeline"):
#   "move"    the clip takes everything after it along (right: a gap opens in
#             front of it; left: the gap before it closes). Dropped past the
#             middle of the clip before it, it goes in there (a reorder).
#   "insert"  it's lifted out (its gap closes) and put in at the nearest cut.
# Dropped on another track it's always "insert".
RIPPLE_DRAG = "move"
# ...and on a track WITHOUT ripple, a clip dropped on others cuts into them
# (Resolve's overwrite: covered clips go, overlapped ones are trimmed, one
# it lands inside is split). False: Blender's own (it slides to free space).
OVERWRITE_ON_DROP = True

# Track row height when a project opens (screen pixels at 100 % UI scale).
# Tall enough for the timeline to show each panel's picture.
ROW_HEIGHT_PX = 64

# Timeline tools (S = Slice, A = back to this one): Blender's tool for
# clicking / dragging clips; Plastron adds edge dragging on top.
MOVE_TOOL = "builtin.select_box"
SLICE_LINE_COLOR = "orange"   # where a slice would cut (palette name or hex)

# Snap targets used while dragging clips and clip edges.
SNAP_TO_PLAYHEAD = True
SNAP_TO_CLIP_EDGES = True
SNAP_TO_MARKERS = True        # beat markers will be timeline markers

# Track header widgets, drawn left of Blender's own mute / lock buttons.
# Each: (id, label, which tracks show it). Reorder or delete lines freely.
HEADER_WIDGETS = [
    ("RIPPLE", "R", {"VIDEO", "AUDIO", "SCRIPT"}),
    ("SOLO",   "S", {"AUDIO"}),
    ("VOLUME", "",  {"AUDIO"}),
    ("COLLAPSE", "…", {"AUDIO"}),        # transcript bar: one line
]
HEADER_TOGGLE_PX = 18         # toggle button size
HEADER_VOLUME_PX = 54         # volume bar width
# Volume limits (Ollie: "200% is still too quiet"). 8.0 = 800 % (+18 dB).
TRACK_VOLUME_MAX = 8.0        # track volume (header bar, Sound panel Mix)
CLIP_VOLUME_MAX = 8.0         # clip volume (Clip panel, timeline header; Normalise goes this high)
# The header's volume bar is curved so 100 % sits at VOLUME_BAR_MIDDLE of
# its width and TRACK_VOLUME_MAX at the right end (fine control around 100 %).
VOLUME_BAR_MIDDLE = 0.5
HEADER_GAP_PX = 4
HEADER_NATIVE_BUTTONS_PX = 44  # room Blender's mute + lock buttons take at the right

# Video tracks on top, audio below (timeline/sections.py): each section's
# rows and headers get a tint ((colour, strength)), a line runs between them,
# and Blender's channels that aren't tracks are covered over (colours: the
# timeline's own background / its channel column's).
SECTIONS = {
    "hide_empty_channels": True,
    "video_tint":     ("#5d7a76", 0.10),
    "audio_tint":     ("#2f6a8a", 0.16),
    "script_tint":    ("#c9a25a", 0.14),     # the Script lane (between them)
    "line":           ("#c8d4d2", 0.85),
    "line_px":        3,
    "empty_timeline": "bg_dark",
    "empty_headers":  "bg_dark",
}

# How strongly the active track (where New Panel / Record go) stands out.
ACTIVE_HEADER_ALPHA = 0.30    # its header
ACTIVE_ROW_ALPHA = 0.07       # its row across the timeline
ACTIVE_ROW_EDGE_ALPHA = 0.6   # thin lines along the row's top and bottom

# Track header colours (palette names or hex, see theme.py).
HEADER_COLORS = {
    "toggle_off":    "bg",
    "toggle_on":     "orange",
    "toggle_text":   "text",
    "volume_back":   "bg_dark",
    "volume_fill":   "blue",
    "active_track":  "orange",     # bar at the left edge of the active track
    "active_row":    "orange",     # the active track's header and row are tinted with this
    "video_track":   "#5d7a76",    # small kind marker
    "audio_track":   "#2f6a8a",
    "script_track":  "#c9a25a",
}

# Fades: the little handles at a clip's top corners (drag inward to fade).
FADE_HANDLE_PX = 9            # how near counts as grabbing one (also its size)
FADE_HANDLE_Y = 0.9           # their height in the row (0 = bottom, 1 = top)
FADE_RAMP_BOTTOM = 0.12       # where the drawn ramp starts at the clip's edge
FADE_MIN_CLIP_PX = 28         # clips narrower than this on screen show no handles
FADE_COLOR = "#ffffffcc"
DIP_SECONDS = 0.5             # Ctrl+D: a dip on the cut (half out, half in)

# --- Ripple delete a gap (click an empty stretch on a track, Delete) -------
GAP_COLOR = "orange"          # the selected gap's tint (a theme colour name)
GAP_ALPHA = 0.25
# True: later clips on EVERY unlocked track move up (as far as all have room,
# so picture and sound stay in step); a track with no room: only the
# clicked track (and the moved clips' linked clips) closes up.
GAP_ALL_TRACKS = True
