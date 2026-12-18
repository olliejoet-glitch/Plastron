"""A clip's grade: Blender's Color Balance (lift / gamma / gain), Bright /
Contrast, White Balance and Curves (levels + RGB curves) modifiers on the
clip (added the first time it's graded), plus its saturation and tint.
Hiding a grade (one clip, or every clip at once) mutes the modifiers and
parks the saturation / tint (strip["plastron_grade_park"]) until shown. Values as a plain dict for looks
(presets/grades/) and copy / paste. Grade Everything: one adjustment clip
on the Grade track over the whole project, kept as long as the project."""

import bpy

from ...config import grade as cfg
from ...core import presets
from ...timeline import clips, events, tracks
from ...timeline import pause_prefetch as _stop_prefetch

KIND = "grades"
EVERYTHING = "plastron_grade_all"
HIDDEN = "plastron_grade_off"            # strip: this clip's grade hidden
ALL_HIDDEN = "plastron_grades_off"       # scene: every grade hidden
PARK = "plastron_grade_park"             # strip: its saturation / tint while hidden
NEUTRAL_CURVE = [[0.0, 0.0], [1.0, 1.0]]


def gradable(strip):
    return strip is not None and strip.type != 'SOUND' and hasattr(strip, "modifiers") \
        and hasattr(strip, "color_saturation")


def mods(strip):
    return {t: strip.modifiers.get(n) for n, t in cfg.MODIFIERS}


def is_graded(strip):
    """Graded: it has its colour wheels (older grades may not have Curves yet)."""
    return strip.modifiers.get(cfg.MODIFIERS[0][0]) is not None


def ensure(strip):
    """The clip's grading modifiers (made the first time)."""
    for name, kind in cfg.MODIFIERS:
        if strip.modifiers.get(name) is None:
            m = strip.modifiers.new(name, kind)
            if kind == 'COLOR_BALANCE':
                m.color_balance.correction_method = 'LIFT_GAMMA_GAIN'
            m.mute = hidden(strip)
    return mods(strip)


# --- Saturation / tint (parked while the grade is hidden) ------------------------------

def _has_tint(strip):
    return hasattr(strip.color_multiply, "__len__")


def _get_sat(strip):
    park = strip.get(PARK)
    return park["saturation"] if park is not None else strip.color_saturation


def _get_tint(strip):
    park = strip.get(PARK)
    if park is not None:
        return list(park["multiply"])
    return list(strip.color_multiply) if _has_tint(strip) else [strip.color_multiply] * 3


def _set_sat(strip, v):
    park = strip.get(PARK)
    if park is not None:
        park["saturation"] = v
    else:
        strip.color_saturation = v


def _set_tint(strip, rgb):
    park = strip.get(PARK)
    if park is not None:
        park["multiply"] = list(rgb[:3])
    elif _has_tint(strip):
        strip.color_multiply = rgb[:len(strip.color_multiply)]
    else:
        strip.color_multiply = sum(rgb[:3]) / 3


# --- Curves ----------------------------------------------------------------------------

def curves_values(cm):
    return {"curves": [[list(p.location) for p in c.points] for c in cm.curves],
            "black": list(cm.black_level), "white": list(cm.white_level)}


def set_curves(cm, curves=None, black=None, white=None):
    """Points per curve (combined, R, G, B), each [[x, y], ...]."""
    if curves is not None:
        for c, pts in zip(cm.curves, curves):
            pts = sorted(pts) if len(pts) >= 2 else NEUTRAL_CURVE
            while len(c.points) > len(pts):
                c.points.remove(c.points[-1])
            while len(c.points) < len(pts):
                c.points.new(0.5, 0.5)
            for p, (x, y) in zip(c.points, pts):
                p.location = (x, y)
    if black is not None:
        cm.black_level = black[:3]
    if white is not None:
        cm.white_level = white[:3]
    cm.update()


# --- Hiding a grade --------------------------------------------------------------------

def hidden(strip, scene=None):
    scene = scene or bpy.context.scene
    return bool(strip.get(HIDDEN)) or bool(scene is not None and scene.get(ALL_HIDDEN))


def sync(strip, scene=None):
    """Its modifiers muted / its saturation and tint parked while hidden (only
    what differs is written: writing is a scene change)."""
    if not gradable(strip):
        return
    off = hidden(strip, scene)
    for name, _kind in cfg.MODIFIERS:
        m = strip.modifiers.get(name)
        if m is not None and m.mute != off:
            m.mute = off
    park = strip.get(PARK)
    if off and park is None and is_graded(strip):
        strip[PARK] = {"saturation": strip.color_saturation, "multiply": _get_tint(strip)}
        if strip.color_saturation != 1.0:
            strip.color_saturation = 1.0
        if _has_tint(strip) and tuple(strip.color_multiply) != (1.0,) * len(strip.color_multiply):
            strip.color_multiply = (1.0,) * len(strip.color_multiply)
        elif not _has_tint(strip) and strip.color_multiply != 1.0:
            strip.color_multiply = 1.0
    elif not off and park is not None:
        sat, tint = park["saturation"], list(park["multiply"])
        del strip[PARK]
        _set_sat(strip, sat)
        _set_tint(strip, tint)


def sync_all(scene):
    for s in clips.all_clips(scene):
        if gradable(s) and (is_graded(s) or s.get(PARK) is not None):
            sync(s, scene)


def values(strip):
    m = mods(strip)
    cb, bc, wb = m['COLOR_BALANCE'], m['BRIGHT_CONTRAST'], m['WHITE_BALANCE']
    out = {"saturation": _get_sat(strip), "multiply": _get_tint(strip)}
    if cb is not None:
        out.update(lift=list(cb.color_balance.lift), gamma=list(cb.color_balance.gamma),
                   gain=list(cb.color_balance.gain))
    if bc is not None:
        out.update(bright=bc.bright, contrast=bc.contrast)
    if wb is not None:
        out.update(white=list(wb.white_value))
    if m['CURVES'] is not None:
        c = curves_values(m['CURVES'].curve_mapping)
        out.update(curves=c["curves"], black_level=c["black"], white_level=c["white"])
    return out


def apply(strip, vals, reset=False):
    """Set the grade from a dict (missing values: unchanged, or neutral if reset)."""
    m = ensure(strip)
    neutral = {"lift": [1, 1, 1], "gamma": [1, 1, 1], "gain": [1, 1, 1], "bright": 0.0, "contrast": 0.0,
               "saturation": 1.0, "multiply": [1, 1, 1], "white": [1, 1, 1],
               "curves": [NEUTRAL_CURVE] * 4, "black_level": [0, 0, 0], "white_level": [1, 1, 1]}
    vals = dict(neutral, **vals) if reset else vals
    cb = m['COLOR_BALANCE'].color_balance
    for key in ("lift", "gamma", "gain"):
        if key in vals:
            setattr(cb, key, vals[key][:3])
    if "bright" in vals:
        m['BRIGHT_CONTRAST'].bright = vals["bright"]
    if "contrast" in vals:
        m['BRIGHT_CONTRAST'].contrast = vals["contrast"]
    if "white" in vals:
        m['WHITE_BALANCE'].white_value = vals["white"][:3]
    if "saturation" in vals:
        _set_sat(strip, vals["saturation"])
    if "multiply" in vals:
        _set_tint(strip, list(vals["multiply"]))
    if any(k in vals for k in ("curves", "black_level", "white_level")):
        set_curves(m['CURVES'].curve_mapping, vals.get("curves"), vals.get("black_level"), vals.get("white_level"))


def apply_look(strip, look):
    """A look starts from neutral."""
    apply(strip, {k: v for k, v in look.items() if k not in ("name", "order", "built_in", "file")}, reset=True)


# --- Grade Everything ------------------------------------------------------------------

def grade_track(scene):
    for track in tracks.all_tracks(scene):
        if track.kind == 'VIDEO' and tracks.name(scene, track) == cfg.GRADE_TRACK:
            return track
    return tracks.add(scene, 'VIDEO', track_name=cfg.GRADE_TRACK)


def everything_clip(scene, make=False):
    clip = next((s for s in clips.top_clips(scene) if s.get(EVERYTHING)), None)
    if clip is None and make:
        ch = tracks.channel_of(scene, grade_track(scene))
        end = max([clips.end(s) for s in clips.top_clips(scene)] + [scene.frame_start + 1])
        _stop_prefetch(scene)          # (Blender's frames-ahead thread off before the timeline changes)
        clip = clips.editor(scene).strips.new_effect("Grade Everything", 'ADJUSTMENT', ch,
                                                     scene.frame_start, length=end - scene.frame_start)
        clip[EVERYTHING] = True
        ensure(clip)
        events.clips_changed(scene)
    return clip


def _follow(scene, **_info):
    """Grade Everything lasts as long as the project."""
    clip = everything_clip(scene)
    if clip is None:
        return
    others = [s for s in clips.top_clips(scene) if s != clip]
    if not others:
        return
    start = min(scene.frame_start, min(clips.start(s) for s in others))
    end = max(clips.end(s) for s in others)
    if (clips.start(clip), clips.end(clip)) != (start, end):
        clips._set(clip, start, end)


# --- Operators ---------------------------------------------------------------------------

def selected_gradable(context):
    return [s for s in clips.top_clips(context.scene) if s.select and gradable(s)]


_clipboard = {}


class PLASTRON_OT_grade_start(bpy.types.Operator):
    """Grade the selected clips (adds their colour wheels)"""
    bl_idname = "plastron.grade_start"
    bl_label = "Grade This Clip"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        chosen = selected_gradable(context)
        for s in chosen:
            ensure(s)
        return {'FINISHED'} if chosen else {'CANCELLED'}


class PLASTRON_OT_grade_reset(bpy.types.Operator):
    """Put the selected clips' grade back to neutral"""
    bl_idname = "plastron.grade_reset"
    bl_label = "Reset Grade"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        for s in selected_gradable(context):
            apply(s, {}, reset=True)
        return {'FINISHED'}


class PLASTRON_OT_grade_copy(bpy.types.Operator):
    """Copy the selected clip's grade"""
    bl_idname = "plastron.grade_copy"
    bl_label = "Copy Grade"

    def execute(self, context):
        strip = context.scene.sequence_editor.active_strip
        if not gradable(strip):
            return {'CANCELLED'}
        _clipboard.clear()
        _clipboard.update(values(strip))
        self.report({'INFO'}, "Grade copied")
        return {'FINISHED'}


class PLASTRON_OT_grade_paste(bpy.types.Operator):
    """Paste the copied grade onto the selected clips"""
    bl_idname = "plastron.grade_paste"
    bl_label = "Paste Grade"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(_clipboard)

    def execute(self, context):
        for s in selected_gradable(context):
            apply(s, dict(_clipboard), reset=True)
        return {'FINISHED'}


class PLASTRON_OT_grade_look(bpy.types.Operator):
    """Give the selected clips this look"""
    bl_idname = "plastron.grade_look"
    bl_label = "Look"
    bl_options = {'REGISTER', 'UNDO'}
    look: bpy.props.StringProperty()

    def execute(self, context):
        look = next((p for p in presets.all_presets(KIND) if p["name"] == self.look), None)
        chosen = selected_gradable(context)
        if look is None or not chosen:
            return {'CANCELLED'}
        for s in chosen:
            apply_look(s, look)
        return {'FINISHED'}


class PLASTRON_OT_grade_everything(bpy.types.Operator):
    """Grade the whole picture at once (an adjustment clip over everything, on the Grade track)"""
    bl_idname = "plastron.grade_everything"
    bl_label = "Grade Everything"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        clip = everything_clip(scene, make=True)
        for s in clips.all_clips(scene):
            s.select = s == clip
        scene.sequence_editor.active_strip = clip
        return {'FINISHED'}


def _targets(context):
    return [s for s in selected_gradable(context) if is_graded(s)]


class PLASTRON_OT_grade_toggle(bpy.types.Operator):
    """Hide / show the selected clips' grade (to compare with the original)"""
    bl_idname = "plastron.grade_toggle"
    bl_label = "Hide / Show Grade"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        from ...core.views import typing
        return context.scene is not None and context.scene.sequence_editor is not None and not typing(context)

    def execute(self, context):
        chosen = _targets(context)
        if not chosen:
            self.report({'INFO'}, "Select a graded clip")
            return {'CANCELLED'}
        hide = not all(s.get(HIDDEN) for s in chosen)     # (any showing: hide them all)
        for s in chosen:
            if hide:
                s[HIDDEN] = True
            elif HIDDEN in s:
                del s[HIDDEN]
            sync(s, context.scene)
        self.report({'INFO'}, "Grade hidden" if hide else "Grade showing")
        return {'FINISHED'}


class PLASTRON_OT_grade_toggle_all(bpy.types.Operator):
    """Hide / show every clip's grade at once (Grade Everything too)"""
    bl_idname = "plastron.grade_toggle_all"
    bl_label = "Hide / Show All Grades"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        from ...core.views import typing
        return context.scene is not None and not typing(context)

    def execute(self, context):
        scene = context.scene
        if scene.get(ALL_HIDDEN):
            del scene[ALL_HIDDEN]
        else:
            scene[ALL_HIDDEN] = True
        sync_all(scene)
        self.report({'INFO'}, "All grades hidden" if scene.get(ALL_HIDDEN) else "All grades showing")
        return {'FINISHED'}


class PLASTRON_MT_grade_looks(bpy.types.Menu):
    bl_label = "Looks"

    def draw(self, context):
        for p in presets.all_presets(KIND):
            self.layout.operator("plastron.grade_look", text=p["name"]).look = p["name"]


classes = (PLASTRON_OT_grade_start, PLASTRON_OT_grade_reset, PLASTRON_OT_grade_copy, PLASTRON_OT_grade_paste,
           PLASTRON_OT_grade_look, PLASTRON_OT_grade_everything, PLASTRON_OT_grade_toggle,
           PLASTRON_OT_grade_toggle_all, PLASTRON_MT_grade_looks)


def register():
    presets.register_kind(KIND, apply=lambda preset, context=None: None, capture=lambda context=None: {})
    for cls in classes:
        bpy.utils.register_class(cls)
    events.listen("clips_changed", _follow)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
