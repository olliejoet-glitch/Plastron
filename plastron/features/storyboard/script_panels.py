"""Panels from the script (Ollie). The script's lines live on the Script
lane (script_lane.py: one block per line, between the audio and video
tracks); panels are made where the lines are.

File > Import Script... reads a text file into the script panel, then makes
the panels; File > Panels from Script makes them from what's typed there.
Blank lines are skipped. Panels go on the active video track (else the top
one) after its last clip; the untouched starter panel of a new project is
replaced. Lines that already have a panel are left alone, so running it
again after adding lines only adds the new ones. Each panel lasts a little
longer than its line takes to read aloud: reading time + a pause after the
line (+ a shorter one per other sentence in it) (SCRIPT_PANELS in
config/timeline.py). The pause is the script bar's Pause slider
(remembered); moving it re-times script panels not trimmed by hand.

The script bar (on top of the script panel): Paste Script pastes what you
copied into the script (replacing an empty one, else added at the end) and
makes the panels; Make Panels does it for what's typed; Retime gives every
script panel the length its (edited) line now takes; Import reads a file.

A panel remembers its line, so clicking that line in the script jumps to
it (until it's been recorded: then to where it's spoken).
"""

import os

import re

import bpy
import numpy as np
from bpy_extras.io_utils import ImportHelper

from ...config import project_defaults as defaults, timeline as timeline_cfg
from ...core import user_settings
from ...timeline import clips, events, ripple, tracks
from . import panels, script_lane

CFG = timeline_cfg.SCRIPT_PANELS


def script_text():
    return bpy.data.texts.get(defaults.SCRIPT_TEXT_NAME)


def script_lines(text):
    """[(line index, line)] of the script's non-blank lines."""
    return [(i, line.body.strip()) for i, line in enumerate(text.lines) if line.body.strip()]


def spaced(lines):
    """Pure: lines with a blank line between every two non-blank ones (blank
    lines already there stay). Returns (new lines, old index -> new index)."""
    out, where = [], []
    for i, line in enumerate(lines):
        if line.strip() and out and out[-1].strip():
            out.append("")
        where.append(len(out))
        out.append(line)
    return out, where


def space_out(text):
    """Keep a blank line between the script's lines (Ollie: "I really need
    space between the lines"), the cursor and selection staying on the same
    words. True if the text changed."""
    if not CFG.get("blank_line_between", True) or text is None:
        return False
    old = [line.body for line in text.lines]
    new, where = spaced(old)
    if new == old:
        return False
    cur = (text.current_line_index, text.current_character)
    sel = (text.select_end_line_index, text.select_end_character)
    text.from_string("\n".join(new))
    text.cursor_set(where[min(sel[0], len(where) - 1)], character=sel[1])
    text.cursor_set(where[min(cur[0], len(where) - 1)], character=cur[1], select=True)
    return True


PAUSE_KEY = "script_pause"


def pause():
    """The pause after each line (s): the script bar's slider, remembered."""
    return float(user_settings.get(PAUSE_KEY, CFG["pause_seconds"]))


def seconds_for(line, pause_s=None):
    """How long a line's panel lasts: reading it aloud, then a pause (Ollie:
    pauses between sentences), plus a shorter pause per sentence inside it."""
    pause_s = pause() if pause_s is None else pause_s
    words = len(line.split())
    ends = len(re.findall(r"[.!?]+(?=\s|$)", line.strip()))
    inner = max(0, ends - 1)
    seconds = words * CFG["seconds_per_word"] + pause_s * (1 + inner * CFG["sentence_pause_share"])
    return min(CFG["max_seconds"], max(CFG["min_seconds"], seconds))


def frames_for(scene, line, pause_s=None):
    fps = scene.render.fps / scene.render.fps_base
    return max(1, round(seconds_for(line, pause_s) * fps))


def retime_all(scene, text=None):
    """Retime: the Script lane's blocks follow the script (as edited), then
    each gets its line's reading time (+ the pause), and the panels linked
    to lines fit their new spans (with "Panels follow script" off too).
    Returns how many lines changed length."""
    text = text or script_text()
    if text is None:
        return 0
    script_lane.sync_from_text(scene, text)
    return script_lane.retime(scene, fit_panels=True)


def retime_pause(scene, old_pause, new_pause):
    """The Pause slider moved: blocks still as long as the old pause made
    them get the new pause's length (ones dragged by hand stay)."""
    current = script_lane.blocks(scene)
    lengths, changed = [], 0
    for b in current:
        n = clips.length(b)
        if n == frames_for(scene, b.text, old_pause):
            n = frames_for(scene, b.text, new_pause)
            changed += n != clips.length(b)
        lengths.append(n)
    if changed:
        script_lane.lay_out(scene, lengths)
    return changed


_slider = {"applied": None}


def _apply_pause():
    from ...core.handlers import rendering
    if rendering():                     # a video export is reading the clips
        return 1.0
    scene = bpy.context.scene
    new, old = pause(), _slider["applied"]
    _slider["applied"] = None
    if scene is None or old is None or abs(new - old) < 1e-6:
        return None
    if retime_pause(scene, old, new):
        win = bpy.context.window_manager.windows[0] if bpy.context.window_manager.windows else None
        if win is not None:
            with bpy.context.temp_override(window=win):
                bpy.ops.ed.undo_push(message="Script Pause")
    return None


def _get_pause(_wm):
    return pause()


def _set_pause(_wm, value):
    """Remembered at once; the panels follow a moment after the slider stops."""
    if _slider["applied"] is None:
        _slider["applied"] = pause()
    user_settings.set(PAUSE_KEY, round(float(value), 2))
    if bpy.app.timers.is_registered(_apply_pause):
        bpy.app.timers.unregister(_apply_pause)
    bpy.app.timers.register(_apply_pause, first_interval=0.35)


def _untouched_drawing(strip):
    """Has nobody drawn on this panel?"""
    mat = strip.plastron_panel.material
    if mat is None:
        return True
    for layer in mat.plastron_stack.layers:
        if layer.layer_type != "PAINT" or layer.paint_image is None:
            return False
        px = np.empty(len(layer.paint_image.pixels), np.float32)
        layer.paint_image.pixels.foreach_get(px)
        if px[3::4].max(initial=0.0) > 0.0:
            return False
    return True


def _untouched(strip):
    """A panel nobody has drawn on (nor tied to a line)?"""
    return strip.plastron_panel.script_line < 0 and not strip.plastron_panel.script_block \
        and _untouched_drawing(strip)


def _track(scene):
    track = tracks.active(scene)
    if track is None or track.kind != 'VIDEO':
        videos = tracks.video_tracks(scene)
        track = videos[-1] if videos else None
    return track


def make_panels(scene, text=None, jump=True):
    """The Script lane gets a block per line (the first time: one after
    another from the end of the panels track, each its reading time; after
    that: as the script was edited), and every block without a panel gets
    one where its line is. Returns how many panels were made, or a message."""
    text = text or script_text()
    if text is None:
        return "There's no script"
    lines = script_lines(text)
    if not lines:
        return "The script is empty"
    track = _track(scene)
    if track is None:
        return "There's no video track"
    if tracks.is_locked(scene, track):
        return "That track is locked"
    channel = tracks.channel_of(scene, track)
    on_track = clips.on_channel(scene, channel)
    if not script_lane.blocks(scene):
        start = max((clips.end(s) for s in on_track), default=scene.frame_start)
        starters = [s for s in on_track if panels.is_panel(s)]
        if len(on_track) == 1 and len(starters) == 1 and _untouched(starters[0]):
            start = clips.start(starters[0])        # replace the blank starter panel
            ripple.remove(scene, starters[0])
        for index, line in lines:
            n = frames_for(scene, line)
            script_lane.new_block(scene, start, start + n, index, line)
            start += n
    else:
        script_lane.sync_from_text(scene, text)
    before = {p.name for p in panels.all_panels(scene)}
    made = script_lane.make_missing_panels(scene)
    new = [p for p in panels.all_panels(scene) if p.name not in before]
    if new and jump:
        first = min(new, key=clips.start)
        for s in clips.all_clips(scene):
            s.select = False
        scene.sequence_editor.active_strip = first
        scene.frame_current = clips.start(first)
    events.clips_changed(scene)
    return made


def panel_for_line(scene, line_index):
    """Where a script line is: its block on the Script lane (else a panel tied to it)."""
    block = next((b for b in script_lane.blocks(scene) if b.get(script_lane.INDEX) == line_index), None)
    return block or next((s for s in panels.all_panels(scene) if s.plastron_panel.script_line == line_index), None)


def _report(op, result):
    if isinstance(result, str):
        op.report({'WARNING'}, result)
        return {'CANCELLED'}
    op.report({'INFO'}, f"{result} panel{'s' if result != 1 else ''} made from the script"
              if result else "Every line already has a panel")
    return {'FINISHED'}


class PLASTRON_OT_script_panels(bpy.types.Operator):
    """Make a panel for each line of the script (lines that already have one are left alone)"""
    bl_idname = "plastron.script_panels"
    bl_label = "Panels from Script"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        return _report(self, make_panels(context.scene))


class PLASTRON_OT_script_retime(bpy.types.Operator):
    """Every line on the Script lane as long as it takes to read (+ the pause), and its panel with it"""
    bl_idname = "plastron.script_retime"
    bl_label = "Retime Panels"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = retime_all(context.scene)
        self.report({'INFO'}, f"{n} line{'s' if n != 1 else ''} retimed" if n else "Every line already fits its reading time")
        return {'FINISHED'}


class PLASTRON_OT_script_import(bpy.types.Operator, ImportHelper):
    """Read a script from a text file into the script panel and make a panel for each line"""
    bl_idname = "plastron.script_import"
    bl_label = "Import Script"
    bl_options = {'REGISTER', 'UNDO'}

    filter_glob: bpy.props.StringProperty(default=CFG["file_types"], options={'HIDDEN'})

    def execute(self, context):
        try:
            with open(self.filepath, encoding="utf-8", errors="replace") as f:
                body = f.read().replace("\r\n", "\n")
        except OSError as err:
            self.report({'WARNING'}, f"Couldn't read {os.path.basename(self.filepath)}: {err}")
            return {'CANCELLED'}
        text = script_text() or bpy.data.texts.new(defaults.SCRIPT_TEXT_NAME)
        text.from_string(body)
        space_out(text)
        scene = context.scene
        for b in script_lane.blocks(scene):                # the old script's lines are gone
            ripple.remove(scene, b)
        for strip in panels.all_panels(scene):
            strip.plastron_panel.script_line = -1
            strip.plastron_panel.script_block = ""
        return _report(self, make_panels(scene, text))


class PLASTRON_OT_script_paste(bpy.types.Operator):
    """Paste the script you copied (from anywhere) and make a panel for each line"""
    bl_idname = "plastron.script_paste"
    bl_label = "Paste Script"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        body = context.window_manager.clipboard.replace("\r\n", "\n").replace("\r", "\n")
        if not body.strip():
            self.report({'INFO'}, "Copy a script first (nothing to paste)")
            return {'CANCELLED'}
        text = script_text() or bpy.data.texts.new(defaults.SCRIPT_TEXT_NAME)
        old = text.as_string()
        text.from_string(body if not old.strip() else old.rstrip("\n") + "\n" + body)
        space_out(text)
        return _report(self, make_panels(context.scene, text))


# Script edits reach the Script lane by themselves (Ollie): 1.5 s after an
# edit stops, the blocks follow the text (a split line shares its time, new
# lines at the end get theirs); with "Panels follow script" on, panels too.
AUTO_DELAY = CFG.get("auto_panels_after", 1.5)
_seen_text = {"body": None}


def _auto_panels():
    from ...core.handlers import rendering
    if rendering():                     # a video export is reading the clips
        return 1.0
    scene = bpy.context.scene
    text = script_text()
    if scene is None or text is None:
        return None
    changed = space_out(text)
    if changed:
        _seen_text["body"] = text.as_string()
    if not script_lane.blocks(scene):
        if changed:
            _undo_step("Script Spacing")
        return None
    if script_lane.sync_from_text(scene, text) or changed:
        win = bpy.context.window_manager.windows[0] if bpy.context.window_manager.windows else None
        if win is not None:
            with bpy.context.temp_override(window=win):
                bpy.ops.ed.undo_push(message="Script Edit")
    return None


def _undo_step(message):
    win = bpy.context.window_manager.windows[0] if bpy.context.window_manager.windows else None
    if win is not None:
        with bpy.context.temp_override(window=win):
            bpy.ops.ed.undo_push(message=message)


def _watch_script():
    """Script view's draw: has the script's text changed? (Then wait for the edit to settle.)"""
    space = bpy.context.space_data
    text = space.text if space else None
    if text is None and space is not None:
        from ...core import project
        project.connect_soon()               # (a script view without the script: give it it)
    if text is None or text.name != defaults.SCRIPT_TEXT_NAME:
        return
    body = text.as_string()
    if body == _seen_text["body"]:
        return
    first = _seen_text["body"] is None
    _seen_text["body"] = body
    if first:
        return                                   # (just opened: nothing typed yet)
    if bpy.app.timers.is_registered(_auto_panels):
        bpy.app.timers.unregister(_auto_panels)
    bpy.app.timers.register(_auto_panels, first_interval=AUTO_DELAY)


_watch = []


def _on_load(scene):
    _seen_text["body"] = None
    text = script_text()
    if scene is not None and hasattr(scene, "plastron_timeline") and space_out(text):
        if script_lane.blocks(scene):              # (the lines' places in the text moved)
            script_lane.sync_from_text(scene, text)


def draw_bar(self, context):
    """The script bar (replaces Blender's text editor header)."""
    from . import script_search
    script_search.draw_button(self.layout, context)
    row = self.layout.row(align=True)
    row.operator("plastron.script_paste", text="Paste", icon='PASTEDOWN')
    row.operator("plastron.script_panels", text="Make", icon='SEQ_STRIP_DUPLICATE')
    row.operator("plastron.script_retime", text="Retime", icon='TIME')
    self.layout.prop(context.scene, script_lane.FOLLOW, text="",
                     icon='LINKED' if script_lane.following(context.scene) else 'UNLINKED')
    pause_row = self.layout.row()
    pause_row.ui_units_x = 5
    pause_row.prop(context.window_manager, "plastron_script_pause", text="Pause", slider=True)
    self.layout.operator("plastron.script_import", text="", icon='FILEBROWSER')


classes = (PLASTRON_OT_script_panels, PLASTRON_OT_script_retime, PLASTRON_OT_script_import, PLASTRON_OT_script_paste)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    lo, hi = CFG["pause_range"]
    bpy.types.WindowManager.plastron_script_pause = bpy.props.FloatProperty(
        name="Pause", description="The pause after each script line (your natural pauses between "
        "sentences): panels made from the script are this much longer than their line takes to read",
        min=lo, max=hi, step=10, precision=1, unit='TIME_ABSOLUTE', get=_get_pause, set=_set_pause)
    from ...core import hidden_ui, handlers
    hidden_ui.replace("TEXT_HT_header", "draw", draw_bar)
    _watch.append(bpy.types.SpaceTextEditor.draw_handler_add(_watch_script, (), 'WINDOW', 'POST_PIXEL'))
    handlers.on_load(_on_load)


def unregister():
    while _watch:
        bpy.types.SpaceTextEditor.draw_handler_remove(_watch.pop(), 'WINDOW')
    if bpy.app.timers.is_registered(_auto_panels):
        bpy.app.timers.unregister(_auto_panels)
    if bpy.app.timers.is_registered(_apply_pause):
        bpy.app.timers.unregister(_apply_pause)
    del bpy.types.WindowManager.plastron_script_pause
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
