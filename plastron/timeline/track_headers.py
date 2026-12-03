"""Track headers: Plastron's ripple / solo / volume controls, drawn in the
timeline's channel column next to Blender's own name, mute and lock.

Shared component: every mode's timeline uses it. Layout and colours are in
config/timeline.py. Clicks are handled by plastron.track_header_click
(timeline/ops.py), using widgets() below for hit-testing.
"""

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from ..config import timeline as cfg
from ..core.theme import _color
from . import tracks


def _bar_power():
    """volume = MAX * p ** k with p = VOLUME_BAR_MIDDLE giving 1.0."""
    import math
    top, mid = max(1.0001, cfg.TRACK_VOLUME_MAX), min(0.95, max(0.05, cfg.VOLUME_BAR_MIDDLE))
    return math.log(1.0 / top) / math.log(mid)


def bar_to_volume(p):
    """A place along the header's volume bar (0..1) -> track volume."""
    p = min(1.0, max(0.0, p))
    return cfg.TRACK_VOLUME_MAX * p ** _bar_power()


def volume_to_bar(volume):
    v = min(1.0, max(0.0, volume / cfg.TRACK_VOLUME_MAX))
    return v ** (1.0 / _bar_power())



def _ui(px):
    return px * bpy.context.preferences.system.ui_scale


def _main(area):
    return next(r for r in area.regions if r.type == 'WINDOW')


# Rows are measured on the timeline's main region: the channel column's own
# view isn't kept in step with it by Blender, but their rows always line up.
def row_span(area, region, ch):
    """(bottom, top) pixel y, in region's coordinates, of a channel row."""
    main = _main(area)
    v2d = main.view2d
    offset = main.y - region.y
    return (v2d.view_to_region(0, ch, clip=False)[1] + offset,
            v2d.view_to_region(0, ch + 1, clip=False)[1] + offset)


def widgets(area, region, scene):
    """[(track index, widget id, (x0, y0, x1, y1))] for every visible widget."""
    out = []
    size = _ui(cfg.HEADER_TOGGLE_PX)
    for i, track in tracks.visible_tracks(scene):
        y0, y1 = row_span(area, region, tracks.channel(i))
        if y1 < 0 or y0 > region.height:
            continue
        h = min(size, (y1 - y0) * 0.8)
        yc = (y0 + y1) / 2
        x = region.width - _ui(cfg.HEADER_NATIVE_BUTTONS_PX)
        for wid, _label, kinds in reversed(cfg.HEADER_WIDGETS):
            if track.kind not in kinds:
                continue
            w = _ui(cfg.HEADER_VOLUME_PX) if wid == "VOLUME" else h
            out.append((i, wid, (x - w, yc - h / 2, x, yc + h / 2)))
            x -= w + _ui(cfg.HEADER_GAP_PX)
    return out


def hit(area, region, scene, x, y):
    for i, wid, (x0, y0, x1, y1) in widgets(area, region, scene):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return i, wid, (x0, y0, x1, y1)
    return None


def row_at(area, region, scene, y):
    """Track index of the row at pixel y (region coordinates), or None."""
    main = _main(area)
    ch = int(main.view2d.region_to_view(0, y + region.y - main.y)[1])
    return tracks.index_of_channel(scene, ch)


def _rect(shader, x0, y0, x1, y1, colour):
    shader.uniform_float("color", colour)
    batch_for_shader(shader, 'TRI_FAN', {"pos": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]}).draw(shader)


def _c(name, alpha=None):
    c = list(_color(cfg.HEADER_COLORS[name]))
    if alpha is not None:
        c[3] = alpha
    return c


def draw():
    context = bpy.context
    scene = context.scene
    area, region = context.area, context.region
    if scene is None or not hasattr(scene, "plastron_timeline"):
        return
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    active = tracks.active(scene)
    labels = {wid: label for wid, label, _k in cfg.HEADER_WIDGETS}

    for i, track in tracks.visible_tracks(scene):
        y0, y1 = row_span(area, region, tracks.channel(i))
        is_active = active and track.uid == active.uid
        if is_active:
            _rect(shader, 0, y0 + 1, region.width, y1 - 1, _c("active_row", cfg.ACTIVE_HEADER_ALPHA))
        marker = "active_track" if is_active else (
            {"VIDEO": "video_track", "SCRIPT": "script_track"}.get(track.kind, "audio_track"))
        _rect(shader, 0, y0 + 1, _ui(4 if is_active else 3), y1 - 1, _c(marker))

    font = 0
    blf.size(font, _ui(11))
    for i, wid, (x0, y0, x1, y1) in widgets(area, region, scene):
        track = scene.plastron_timeline.tracks[i]
        if wid == "VOLUME":
            _rect(shader, x0, y0, x1, y1, _c("volume_back"))
            fill = volume_to_bar(track.volume)
            _rect(shader, x0, y0, x0 + (x1 - x0) * fill, y1, _c("volume_fill"))
            text = f"{round(track.volume * 100)}%"
        else:
            on = getattr(track, wid.lower())
            _rect(shader, x0, y0, x1, y1, _c("toggle_on" if on else "toggle_off"))
            text = labels[wid]
        tw, th = blf.dimensions(font, text)
        blf.position(font, (x0 + x1 - tw) / 2, (y0 + y1 - th) / 2 + 1, 0)
        blf.color(font, *_c("toggle_text"))
        blf.draw(font, text)
    gpu.state.blend_set('NONE')


def draw_active_row():
    """The active track's row across the timeline: a faint tint, edged."""
    context = bpy.context
    scene, region = context.scene, context.region
    if scene is None or not hasattr(scene, "plastron_timeline"):
        return
    from ..core.views import is_timeline
    if not is_timeline(context.space_data):
        return
    active = tracks.active(scene)
    ch = tracks.channel_of(scene, active) if active else None
    if ch is None:
        return
    v2d = region.view2d
    y0 = v2d.view_to_region(0, ch, clip=False)[1]
    y1 = v2d.view_to_region(0, ch + 1, clip=False)[1]
    if y1 < 0 or y0 > region.height:
        return
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    _rect(shader, 0, y0, region.width, y1, _c("active_row", cfg.ACTIVE_ROW_ALPHA))
    edge = _c("active_row", cfg.ACTIVE_ROW_EDGE_ALPHA)
    _rect(shader, 0, y0, region.width, y0 + 1, edge)
    _rect(shader, 0, y1 - 1, region.width, y1, edge)
    gpu.state.blend_set('NONE')


_handles = []


def register():
    _handles.append(('CHANNELS', bpy.types.SpaceSequenceEditor.draw_handler_add(
        draw, (), 'CHANNELS', 'POST_PIXEL')))
    _handles.append(('WINDOW', bpy.types.SpaceSequenceEditor.draw_handler_add(
        draw_active_row, (), 'WINDOW', 'POST_PIXEL')))


def unregister():
    for region_type, handle in _handles:
        bpy.types.SpaceSequenceEditor.draw_handler_remove(handle, region_type)
    _handles.clear()
