"""Every Plastron shortcut, in one table.

To change a shortcut, edit its key. To remove one, delete its line.
Blender's own shortcuts are switched off except for the essentials listed in
BLENDER_KEEP at the bottom.

Key format: modifiers joined with "+", then the key, e.g. "Ctrl+Shift+Z".
  Modifiers: Ctrl, Alt, Shift, Cmd
  Keys:      A-Z, 0-9, F1-F12, Space, Esc, Enter, Tab, Delete, Backspace,
             "=", "-", "[", "]", Left, Right, Up, Down, Home, End
  Mouse:     LMB, MMB, RMB, WheelUp, WheelDown, MouseMove (hover)
             (a mouse button entry starts a drag: it runs until release;
             "LMB drag" fires only once the pen moves while held, so a plain
             click still goes to Blender's buttons; "LMB click" fires when let
             go without moving)

Lines whose action isn't built yet are skipped quietly, so later-stage
shortcuts can be listed here already.
"""

# Where a shortcut works -> Blender keymap it lives in.
# (keymap name, space type, region type)
WHERE = {
    "everywhere": ("Window", 'EMPTY', 'WINDOW'),
    "edit":       ("Screen", 'EMPTY', 'WINDOW'),          # undo / redo
    "playback":   ("Frames", 'EMPTY', 'WINDOW'),          # over canvas and timeline
    "canvas":     ("3D View", 'VIEW_3D', 'WINDOW'),
    "scene3d":    ("Object Mode", 'EMPTY', 'WINDOW'),         # 3D scene view (Object mode only)
    "timeline":   ("Sequencer", 'SEQUENCE_EDITOR', 'WINDOW'),
    "preview":    ("Preview", 'SEQUENCE_EDITOR', 'WINDOW'),   # Edit mode's video preview
    "timeline_view": ("View2D", 'EMPTY', 'WINDOW'),       # timeline pan / zoom
    "track_headers": ("Sequencer Channels", 'SEQUENCE_EDITOR', 'WINDOW'),
    "script":     ("Text", 'TEXT_EDITOR', 'WINDOW'),
    "painting":   ("Image Paint", 'EMPTY', 'WINDOW'),     # before a brush stroke starts
    "areas":      ("Screen Editing", 'EMPTY', 'WINDOW'),  # before an area's own buttons
}

SHORTCUTS = [
    # where          key                 action                          description               settings

    # --- File -------------------------------------------------------------
    ("everywhere",   "Ctrl+N",           "plastron.file_new",            "New project"),
    ("everywhere",   "Ctrl+O",           "wm.open_mainfile",             "Open project"),
    ("everywhere",   "Ctrl+S",           "wm.save_mainfile",             "Save"),
    ("everywhere",   "Ctrl+Shift+S",     "wm.save_as_mainfile",          "Save as"),
    ("everywhere",   "Ctrl+Q",           "wm.quit_blender",              "Quit"),
    ("everywhere",   "Ctrl+Space",       "screen.screen_full_area",      "Maximise the area under the pen (again: back)"),

    # --- Undo -------------------------------------------------------------
    ("edit",         "Ctrl+Z",           "ed.undo",                      "Undo"),
    ("edit",         "Ctrl+Shift+Z",     "ed.redo",                      "Redo"),

    # --- Playback ---------------------------------------------------------
    ("playback",     "Space",            "screen.animation_play",        "Play / pause"),

    # --- Canvas: tools (Photoshop keys) -----------------------------------
    ("canvas",       "B",                "plastron.canvas_tool",         "Pencil",                 {"tool": 'PENCIL'}),
    ("canvas",       "E",                "plastron.canvas_tool",         "Eraser",                 {"tool": 'ERASER'}),
    ("canvas",       "G",                "plastron.canvas_tool",         "Fill",                   {"tool": 'FILL'}),
    ("canvas",       "Shift+B",          "plastron.canvas_tool",         "Blur",                   {"tool": 'BLUR'}),
    ("canvas",       "Shift+S",          "plastron.canvas_tool",         "Smudge",                 {"tool": 'SMUDGE'}),
    ("canvas",       "RMB",              "wm.call_asset_shelf_popover",  "Brush palette",          {"name": "VIEW3D_AST_brush_texture_paint"}),
    ("canvas",       "Alt+LMB",          "paint.sample_color",           "Pick colour (what you see)", {"merged": True}),
    ("scene3d",      "Alt+LMB",          "view3d.rotate",                "3D scene: orbit (drag)"),
    ("scene3d",      "LMB",              "view3d.select",                "3D scene: click the camera / a card to select it",
     {"deselect_all": True}),
    ("scene3d",      "Shift+LMB",        "view3d.select",                "3D scene: add to / take from the selection",
     {"toggle": True}),
    ("canvas",       "MouseMove",        "plastron.view_focus",          "Painting on the canvas, Object mode in the 3D scene"),
    ("canvas",       "Ctrl+Alt+RMB",     "wm.radial_control",            "Brush size: hold + move the pen (in the air too), let go to set",
     {"data_path_primary": "tool_settings.image_paint.brush.size",
      "data_path_secondary": "tool_settings.image_paint.unified_paint_settings.size",
      "use_secondary": "tool_settings.image_paint.unified_paint_settings.use_unified_size",
      "image_id": "tool_settings.image_paint.brush",
      "release_confirm": True}),
    ("canvas",       "Q",                "brush.scale_size",             "Smaller brush",          {"scalar": 0.8}),
    ("canvas",       "W",                "brush.scale_size",             "Bigger brush",           {"scalar": 1.25}),

    # --- Canvas: view -----------------------------------------------------
    ("canvas",       "Alt+Shift+LMB",    "view3d.move",                  "Pan (drag)"),
    ("canvas",       "MMB",              "view3d.move",                  "Pan (drag)"),
    ("canvas",       "Ctrl+Alt+LMB",     "view3d.zoom",                  "Zoom (drag)"),
    ("canvas",       "WheelUp",          "plastron.canvas_zoom",         "Zoom in",                {"step": 1}),
    ("canvas",       "WheelDown",        "plastron.canvas_zoom",         "Zoom out",               {"step": -1}),
    ("canvas",       "Ctrl+=",           "plastron.canvas_zoom",         "Zoom in",                {"step": 1}),
    ("canvas",       "Ctrl+-",           "plastron.canvas_zoom",         "Zoom out",               {"step": -1}),
    ("canvas",       "Ctrl+0",           "plastron.canvas_fit",          "Fit to screen"),
    ("canvas",       "Ctrl+1",           "plastron.canvas_zoom_actual",  "100 % zoom"),
    ("canvas",       "R",                "plastron.canvas_rotate",       "Rotate view (hold + drag)"),
    ("canvas",       "Ctrl+F",           "plastron.canvas_flip_view",    "Flip view (drawing unchanged)"),
    ("canvas",       "F",                "plastron.clean_view",          "Clean view: hide outside the camera frame"),
    ("painting",     "LMB",              "plastron.camera_pad",          "Camera controls (box in the canvas corner); elsewhere paints"),
    ("painting",     "Shift+LMB",        "plastron.camera_pad",          "...fine control"),

    # --- Canvas: later stages ----------------------------------------------
    # --- Canvas: selecting and transforming pixels --------------------------
    ("canvas",       "L",                "plastron.select_tool",         "Lasso select",           {"shape": 'LASSO'}),
    ("canvas",       "M",                "plastron.select_tool",         "Rectangle select",       {"shape": 'RECT'}),
    ("canvas",       "V",                "plastron.move_tool",           "Move"),
    ("canvas",       "Ctrl+T",           "plastron.transform",           "Transform (scale, rotate, distort, warp)"),
    ("canvas",       "Ctrl+D",           "plastron.select_none",         "Deselect"),
    ("canvas",       "Ctrl+A",           "plastron.select_all",          "Select all"),
    ("canvas",       "Ctrl+Shift+I",     "plastron.select_invert",       "Invert selection"),
    ("canvas",       "Delete",           "plastron.select_erase",        "Erase the selected pixels"),
    ("canvas",       "Backspace",        "plastron.select_erase",        "Erase the selected pixels"),
    ("canvas",       "X",                "plastron.select_erase",        "Erase the selected pixels (like Delete)"),
    ("canvas",       "Ctrl+C",           "plastron.pixels_copy",         "Copy pixels"),
    ("canvas",       "Ctrl+X",           "plastron.pixels_copy",         "Cut pixels",             {"cut": True}),
    ("canvas",       "Ctrl+V",           "plastron.pixels_paste",        "Paste in place (new layer)"),
    ("canvas",       "Ctrl+Alt+F",       "plastron.layer_flip",          "Flip selection / layer left-right"),
    ("canvas",       "Ctrl+Alt+Shift+F", "plastron.layer_flip",          "Flip upside down",       {"vertical": True}),

    # --- Timeline: view ---------------------------------------------------
    ("timeline_view", "Alt+Shift+LMB",   "view2d.pan",                   "Pan (drag)"),
    ("timeline_view", "Ctrl+Alt+LMB",    "view2d.zoom",                  "Zoom (drag)"),
    ("timeline_view", "Ctrl+=",          "view2d.zoom_in",               "Zoom in"),
    ("timeline_view", "Ctrl+-",          "view2d.zoom_out",              "Zoom out"),
    ("timeline",     "Ctrl+0",           "sequencer.view_all",           "Fit to screen"),

    # --- Tools area / script: scroll with the pen (no wheel on a pen) -------
    ("areas",        "Alt+Shift+LMB",    "plastron.drag_scroll",         "Scroll the tools area / script (drag)"),
    ("areas",        "Ctrl+Alt+LMB",     "plastron.drag_scroll",         "Scroll the tools area / script (drag)"),

    # --- Voice -------------------------------------------------------------
    ("playback",     "Ctrl+R",           "plastron.voice_record",        "Record voice at the playhead (again: stop)"),

    ("script",       "LMB",              "plastron.script_click",        "Click a script line: playhead to where it's spoken"),
    ("script",       "Ctrl+F",           "plastron.script_find",         "Find in the script"),

    # --- Timeline: editing -------------------------------------------------
    ("timeline",     "MouseMove",        "plastron.transcript_hover",    "Light up the transcript word under the mouse"),
    ("timeline",     "LMB",              "plastron.clip_trim",           "Drag a clip edge to retime (else select / move)"),
    ("timeline",     "Ctrl+LMB",         "plastron.clip_trim",           "...snapping (Ctrl flips snapping)"),
    ("timeline",     "Shift+LMB",        "plastron.clip_trim",           "Shift+click: add a clip to the selection", {"extend": True}),
    ("timeline",     "Alt+LMB",          "plastron.clip_duplicate_drag", "Alt+drag a clip: drag a copy of it"),
    ("timeline",     "LMB click",        "plastron.clip_click_select",   "Click one of several selected clips: just that one (a drag moves them all)"),
    # (after the edge drag: of two actions on one key, the later line is tried first)
    ("timeline",     "LMB",              "plastron.gap_select",          "Click an empty stretch of a track: select the gap (Delete closes it up)"),
    ("timeline",     "LMB",              "plastron.transcript_click",    "Click a transcript word: playhead there, select it"),
    ("timeline",     "Shift+LMB",        "plastron.transcript_click",    "Select words up to this one", {"extend": True}),
    ("timeline",     "N",                "plastron.panel_new",           "New panel at playhead"),
    ("canvas",       "N",                "plastron.panel_new",           "New panel at playhead"),
    ("timeline",     "Ctrl+K",           "plastron.clip_split",          "Split at playhead"),
    ("canvas",       "Ctrl+K",           "plastron.clip_split",          "Split at playhead"),
    ("timeline",     "Delete",           "plastron.clip_delete",         "Delete clip"),
    ("timeline",     "R",                "plastron.track_ripple_toggle", "Ripple on / off for the track of the clip you're on"),
    ("timeline",     "Backspace",        "plastron.clip_delete",         "Delete clip"),
    ("timeline",     "X",                "plastron.clip_delete",         "Delete clip (like Delete: gaps, words, ums too)"),
    ("timeline",     "S",                "plastron.timeline_tool",       "Slice tool (click a clip to cut it)", {"tool": 'SLICE'}),
    ("canvas",       "S",                "plastron.timeline_tool",       "Slice tool (click a clip to cut it)", {"tool": 'SLICE'}),
    ("timeline",     "A",                "plastron.timeline_tool",       "Move tool (move / resize clips)", {"tool": 'MOVE'}),
    # Premiere's editing keys (over the timeline; J / K / L, Up / Down also
    # over the video preview; Up / Down over the canvas too).
    ("timeline",     "LMB",              "plastron.fade_drag",           "Drag a clip's top-corner handle inward: fade in / out"),
    ("timeline",     "Ctrl+D",           "plastron.fade_dip",            "Dip on the cut at the playhead (fade out, fade in)"),
    ("timeline",     "Q",                "plastron.trim_to_playhead",    "Trim the clip's start to the playhead (ripple closes up)",
     {"side": 'LEFT'}),
    ("timeline",     "W",                "plastron.trim_to_playhead",    "Trim the clip's end to the playhead (ripple closes up)",
     {"side": 'RIGHT'}),
    ("playback",     "Up",               "plastron.jump_cut",            "Playhead to the previous cut", {"direction": -1}),
    ("playback",     "Down",             "plastron.jump_cut",            "Playhead to the next cut", {"direction": 1}),
    # Blender's frame keys (Ollie: "the arrow keys need to move the playhead like in normal Blender").
    ("playback",     "Left",             "screen.frame_offset",          "Playhead back one frame", {"delta": -1}),
    ("playback",     "Right",            "screen.frame_offset",          "Playhead on one frame", {"delta": 1}),
    ("playback",     "Shift+Left",       "screen.frame_jump",            "Playhead to the start", {"end": False}),
    ("playback",     "Shift+Right",      "screen.frame_jump",            "Playhead to the end", {"end": True}),
    ("timeline",     "J",                "plastron.shuttle",             "Play backwards", {"direction": -1}),
    ("timeline",     "K",                "plastron.shuttle",             "Stop", {"direction": 0}),
    ("timeline",     "L",                "plastron.shuttle",             "Play"),
    ("preview",      "LMB",              "plastron.preview_transform",   "Drag the selected clip: inside moves, a corner sizes, outside turns"),
    ("preview",      "Shift+LMB",        "plastron.preview_transform",   "...turning in 15° steps"),
    ("preview",      "LMB",              "plastron.shorts_drag",         "Shorts on: drag the 9:16 box left / right for this shot"),
    ("timeline",     "Tab",              "plastron.window_toggle",       "Edit inside the selected info window / back out"),
    ("preview",      "Tab",              "plastron.window_toggle",       "Edit inside the selected info window / back out (a title: type in it / finish)"),
    ("preview",      "T",                "plastron.title_add",           "Add a title (text over the picture) at the playhead and type it"),
    ("timeline",     "T",                "plastron.title_add",           "Add a title (text over the picture) at the playhead and type it"),
    ("preview",      "Esc",              "plastron.title_finish",        "Finish typing a title"),
    ("preview",      "LMB",              "plastron.title_box",           "Drag a selected title: inside moves it, a corner sizes the text, a side sets where it wraps"),
    ("preview",      "LMB double",       "plastron.title_double_click",  "Double-click a title: type in it"),
    ("preview",      "J",                "plastron.shuttle",             "Play backwards", {"direction": -1}),
    ("preview",      "K",                "plastron.shuttle",             "Stop", {"direction": 0}),
    ("preview",      "L",                "plastron.shuttle",             "Play"),
    ("canvas",       "A",                "plastron.timeline_tool",       "Move tool (move / resize clips)", {"tool": 'MOVE'}),
    ("timeline",     "I",                "plastron.loop_set",            "Loop range start",       {"side": 'IN'}),
    ("timeline",     "O",                "plastron.loop_set",            "Loop range end",         {"side": 'OUT'}),
    ("timeline",     "Ctrl+Alt+L",       "plastron.clip_link",           "Link / unlink the selected clips"),
    ("timeline",     "H",                "plastron.clip_mute",           "Mute / unmute the selected clips"),
    ("timeline",     "G",                "plastron.grade_toggle",        "Hide / show the selected clips' grade"),
    ("preview",      "G",                "plastron.grade_toggle",        "Hide / show the selected clips' grade"),
    ("timeline",     "Shift+G",          "plastron.grade_toggle_all",    "Hide / show every clip's grade"),
    ("preview",      "Shift+G",          "plastron.grade_toggle_all",    "Hide / show every clip's grade"),
    ("timeline",     "Ctrl+C",           "plastron.attributes_copy",     "Copy the selected clip's attributes (position, size, grade...)"),
    ("timeline",     "Ctrl+V",           "plastron.attributes_paste",    "Paste: a picture copied on the computer goes on the timeline at the playhead; else attributes onto the selected clips"),
    ("preview",      "Ctrl+C",           "plastron.attributes_copy",     "Copy the selected clip's attributes"),
    ("preview",      "Ctrl+V",           "plastron.attributes_paste",    "Paste a copied picture onto the timeline, else attributes"),
    ("timeline",     "Shift+I",          "plastron.range_set",           "Project start at the playhead", {"side": 'IN'}),
    ("timeline",     "Shift+O",          "plastron.range_set",           "Project end at the playhead",   {"side": 'OUT'}),
    ("track_headers", "LMB",             "plastron.track_header_click",  "Ripple / solo / volume; pick active track"),
    ("track_headers", "LMB drag",        "plastron.track_drag",          "Drag a track's header up / down to move the track"),
    # (last: of two actions on one key the later is tried first; it only
    # works while the board is showing)
    ("timeline",     "LMB",              "plastron.board_click",         "Board: drag a card to reorder, click to go to it"),
    ("timeline_view", "WheelDown",       "plastron.board_scroll",        "Board: scroll down", {"step": 1}),
    ("timeline_view", "WheelUp",         "plastron.board_scroll",        "Board: scroll up", {"step": -1}),
]


# Plastron actions that act and then pass the click on, so Blender's own
# item on the same key keeps working (e.g. the script click still places
# the text cursor). board_click only runs while the Board view is on (its
# poll), so the timeline's own clicks work normally otherwise.
PASSES_ON = {"plastron.title_box", "plastron.title_double_click", "plastron.attributes_copy",
             "plastron.attributes_paste", "plastron.window_toggle", "plastron.shuttle", "plastron.gap_select", "plastron.board_click", "plastron.board_scroll", "plastron.shorts_drag", "plastron.preview_transform", "plastron.fade_drag", "plastron.view_focus", "plastron.camera_pad", "plastron.drag_scroll", "plastron.clip_click_select", "plastron.script_click", "plastron.transcript_click", "plastron.transcript_hover"}

# Blender items switched off even though BLENDER_KEEP keeps their keymap.
BLENDER_DROP = {
    # Its press-to-select grabs clip edges itself (a plain resize, no ripple)
    # before Plastron's edge drag sees the click.
    "Sequencer Tool: Select Box*": ["sequencer.select"],
    # Alt+drag on a clip is Plastron's copy-drag ("action|key": only that key).
    "Sequencer": ["sequencer.select_box|Alt+LMB", "transform.seq_slide|Alt+LMB"],
    # Ctrl+F over the script is Plastron's search box (Blender's opens its hidden sidebar).
    "Text Generic": ["text.start_find|Ctrl+F"],
}

# Keys that keep firing while held down (like holding a key in a text box).
REPEAT = {"Q", "W", "Left", "Right", "Ctrl+Z", "Ctrl+Shift+Z", "Ctrl+=", "Ctrl+-"}


# Blender shortcuts that stay switched on. Everything else is turned off.
# keymap name -> list of action patterns to keep ("*" = all of them).
# Pop-up/modal keymaps (e.g. inside a drag or a text field) are always kept.
BLENDER_KEEP = {
    "Screen Editing":        ["*"],                       # resize areas
    "Screen":                ["screen.animation_step", "screen.region_blend"],  # playback timer
    "User Interface":        ["ui.*"],                    # buttons, lists, eyedroppers in fields
    "View2D Buttons List":   ["*"],                       # scrolling panels
    "View2D":                ["view2d.scroll*", "view2d.zoom_in", "view2d.zoom_out",
                              "view2d.scroller_activate", "view2d.pan", "view2d.ndof"],
    "Time Scrub":            ["*"],                       # click/drag the ruler to scrub
    "Text":                  ["*"],                       # typing in the script panel
    "Text Generic":          ["text.start_find", "text.replace"],
    "Image Paint":           ["paint.image_paint"],       # painting itself
    "Sequencer":             ["sequencer.select", "sequencer.select_box",
                              "transform.seq_slide"],
    "Sequencer Channels":    ["*"],                       # rename a track (double-click)
    # Tool keymaps (what a tool does on click/drag) keep everything.
    "3D View Tool: *":       ["*"],
    "Sequencer Tool: *":     ["*"],
    "Preview Tool: *":       ["*"],                       # Edit mode's preview: move / size / turn clips
    "Preview":               ["sequencer.select", "sequencer.view_all_preview",
                              "sequencer.text_*"],         # typing in a title (Plastron's keys stand aside)
    "File Browser*":         ["*"],                       # Open / Save / Import dialogs
    "Sequence Editor Tool: Sequencer, Slice": ["*"],      # Plastron's Slice tool
    "Generic Gizmo*":        ["*"],
    # The keyframes area (Dope Sheet): select, drag (G), delete (X / Delete),
    # copy / paste keys, and its channel list.
    "Dopesheet":             ["*"],
    "Dopesheet Generic":     ["*"],
    "Animation Channels":    ["*"],
}
