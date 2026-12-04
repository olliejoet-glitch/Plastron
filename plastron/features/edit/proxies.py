"""Half-size preview copies of footage (Ollie: "the frame rate is really
jittery": the preview decoded his full-size phone video every frame).

Clips were set to play from Blender's proxies (PREVIEW_SIZE /
PROXY_BUILD in config/edit.py), but Blender only MAKES them when asked:
placed footage now has them built in the background (Blender's own job,
progress in the top bar), and footage in a project that's missing them is
built when the project opens. They live next to the footage in BL_proxy/.
Renders / exports never use them.
"""

import os

import bpy

from ...config import edit as cfg
from ...core import handlers
from ...timeline import clips, ripple

SIZES = {"build_25": "25", "build_50": "50", "build_75": "75", "build_100": "100"}


def _folder(strip):
    if strip.proxy.use_proxy_custom_directory:
        folder = bpy.path.abspath(strip.proxy.directory)
    else:
        folder = os.path.join(os.path.dirname(bpy.path.abspath(strip.filepath)), "BL_proxy")
    return os.path.join(folder, os.path.basename(strip.filepath))


def _file(strip, key):
    return os.path.join(_folder(strip), f"proxy_{SIZES[key]}.avi")


def _key(size):
    """'PROXY_25' -> 'build_25' (None: a size without copies: the original)."""
    key = "build_" + size.split("_")[-1] if size.startswith("PROXY_") else None
    return key if key in SIZES and key != "build_100" else None


def _shown_keys():
    """Copies the open previews are set to use."""
    out = set()
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'SEQUENCE_EDITOR' and area.spaces[0].view_type == 'PREVIEW':
                key = _key(area.spaces[0].proxy_render_size)
                if key:
                    out.add(key)
    return out


def wanted(extra=None):
    """Sizes of copies footage should have: PROXY_BUILD, the size the
    preview shows, and extra (a size just chosen)."""
    out = set(cfg.PROXY_BUILD) | _shown_keys()
    if extra:
        out.add(extra)
    return out


def proxy_files(strip, keys=None):
    """Where Blender keeps (or will keep) this clip's preview copies."""
    return [_file(strip, k) for k in sorted(keys if keys is not None else wanted())]


def has_copy(strip, size):
    """Can strip play from copies at this preview size (or doesn't need one)?"""
    key = _key(size)
    if key is None or strip.type != 'MOVIE' or not strip.use_proxy:
        return True
    if not os.path.exists(bpy.path.abspath(strip.filepath)):
        return True
    return getattr(strip.proxy, key) and os.path.exists(_file(strip, key))


def missing(strip, extra=None):
    return (strip.type == 'MOVIE' and strip.use_proxy and cfg.PREVIEW_SIZE != 'SCENE'
            and os.path.exists(bpy.path.abspath(strip.filepath))
            and not all(os.path.exists(p) for p in proxy_files(strip, wanted(extra))))


def stale(strip):
    """Copies made at a lower quality than PROXY_QUALITY (made again)."""
    return (strip.type == 'MOVIE' and strip.use_proxy and cfg.PREVIEW_SIZE != 'SCENE'
            and strip.proxy.quality < cfg.PROXY_QUALITY and os.path.exists(bpy.path.abspath(strip.filepath)))


_building = set()        # (scene name, clip name) whose copies are being made


def building(scene):
    """How many clips' preview copies are still being made."""
    left = set()
    sed = scene.sequence_editor if scene else None
    for sc_name, name in _building:
        strip = sed.strips_all.get(name) if sed and sc_name == scene.name else None
        if strip is not None and missing(strip, _wanted.get("key")):
            left.add((sc_name, name))
    _building.intersection_update(left | {b for b in _building if b[0] != (scene.name if scene else "")})
    return len(left)


def build(scene, strips, extra=None):
    """Have Blender make the preview copies of these clips (in the
    background; extra: a size key just chosen). Only copies that are
    missing are made (Ollie: "kinda slow again": a left-on overwrite
    remade every copy); all of them only when their quality is raised.
    Returns how many were started."""
    todo = [s for s in strips if missing(s, extra) or stale(s)]
    over = ripple._timeline_override()
    if not todo or over is None:
        return 0
    want = wanted(extra)
    for s in todo:
        upgrade = s.proxy.quality < cfg.PROXY_QUALITY
        for attr in SIZES:                         # (sizes wanted + those already made, so they play)
            on = attr in want or (attr != "build_100" and os.path.exists(_file(s, attr)))
            if getattr(s.proxy, attr) != on:
                setattr(s.proxy, attr, on)
        if upgrade:
            s.proxy.quality = cfg.PROXY_QUALITY
        if s.proxy.use_overwrite != upgrade:       # (only the old, blockier copies are replaced)
            s.proxy.use_overwrite = upgrade
    sed = clips.editor(scene)
    was = {s: s.select for s in sed.strips_all}
    for s in was:
        s.select = s in todo
    try:
        with bpy.context.temp_override(**over, scene=scene):
            bpy.ops.sequencer.rebuild_proxy('INVOKE_DEFAULT')    # (a background job: EXEC builds them right there, freezing Plastron)
    except RuntimeError as err:
        print("Plastron: couldn't make preview copies:", err)
        return 0
    finally:
        for s, sel in was.items():
            try:
                s.select = sel
            except ReferenceError:
                pass
    _building.update((scene.name, s.name) for s in todo)
    return len(todo)


def _on_load(scene):
    if scene is None or scene.sequence_editor is None:
        return

    def later():
        from ...core.handlers import rendering
        if rendering():                     # a video export is reading the clips
            return 1.0
        sc = bpy.data.scenes.get(scene_name)
        if sc is not None and sc.sequence_editor is not None:
            build(sc, [s for s in sc.sequence_editor.strips_all if s.type == 'MOVIE'])
        return None
    scene_name = scene.name
    bpy.app.timers.register(later, first_interval=1.5)


# --- The preview size menu -------------------------------------------------

_wanted = {}        # "size": a size chosen before its copies were made (switched to once they are)


def _label(size):
    return next((label for s, label in cfg.PREVIEW_SIZES if s == size), size.replace("PROXY_", "") + "%")


def _previews():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'SEQUENCE_EDITOR' and area.spaces[0].view_type == 'PREVIEW':
                yield area, area.spaces[0]


def set_size(scene, size):
    """Show the preview at size. Returns how many clips' copies have to be
    made first (0: switched now)."""
    from ... import timeline
    footage = [s for s in clips.editor(scene).strips_all if s.type == 'MOVIE'] if scene.sequence_editor else []
    lacking = [s for s in footage if not has_copy(s, size)]
    if lacking:
        _wanted.update(size=size, scene=scene.name, key=_key(size))
        build(scene, lacking, _key(size))
        if not bpy.app.timers.is_registered(_switch_when_ready):
            bpy.app.timers.register(_switch_when_ready, first_interval=1.0)
        return len(lacking)
    _wanted.clear()
    timeline.pause_prefetch(scene)        # (the frames-ahead thread may be decoding at the old size)
    for area, space in _previews():
        if space.proxy_render_size != size:
            space.proxy_render_size = size
            area.tag_redraw()
    return 0


def _switch_when_ready():
    if not _wanted:
        return None
    from ...core.handlers import rendering
    scene = bpy.data.scenes.get(_wanted.get("scene", ""))
    if scene is None:
        _wanted.clear()
        return None
    if rendering() or building(scene):
        return 1.0
    if set_size(scene, _wanted["size"]):        # (still missing: made again; check later)
        return 2.0
    return None


class PLASTRON_OT_preview_size(bpy.types.Operator):
    """How big the preview plays footage: smaller plays more smoothly
    (from its preview copies, made in the background)"""
    bl_idname = "plastron.preview_size"
    bl_label = "Preview Size"
    bl_options = {'INTERNAL'}
    size: bpy.props.StringProperty()

    def execute(self, context):
        n = set_size(context.scene, self.size)
        if n:
            self.report({'INFO'}, f"Making {_label(self.size)} preview copies ({n} clip{'s' if n > 1 else ''}): "
                        "the preview switches when they're ready")
        return {'FINISHED'}


class PLASTRON_MT_preview_size(bpy.types.Menu):
    bl_label = "Preview Size"

    def draw(self, context):
        for size, label in cfg.PREVIEW_SIZES:
            self.layout.operator(PLASTRON_OT_preview_size.bl_idname, text=label).size = size


def draw_size(layout, context):
    space = context.space_data
    now = getattr(space, "proxy_render_size", "")
    text = _label(now)
    if _wanted:
        text += f" (making {_label(_wanted['size'])}...)"
    layout.menu("PLASTRON_MT_preview_size", text=text)


def register():
    bpy.utils.register_class(PLASTRON_OT_preview_size)
    bpy.utils.register_class(PLASTRON_MT_preview_size)
    from ...timeline import header
    header.SIZE_DRAW.append(draw_size)
    handlers.on_load(_on_load)


def unregister():
    from ...timeline import header
    if draw_size in header.SIZE_DRAW:
        header.SIZE_DRAW.remove(draw_size)
    if bpy.app.timers.is_registered(_switch_when_ready):
        bpy.app.timers.unregister(_switch_when_ready)
    _wanted.clear()
    bpy.utils.unregister_class(PLASTRON_MT_preview_size)
    bpy.utils.unregister_class(PLASTRON_OT_preview_size)
