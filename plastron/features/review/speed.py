"""Speed playback (the brief's "play at 1.5x or 2x with the voice kept at
normal pitch"). Timeline header: 1x / 1.5x / 2x.

At 1.5x / 2x: the project's sound is mixed down, time-stretched with its
pitch kept (Blender's own audio library, Audaspace), and played from the
playhead while the picture plays at fps x speed with the project's own
sound muted. When playback stops everything is put back as it was. Nothing
in the project changes.

The sound is mixed SPEED_CHUNK_SECONDS at a time (Ollie: the speed buttons
"don't work": on an hour's project mixing everything first took minutes):
the first piece before playing, the next ones from a timer while it plays,
each added to an Audaspace Sequence the device is already playing.

The picture: a timer moves the playhead at speed x fps (frames dropped to
keep time). Blender's own playback with fps_base / speed was used first,
but changing fps_base makes Blender redo every animated sound's volume over
the whole project: 11 s each way after Level Voice.
"""
import time

import os

import bpy

from ...config import review as cfg
from ...core import handlers

_state = {"active": False, "handle": None, "fps_base": 1.0, "use_audio": True, "sync": 'AUDIO_SYNC',
          "speed": 1.0, "seq": None, "next": 0, "origin": 0, "end": 0, "n": 0}


def mix_path(n=0):
    return os.path.join(bpy.app.tempdir, f"plastron_speed_mix_{n % 8}.wav")


def mixdown(context, first=None, last=None, n=0):
    """The project's sound (frames first..last, inclusive; default: its
    range) as one WAV (fast: no picture)."""
    path = mix_path(n)
    scene = context.scene
    keep = scene.frame_start, scene.frame_end
    try:
        if first is not None:
            scene.frame_start, scene.frame_end = first, last
        with context.temp_override(scene=scene):
            bpy.ops.sound.mixdown(filepath=path, check_existing=False, container='WAV', codec='PCM',
                                  format='S16', mixrate=48000, channels='STEREO')
    finally:
        if (scene.frame_start, scene.frame_end) != keep:
            scene.frame_end = max(keep[1], scene.frame_start)
            scene.frame_start, scene.frame_end = keep
    return path


def stretched(path, speed, offset_seconds=0.0):
    """The mixdown from offset, sped up with the pitch kept (an aud.Sound)."""
    import aud
    sound = aud.Sound(path)
    if offset_seconds > 0:
        sound = sound.limit(offset_seconds, 10 ** 6)
    return sound.timeStretchPitchScale(1.0 / speed, 1.0)


def _fps(scene):
    return scene.render.fps / scene.render.fps_base


def _chunk_frames(scene):
    return max(1, round(cfg.SPEED_CHUNK_SECONDS * _fps(scene)))


def _add_chunk(context):
    """Mix the next piece of sound and add it to the playing sequence.
    False when the project's end has been reached."""
    scene = context.scene
    first = _state["next"]
    if first > _state["end"]:
        return False
    last = min(_state["end"], first + _chunk_frames(scene) - 1)
    sound = stretched(mixdown(context, first, last, _state["n"]), _state["speed"])
    # (not cached: the device stretches it as it plays; stretching here froze the picture)
    fps = _fps(scene) * _state["speed"]                     # (picture frames per second at speed)
    begin = (first - _state["origin"]) / fps
    end = (last + 1 - _state["origin"]) / fps
    _state["seq"].add(sound, begin, end, 0.0)
    _state["next"], _state["n"] = last + 1, _state["n"] + 1
    return True


def _feed():
    """Timer while speed playback runs: keep two pieces of sound ahead of the
    picture (time from the clock, like the picture: the device's position
    wasn't reliable). A piece that fails is logged and tried again; the
    timer never gives up while playing (Ollie: "the sound often stops")."""
    if not _state["active"] or _state["seq"] is None:
        return None
    scene = bpy.data.scenes.get(_state["scene"])
    if scene is None:
        return None
    fps = _fps(scene) * _state["speed"]
    for _ in range(8):                               # (catch up in one go if it fell behind)
        played = time.monotonic() - _state["t0"]
        ahead = (_state["next"] - _state["origin"]) / fps - played
        if ahead >= 2 * cfg.SPEED_CHUNK_SECONDS / _state["speed"]:
            break
        try:
            window = bpy.context.window_manager.windows[0]
            with bpy.context.temp_override(window=window, scene=scene):
                if not _add_chunk(bpy.context):
                    return None                     # (the project's end: all mixed)
        except Exception as err:
            print("Plastron: speed playback sound piece failed:", err)
            break
    return 0.1


def _picture():
    """Timer: the playhead at speed x fps since the start (frames dropped)."""
    if not _state["active"]:
        return None
    try:
        window = bpy.context.window_manager.windows[0]
    except (IndexError, AttributeError):
        return None
    scene = bpy.data.scenes.get(_state["scene"])
    if scene is None:
        _state["active"] = False
        return None
    if window.screen.is_animation_playing:           # (Space / K while playing at speed: stop)
        with bpy.context.temp_override(window=window):
            bpy.ops.screen.animation_cancel(restore_frame=False)
        stop(scene)
        return None
    frame = _state["origin"] + int((time.monotonic() - _state["t0"]) * _fps(scene) * _state["speed"])
    if frame > _state["end"]:
        stop(scene)
        return None
    if frame != scene.frame_current:
        scene.frame_current = frame
    return 1.0 / (_fps(scene) * _state["speed"] * 1.5)


def start(context, speed):
    scene = context.scene
    _state.update(active=True, handle=None, fps_base=scene.render.fps_base,
                  use_audio=scene.use_audio, sync=scene.sync_mode, speed=speed, seq=None,
                  origin=scene.frame_current, next=scene.frame_current, end=scene.frame_end, n=0,
                  t0=time.monotonic(), scene=scene.name)
    try:
        import aud
        seq = aud.Sequence(2, 48000.0, _fps(scene) * speed, False)
        _state["seq"] = seq
        _add_chunk(context)                       # (the first piece now, the rest while it plays)
        _state["handle"] = aud.Device().play(seq)
        bpy.app.timers.register(_feed, first_interval=0.1)
    except Exception as err:             # no sound device / nothing to mix: picture only
        print("Plastron: speed playback without sound:", err)
    scene.use_audio = False
    _state["t0"] = time.monotonic()      # (after the first piece is mixed)
    bpy.app.timers.register(_picture, first_interval=0.0)


def stop(scene=None):
    """Put the project back as it was (playback stopped)."""
    if not _state["active"]:
        return
    scene = scene or bpy.context.scene
    handle = _state["handle"]
    if handle is not None:
        try:
            handle.stop()
        except Exception:
            pass
    if abs(scene.render.fps_base - _state["fps_base"]) > 1e-9:
        scene.render.fps_base = _state["fps_base"]
    scene.use_audio = _state["use_audio"]
    _state.update(active=False, handle=None, speed=1.0, seq=None)
    for timer in (_feed, _picture):
        if bpy.app.timers.is_registered(timer):
            bpy.app.timers.unregister(timer)
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            area.tag_redraw()


def current():
    return _state["speed"] if _state["active"] else 1.0


_chosen = [1.0]     # the speed picked in the header: play (Space, the play button, L) uses it


def chosen():
    return _chosen[0]


class PLASTRON_OT_play_speed(bpy.types.Operator):
    """Play at this speed (the voice keeps its pitch): stays chosen, so play
    (Space, the play button) uses it; while playing it switches straight away"""
    bl_idname = "plastron.play_speed"
    bl_label = "Playback Speed"
    speed: bpy.props.FloatProperty(default=1.5)

    def execute(self, context):
        _chosen[0] = self.speed
        normal = abs(self.speed - 1.0) < 1e-6
        if _state["active"]:                          # (playing at a speed: switch)
            stop(context.scene)
            if normal:
                bpy.ops.screen.animation_play()
            else:
                start(context, self.speed)
        elif context.screen.is_animation_playing and not normal:
            bpy.ops.screen.animation_cancel(restore_frame=False)
            start(context, self.speed)
        for area in context.screen.areas:
            area.tag_redraw()
        return {'FINISHED'}


def draw_header(layout, context):
    row = layout.row(align=True)
    for speed in cfg.SPEEDS:
        label = f"{speed:g}×"
        op = row.operator("plastron.play_speed", text=label, depress=abs(chosen() - speed) < 1e-6)
        op.speed = speed


def _recording():
    try:
        from ..voice import record
        return record.recording()
    except Exception:
        return False


def _before_playback(scene, *_args):
    """Blender's playback is starting (Space, the play button, L): at a
    chosen speed other than 1x, Plastron's speed playback takes over
    (never while recording a voice take)."""
    if _state["active"] or abs(chosen() - 1.0) < 1e-6 or _recording():
        return
    if not bpy.app.timers.is_registered(_take_over):
        bpy.app.timers.register(_take_over, first_interval=0.0)


def _take_over():
    if _state["active"] or abs(chosen() - 1.0) < 1e-6 or _recording():
        return None
    for window in bpy.context.window_manager.windows:
        if window.screen.is_animation_playing:
            with bpy.context.temp_override(window=window, screen=window.screen):
                bpy.ops.screen.animation_cancel(restore_frame=False)
                start(bpy.context, chosen())
            break
    return None


def _before_save(*_args):
    """Never save the project with its sound switched off for speed playback."""
    stop()


def _on_load(scene):
    """A project saved mid speed playback (older Plastron) has its sound off
    and its rate sped up: put both back (Plastron has no other sound-off switch)."""
    if scene is None or _state["active"]:
        return
    if not scene.use_audio:
        scene.use_audio = True
    base = scene.render.fps_base
    if abs(base - 1.0) > 1e-6:
        for speed in cfg.SPEEDS:                  # (fps_base / speed was saved: undo it)
            if abs(speed - 1.0) > 1e-6 and abs(base * speed - 1.0) < 1e-4:
                scene.render.fps_base = 1.0


def register():
    bpy.utils.register_class(PLASTRON_OT_play_speed)
    handlers.add("animation_playback_pre", _before_playback)
    handlers.add("save_pre", _before_save)
    handlers.on_load(_on_load)
    from ...timeline import header
    header.add_section(draw_header)


def unregister():
    stop()
    bpy.utils.unregister_class(PLASTRON_OT_play_speed)
