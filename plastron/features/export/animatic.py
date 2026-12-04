"""Animatic export (the brief's "one click to export a video of the animatic
with sketches, voice, and temp music").

Renders the timeline as it plays: every panel (re-made at ANIMATIC_SIZE for
the video, not the small timeline picture, from where it starts: camera start
frame and layers at their start), voice, temp sounds and music, to an MP4
(H.264 + AAC; config/export.py). The project's own render settings and
panel pictures are put back afterwards.
"""

import os
import shutil
import tempfile

import bpy
import numpy as np
from bpy_extras.io_utils import ExportHelper

from ...config import export as cfg


def _png_width(path):
    """A PNG's width from its header (Blender's orig_width keeps whatever
    picture the clip showed last)."""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(head[16:20], "big")
    except OSError:
        pass
    from ...config import project_defaults
    return project_defaults.PANEL_IMAGE_SIZE[0]


def _panel_frames(scene, folder, size):
    """Each panel re-made at size into folder; returns {strip: (old dir, old file)}."""
    from ...layers.flatten import flatten
    from ..storyboard import panel_cache
    from ..storyboard.panels import all_panels
    swapped = {}
    from ..motion.bake import baked
    for strip in all_panels(scene):
        mat = strip.plastron_panel.material
        if mat is None or not mat.plastron_stack.enabled or baked(strip):     # (baked: plays its frames)
            continue
        crop, offsets, para = panel_cache.view(strip, mat.plastron_stack)
        rgba = flatten(mat, crop=crop, out_size=size, offsets=offsets, para=para)
        alpha = rgba[..., 3:4]
        rgba[..., :3] = rgba[..., :3] * alpha + panel_cache.paper() * (1.0 - alpha)
        rgba[..., 3] = 1.0
        name = f"animatic_{strip.plastron_panel.uid}.png"
        panel_cache._write(os.path.join(folder, name), np.ascontiguousarray(rgba))
        t = strip.transform
        old_w = _png_width(bpy.path.abspath(os.path.join(strip.directory, strip.elements[0].filename)))
        swapped[strip.name] = (strip.directory, strip.elements[0].filename, t.scale_x, t.scale_y)
        strip.directory = folder + os.sep
        strip.elements[0].filename = name
        # The clip was sized for its small cached picture: the same size in the frame.
        k = old_w / rgba.shape[1]
        t.scale_x, t.scale_y = t.scale_x * k, t.scale_y * k
    return swapped


def _put_back(scene, swapped):
    sed = scene.sequence_editor
    for name, (directory, filename, sx, sy) in swapped.items():
        strip = sed.strips_all.get(name)
        if strip is not None:
            strip.directory = directory
            strip.elements[0].filename = filename
            strip.transform.scale_x, strip.transform.scale_y = sx, sy


# Clips that bring their own pixels (scaled with the frame); the others
# (titles, colours, adjustments, effects) are drawn at the render size.
_SOURCED = {'IMAGE', 'MOVIE', 'SCENE', 'MOVIECLIP', 'MASK'}


def _frame_scale(scene, size):
    """Blender places clips in PIXELS of the project frame: rendering at
    another size (1080p of a 4K project) would crop the middle instead of
    shrinking it (Ollie's 1080p export came out zoomed in 2x). Its own
    resolution_percentage shrinks properly but is a whole number (720p of
    4K = 33.33 %), so every picture clip's position and size (titles: font
    size) is scaled by export / project width for the render. Returns what
    to put back ({name: values}); nothing when the size is the project's or
    has another shape (Shorts places its clips itself)."""
    r = scene.render
    W, H = r.resolution_x, r.resolution_y
    w, h = size
    sed = scene.sequence_editor
    if sed is None or (w, h) == (W, H) or abs(w / W - h / H) > 0.01:
        return {}
    k = w / W
    saved = {}
    for s in sed.strips_all:
        t = getattr(s, "transform", None)
        if s.type == 'SOUND' or t is None:
            continue
        saved[s.name] = (t.offset_x, t.offset_y, t.scale_x, t.scale_y,
                         getattr(s, "font_size", None))
        t.offset_x, t.offset_y = t.offset_x * k, t.offset_y * k
        if s.type in _SOURCED:
            t.scale_x, t.scale_y = t.scale_x * k, t.scale_y * k
        if saved[s.name][4] is not None:
            s.font_size = s.font_size * k
    return saved


def _frame_put_back(scene, saved):
    sed = scene.sequence_editor
    for name, (ox, oy, sx, sy, font) in saved.items():
        s = sed.strips_all.get(name) if sed else None
        if s is None:
            continue
        t = s.transform
        t.offset_x, t.offset_y, t.scale_x, t.scale_y = ox, oy, sx, sy
        if font is not None:
            s.font_size = font


def _settings(scene):
    r = scene.render
    f = r.ffmpeg
    return {
        "r": {k: getattr(r, k) for k in ("resolution_x", "resolution_y", "resolution_percentage",
                                          "filepath", "use_sequencer", "use_compositing")},
        "img": r.image_settings.file_format,
        "media": getattr(r.image_settings, "media_type", None),
        "ff": {k: getattr(f, k) for k in ("format", "codec", "audio_codec", "constant_rate_factor", "audio_bitrate")},
    }


def _restore(scene, saved):
    r = scene.render
    if saved["media"] is not None:
        r.image_settings.media_type = saved["media"]
    r.image_settings.file_format = saved["img"]
    for k, v in saved["ff"].items():
        try:
            setattr(r.ffmpeg, k, v)
        except (TypeError, AttributeError):
            pass
    for k, v in saved["r"].items():
        setattr(r, k, v)


QUALITY = {"HIGH": 'HIGH', "MEDIUM": 'MEDIUM', "LOW": 'LOW', "LOSSLESS": 'LOSSLESS', "PERC_LOSSLESS": 'PERC_LOSSLESS'}


def export(context, path, size=None, frames=None, codec=None, quality=None, audio=None, audio_bitrate=None,
           scene=None, panel_scene=None, panel_size=None, background=False, after=None, label="Animatic"):
    """Render the timeline to path. size: (w, h); frames: (start, end) or
    None; codec / quality / audio / audio_bitrate: export preset values
    (defaults: the animatic's, config/export.py). scene: the scene rendered
    (default: the current one); its panels (or panel_scene's: e.g. the
    timeline a Shorts scene shows) are re-made at panel_size (default: size).
    background: run as Blender's render job with progress in the top bar
    (export/job.py) and put everything back when it ends; after(): more
    putting back (the Shorts keys), run last either way."""
    scene = scene or context.scene
    size = size or cfg.ANIMATIC_SIZE
    saved = _settings(scene)
    range_saved = (scene.frame_start, scene.frame_end)
    folder = tempfile.mkdtemp(prefix="plastron_animatic_")
    panel_scene = panel_scene or scene

    def finish():
        try:
            scene.frame_start, scene.frame_end = range_saved
            _frame_put_back(scene, framed)
            _put_back(panel_scene, swapped)
            _restore(scene, saved)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
            if after is not None:
                after()

    swapped = {}
    framed = {}
    started = False
    try:
        swapped = _panel_frames(panel_scene, folder, panel_size or size)
        framed = _frame_scale(scene, size)
        r = scene.render
        r.resolution_x, r.resolution_y = size
        r.resolution_percentage = 100
        r.use_sequencer = True
        r.use_compositing = False
        if hasattr(r.image_settings, "media_type"):
            r.image_settings.media_type = 'VIDEO'        # (Blender 5: video formats live here)
        r.image_settings.file_format = 'FFMPEG'
        r.ffmpeg.format = cfg.ANIMATIC_FORMAT
        r.ffmpeg.codec = codec or cfg.ANIMATIC_CODEC
        r.ffmpeg.audio_codec = audio or cfg.ANIMATIC_AUDIO
        r.ffmpeg.constant_rate_factor = QUALITY.get(quality, cfg.ANIMATIC_QUALITY) if quality else cfg.ANIMATIC_QUALITY
        if audio_bitrate:
            r.ffmpeg.audio_bitrate = int(audio_bitrate)
        r.filepath = path
        if frames:
            scene.frame_start, scene.frame_end = frames
        if background:
            from . import job
            total = scene.frame_end - scene.frame_start + 1
            started = job.start(context, finish, path, total, label=label)
            return path if started else None
        bpy.ops.render.render(animation=True, scene=scene.name)
    finally:
        if not started:
            finish()
    return path


def still(context, path, size):
    """The picture at the playhead as a PNG at size (panels re-made at that size)."""
    scene = context.scene
    saved = _settings(scene)
    folder = tempfile.mkdtemp(prefix="plastron_still_")
    swapped = _panel_frames(scene, folder, size)
    framed = {}
    r = scene.render
    try:
        framed = _frame_scale(scene, size)
        r.resolution_x, r.resolution_y = size
        r.resolution_percentage = 100
        r.use_sequencer = True
        r.use_compositing = False
        if hasattr(r.image_settings, "media_type"):
            r.image_settings.media_type = 'IMAGE'
        r.image_settings.file_format = 'PNG'
        r.filepath = path
        bpy.ops.render.render(write_still=True)
    finally:
        _frame_put_back(scene, framed)
        _put_back(scene, swapped)
        _restore(scene, saved)
        shutil.rmtree(folder, ignore_errors=True)
    return path


class PLASTRON_OT_export_animatic(bpy.types.Operator, ExportHelper):
    """Export the animatic as a video: panels, voice, temp sounds and music"""
    bl_idname = "plastron.export_animatic"
    bl_label = "Export Animatic"
    filename_ext = ".mp4"
    filter_glob: bpy.props.StringProperty(default="*.mp4", options={'HIDDEN'})

    def execute(self, context):
        from . import job
        if job.running():
            self.report({'WARNING'}, "An export is already running (cancel it with the X in the top bar)")
            return {'CANCELLED'}
        if export(context, self.filepath, background=True) is None:
            self.report({'WARNING'}, "The export couldn't start")
            return {'CANCELLED'}
        self.report({'INFO'}, "Exporting the animatic: progress in the top bar")
        return {'FINISHED'}


def register():
    bpy.utils.register_class(PLASTRON_OT_export_animatic)


def unregister():
    bpy.utils.unregister_class(PLASTRON_OT_export_animatic)
