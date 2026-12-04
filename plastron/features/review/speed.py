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


# --- Plastron's own mix of a piece (no Blender mixdown while playing) --------
#
# Ollie's log: the first piece mixed in 0.39 s, every later one in ~12 s
# (3x longer than it plays): Blender's sound.mixdown shares Blender's audio
# device with the sound already playing, and with a levelled voice (thousands
# of volume keys) it waited on it over and over. Pieces are now mixed here
# straight from the clips' sound files with aud + numpy: each sound clip's
# stretch, times its volume (its keys: fades, level, ducking, mix), added up.

_RATE = 48000
_lengths = {}            # sound file -> its length in seconds (to spot sped-up clips)


def _volume_curves(scene):
    """data_path -> F-curve of every keyed strip volume (fades, gain curves, mix)."""
    from ...timeline import fades
    out = {}
    action = scene.animation_data.action if scene.animation_data else None
    for bag in (fades._bags(action) if action else []):
        for fc in bag.fcurves:
            if fc.data_path.endswith(".volume"):
                out[fc.data_path] = fc
    return out


def _file_seconds(path):
    import aud
    if path not in _lengths:
        snd = aud.Sound(path)
        _lengths[path] = snd.length / snd.specs[0] if snd.specs[0] else 0.0
    return _lengths[path]


def own_mix(scene, first, last):
    """Frames first..last (inclusive) of the project's sound as a stereo
    float32 array at 48 kHz, or None if a clip there needs Blender's own
    mixdown (an info window's sound, a sped-up / slowed sound clip)."""
    import aud
    import numpy as np
    from ..audio import analysis
    from ...timeline import clips
    sed = scene.sequence_editor
    fps = _fps(scene)
    n = int(round((last + 1 - first) / fps * _RATE))
    out = np.zeros((n, 2), np.float32)
    if sed is None:
        return out
    curves = None
    for strip in sed.strips_all:
        a, b = clips.start(strip), clips.end(strip)
        if b <= first or a > last or strip.mute:
            continue
        if strip.type == 'SCENE' and strip.scene is not None and strip.scene_input == 'SEQUENCER':
            return None
        if strip.type != 'SOUND' or strip.sound is None:
            continue
        ch = sed.channels[strip.channel - 1] if strip.channel - 1 < len(sed.channels) else None
        if ch is not None and ch.mute:
            continue
        path = analysis.sound_path(strip.sound)
        media = (strip.content_end - strip.content_start) / fps
        if abs(media - _file_seconds(path)) > 2.0 / fps:          # (retimed: Blender's mixdown)
            return None
        s, e = max(a, first), min(b, last + 1)
        t0 = (s - strip.content_start) / fps + strip.sound_offset
        dur = (e - s) / fps
        if dur <= 0 or t0 < 0:
            continue
        data = aud.Sound(path).limit(t0, t0 + dur).resample(_RATE, False).rechannel(2).data()
        if not len(data):
            continue
        if curves is None:
            curves = _volume_curves(scene)
        fc = curves.get(f'sequence_editor.strips_all["{strip.name}"].volume')
        if fc is not None:
            frames = np.arange(s, e + 1, dtype=np.float64)
            vols = np.array([fc.evaluate(f) for f in frames], np.float32)
            at = (np.arange(len(data)) / _RATE) * fps + s
            gain = np.interp(at, frames, vols).astype(np.float32)[:, None]
        else:
            gain = np.float32(strip.volume)
        if strip.pan:
            pan = max(-1.0, min(1.0, strip.pan))
            gain = gain * np.array([min(1.0, 1.0 - pan), min(1.0, 1.0 + pan)], np.float32)
        at0 = int(round((s - first) / fps * _RATE))
        m = min(len(data), n - at0)
        if m > 0:
            out[at0:at0 + m] += data[:m] * (gain[:m] if np.ndim(gain) == 2 and len(gain) > 1 else gain)
    out *= scene.audio_volume
    return out


def stretched(path, speed, offset_seconds=0.0):
    """The mixdown from offset, sped up with the pitch kept (an aud.Sound).
    path: a sound file, or an aud.Sound already."""
    import aud
    sound = path if isinstance(path, (aud.Sound, aud.Sequence)) else aud.Sound(path)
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
    data = None
    try:
        data = own_mix(scene, first, last)
    except Exception as err:                       # (anything odd: Blender's mixdown)
        _log("own mix failed, using Blender's:", err)
    if data is not None:
        import aud
        import numpy as np
        source = aud.Sound.buffer(np.ascontiguousarray(data), float(_RATE))
    else:
        source = mixdown(context, first, last, _state["n"])
    # (at project time, not sped up: the device speeds up the whole sequence as it plays)
    fps = _fps(scene)
    begin = (first - _state["origin"]) / fps
    end = (last + 1 - _state["origin"]) / fps
    entry = _state["seq"].add(source, begin, end, 0.0)
    _state.setdefault("entries", []).append((first, entry, source))
    _state["next"], _state["n"] = last + 1, _state["n"] + 1
    return True


def _on_mix_changed(scene=None, **_info):
    """(Slider drags change the mix many times a second: re-mix once they settle.)"""
    if not _state["active"]:
        return
    if bpy.app.timers.is_registered(_remix):
        bpy.app.timers.unregister(_remix)
    bpy.app.timers.register(_remix, first_interval=0.15)


def _remix():
    """A volume / mute / solo changed while playing at speed (Ollie:
    "sometimes when I raise the volume I don't actually hear any
    difference": up to two pieces, 8-12 s, were already mixed): the pieces
    not yet heard are dropped and mixed again from where the sound is now."""
    if not _state["active"] or _state["seq"] is None:
        return None
    scene = bpy.data.scenes.get(_state["scene"])
    if scene is None:
        return None
    fps = _fps(scene)
    now = _state["origin"] + int((time.monotonic() - _state["t0"]) * fps * _state["speed"]) + 1
    if now > _state["end"]:
        return None
    kept = []
    for first, entry, source in _state.get("entries", []):
        if first + _chunk_frames(scene) > now:                 # (playing now or still to come)
            try:
                _state["seq"].remove(entry)
            except Exception:
                pass
        else:
            kept.append((first, entry, source))
    _state["entries"] = kept
    _state["next"] = now
    try:
        window = bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=window, scene=scene):
            _add_chunk(bpy.context)                            # (straight away: no gap)
    except Exception as err:
        _log("re-mix failed:", err)
    _log(f"volume changed: sound mixed again from frame {now}")
    return None


def _log(*parts):
    """Timings for when it's slow on a real project: printed, and kept in
    <config>/plastron_speed.log (last session's playback only)."""
    line = " ".join(str(p) for p in parts)
    print("Plastron speed:", line)
    try:
        folder = bpy.utils.user_resource('CONFIG')
        mode = "a" if _state.get("logged") else "w"
        with open(os.path.join(folder, "plastron_speed.log"), mode, encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {line}\n")
        _state["logged"] = True
    except OSError:
        pass


def _feed():
    """Timer while speed playback runs: keep up to two pieces of sound ahead
    of the picture (time from the clock, like the picture: the device's
    position wasn't reliable). At most SPEED_FEED_BUDGET of mixing per tick (Ollie: 1.5x
    "caused my blender to hang": catching up several pieces in one go could
    hold Blender for seconds at a time on a big project); fallen behind, it
    skips to where the picture is. A piece that takes longer to mix than it
    plays means the sound can't keep up: the picture carries on alone."""
    if not _state["active"] or _state["seq"] is None:
        return None
    scene = bpy.data.scenes.get(_state["scene"])
    if scene is None:
        return None
    fps = _fps(scene) * _state["speed"]
    playing = cfg.SPEED_CHUNK_SECONDS / _state["speed"]
    tick = time.monotonic()
    while True:
        played = time.monotonic() - _state["t0"]
        ahead = (_state["next"] - _state["origin"]) / fps - played
        if ahead >= 2 * playing:
            return 0.1
        if ahead < 0:                              # behind: skip to the picture (a gap, no freeze)
            now = _state["origin"] + int(played * fps) + 1
            _log(f"sound behind by {-ahead:.2f} s: skipping from frame {_state['next']} to {now}")
            _state["next"] = max(_state["next"], now)
        t = time.monotonic()
        try:
            window = bpy.context.window_manager.windows[0]
            with bpy.context.temp_override(window=window, scene=scene):
                more = _add_chunk(bpy.context)
        except Exception as err:
            _log("sound piece failed:", err)
            return 0.5
        took = time.monotonic() - t
        _log(f"piece {_state['n']} mixed in {took:.2f} s ({playing:.1f} s of playing)")
        _state["slow_n"] = _state.get("slow_n", 0) + 1 if took > playing else 0
        if _state["slow_n"] >= 3:                  # (three pieces in a row: not a one-off hiccup)
            _state["slow_sound"] = True
            _log("mixing is slower than playing: sound stopped, picture carries on")
            _message(f"Sound can't keep up at {_state['speed']:g}x on this project: picture only")
            return None
        if not more:
            return None
        if time.monotonic() - tick > cfg.SPEED_FEED_BUDGET:   # (never hold Blender long: rest next tick)
            return 0.05


def _message(text):
    try:
        window = bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=window):
            bpy.ops.plastron.export_report('EXEC_DEFAULT', message=text, kind='WARNING')
    except Exception:
        print("Plastron:", text)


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
        t = time.monotonic()
        scene.frame_current = frame
        took = time.monotonic() - t
        if took > 0.25:
            _log(f"frame {frame} took {took:.2f} s")
    return 1.0 / (_fps(scene) * _state["speed"] * 1.5)


def start(context, speed):
    scene = context.scene
    sed = scene.sequence_editor
    # Blender's frames-ahead (prefetch) thread restarts at every jump of the
    # playhead, and the window waits for it to stop (decoding a 4K frame):
    # speed playback jumps every frame, so it's off while it plays.
    _state["prefetch"] = sed.use_prefetch if sed is not None else None
    if sed is not None and sed.use_prefetch:
        sed.use_prefetch = False
    _state.update(logged=False, slow_sound=False, slow_n=0, entries=[])
    _state.update(active=True, handle=None, fps_base=scene.render.fps_base,
                  use_audio=scene.use_audio, sync=scene.sync_mode, speed=speed, seq=None,
                  origin=scene.frame_current, next=scene.frame_current, end=scene.frame_end, n=0,
                  t0=time.monotonic(), scene=scene.name)
    try:
        import aud
        # Pieces go into ONE sequence at project time and the whole of it is
        # sped up as it plays (Ollie: "lots of crackling": each piece used to
        # be sped up on its own, came out a little long and was cut off
        # mid-wave: a click at every join; one stretch has no joins).
        seq = aud.Sequence(2, float(_RATE), _fps(scene), False)
        _state["seq"] = seq
        t = time.monotonic()
        _add_chunk(context)                       # (the first piece now, the rest while it plays)
        _log(f"start at frame {scene.frame_current}, {speed:g}x: first piece mixed in {time.monotonic() - t:.2f} s")
        _state["handle"] = aud.Device().play(stretched(seq, speed) if speed != 1.0 else seq)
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
    sed = scene.sequence_editor
    if sed is not None and not sed.use_prefetch:      # (always back on: Plastron never wants it off)
        sed.use_prefetch = True
    _state["prefetch"] = None
    _state.update(active=False, handle=None, speed=1.0, seq=None, entries=[])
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
    from ...timeline import events, header
    header.add_section(draw_header)
    events.listen("mix_changed", _on_mix_changed)


def unregister():
    stop()
    bpy.utils.unregister_class(PLASTRON_OT_play_speed)
