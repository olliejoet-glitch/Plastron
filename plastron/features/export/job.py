"""A video export running in the background (Ollie: "exporting a 42 min
video for about 15 mins and it's still not done. would love a progress bar").

Export Video / Export Animatic used to render with a blocking call, so
Plastron froze with no sign of how far it had got. Now they start Blender's
own render job (INVOKE, no render window): the top bar shows Blender's
progress bar with its cancel X (template_running_jobs) and, next to it,
Plastron's "Exporting 1234 / 60480 frames  ·  12 min left" (frames counted
by render_post, the time left from the pace so far). When the job ends
(render_complete) or is cancelled (render_cancel / Esc / the X), the
project's own settings are put back (finish) from a timer.
"""

import time

import bpy

from ...config import export as cfg
from ...core import handlers

last = {"outcome": None}   # "done" / "cancelled" of the last export (tests, messages)
_job = {}   # active: label, path, total, done, t0, finish (callable), ended (None / "done" / "cancelled")


def running():
    return bool(_job.get("active"))


def start(context, finish, path, total, label="Video"):
    """Start Blender's render job for the scene as set up. finish(): puts
    the project back (run once, after the job ends). Returns True if the
    job started (else finish has already run)."""
    prefs = context.preferences.view
    display = prefs.render_display_type
    _job.clear()
    _job.update(active=True, label=label, path=path, total=max(1, int(total)), done=0,
                t0=time.monotonic(), finish=finish, ended=None,
                display=display)
    try:
        prefs.render_display_type = 'NONE'          # no render window: the top bar shows progress
        result = bpy.ops.render.render('INVOKE_DEFAULT', animation=True, scene=context.scene.name)
    except Exception:
        _end()
        raise
    if 'RUNNING_MODAL' not in result:
        _end()
        return False
    bpy.app.timers.register(_redraw, first_interval=cfg.EXPORT_PROGRESS_REDRAW)
    return True


def progress():
    """(done, total, seconds_left or None)."""
    done, total = _job.get("done", 0), _job.get("total", 1)
    left = None
    if done >= cfg.EXPORT_ETA_AFTER_FRAMES:
        pace = (time.monotonic() - _job["t0"]) / done
        left = pace * (total - done)
    return done, total, left


def _clock(seconds):
    seconds = int(round(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    if h:
        return f"{h} h {m:02d} min"
    if m:
        return f"{m} min" if m >= 10 else f"{m} min {s:02d} s"
    return f"{s} s"


def text():
    done, total, left = progress()
    out = f"Exporting {_job.get('label', 'Video')}: {done} / {total} frames ({100 * done // total} %)"
    out += f"  ·  {_clock(left)} left" if left is not None else "  ·  working out time left..."
    return out


def draw(layout):
    """Top bar: the progress line (Blender's bar + X sit beside it)."""
    if running():
        layout.label(text=text(), icon='RENDER_ANIMATION')


def _redraw():
    if not running():
        return None
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'TOPBAR':
                area.tag_redraw()
    return cfg.EXPORT_PROGRESS_REDRAW


def _on_frame(*_args):
    if running():
        _job["done"] = min(_job["total"], _job["done"] + 1)


def _on_done(*_args):
    if running() and _job["ended"] is None:
        _job["ended"] = "done"
        bpy.app.timers.register(_end, first_interval=0.05)


def _on_cancel(*_args):
    if running() and _job["ended"] is None:
        _job["ended"] = "cancelled"
        bpy.app.timers.register(_end, first_interval=0.05)


def _end():
    """Put the project back and say how it went."""
    if not _job:
        return None
    if bpy.app.is_job_running('RENDER'):       # its thread may still be reading the clips
        return 0.1
    finish, ended = _job.get("finish"), _job.get("ended")
    _job["active"] = False
    last["outcome"] = ended
    try:
        bpy.context.preferences.view.render_display_type = _job.get("display", 'WINDOW')
        if finish is not None:
            finish()
        scene = bpy.context.scene
        if scene is not None:                  # frame hooks stood aside: catch the canvas up
            scene.frame_set(scene.frame_current)
    finally:
        took = time.monotonic() - _job.get("t0", time.monotonic())
        msg = (f"{_job.get('label', 'Video')} saved ({_clock(took)}): {_job.get('path', '')}"
               if ended == "done" else
               f"Export cancelled after {_job.get('done', 0)} frames" if ended == "cancelled" else None)
        _job.clear()
        if msg:
            _report(msg, 'INFO' if ended == "done" else 'WARNING')
    return None


def _report(msg, kind):
    print("Plastron:", msg)
    try:
        bpy.ops.plastron.export_report('EXEC_DEFAULT', message=msg, kind=kind)
    except Exception:
        pass


class PLASTRON_OT_export_report(bpy.types.Operator):
    """(internal) Show an export's outcome in the top bar"""
    bl_idname = "plastron.export_report"
    bl_label = "Export Report"
    bl_options = {'INTERNAL'}
    message: bpy.props.StringProperty()
    kind: bpy.props.StringProperty(default='INFO')

    def execute(self, context):
        self.report({self.kind}, self.message)
        return {'FINISHED'}


def register():
    bpy.utils.register_class(PLASTRON_OT_export_report)
    handlers.HOLD_FRAME_HANDLERS.append(running)
    from ... import timeline
    timeline.HOLDERS.append(running)
    timeline.HOLD_UNCAPPED.append(running)
    handlers.add("render_post", _on_frame)
    handlers.add("render_complete", _on_done)
    handlers.add("render_cancel", _on_cancel)


def unregister():
    if running in handlers.HOLD_FRAME_HANDLERS:
        handlers.HOLD_FRAME_HANDLERS.remove(running)
    from ... import timeline
    for hold in (timeline.HOLDERS, timeline.HOLD_UNCAPPED):
        if running in hold:
            hold.remove(running)
    if bpy.app.timers.is_registered(_redraw):
        bpy.app.timers.unregister(_redraw)
    bpy.utils.unregister_class(PLASTRON_OT_export_report)
