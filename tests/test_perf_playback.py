"""Playback speed with a long recording cut into many pieces, before and
after Level Voice (Ollie: "playback is still extremely slow")."""
import cProfile
import io
import os
import pstats
import subprocess
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import harness as h  # noqa: E402

media = h.module("features.edit.media")
clips = h.module("timeline.clips")
ripple = h.module("timeline.ripple")
events = h.module("timeline.events")

MIN = int(os.environ.get("PLASTRON_LEVEL_MINUTES", "60"))
_n = [0]


def _tick(scene, *_a):
    _n[0] += 1


def sounds(sc):
    return [c for c in clips.top_clips(sc) if c.type == 'SOUND']


def play(label, seconds=4.0):
    sc = bpy.context.scene
    sc.frame_current = 2000
    _n[0] = 0
    pr = cProfile.Profile()
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.screen.animation_play()
    t0 = time.monotonic()
    pr.enable()
    while time.monotonic() - t0 < seconds:
        yield 0.05
    pr.disable()
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    fps = _n[0] / (time.monotonic() - t0)
    s = io.StringIO()
    pstats.Stats(pr, stream=s).sort_stats("tottime").print_stats(12)
    print(f"PLAY {label}: {fps:.1f} fps (sync {sc.sync_mode})\n" + s.getvalue())
    out.append(fps)


out = []


def steps():
    yield 1.0
    bpy.app.handlers.frame_change_post.append(_tick)
    sc = bpy.context.scene
    folder = os.path.join(bpy.app.tempdir, "perf")
    os.makedirs(folder, exist_ok=True)
    wav = os.path.join(folder, "voice.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"anoisesrc=d={MIN * 60}:c=pink:r=48000:a=0.3",
                    "-af", "volume='0.15+0.85*abs(sin(t*1.7)*sin(t*0.31))':eval=frame", wav], check=True)
    h.module("core.modes").switch_to("Audio")
    yield 1.0
    media.place(sc, wav, frame=1)
    yield 0.5
    sc = bpy.context.scene
    yield from play("one clip, not levelled")
    with events.batch():
        for f in range(1 + 24, MIN * 60 * 24, 48):
            ripple.split(sc, [c for c in sounds(sc) if clips.start(c) < f < clips.end(c)], f)
    yield 0.5
    sc = bpy.context.scene
    yield from play(f"{len(sounds(sc))} pieces, not levelled")
    for c in clips.top_clips(sc):
        c.select = c.type == 'SOUND'
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.level_voice()
    yield 0.5
    yield from play("pieces, levelled")
    h.check("playback after levelling as quick as before", out[2] > 0.8 * out[1], out)
    speed = h.module("features.review.speed")
    t0 = time.monotonic()
    with h.override('SEQUENCE_EDITOR'):
        speed.start(bpy.context, 2.0)
    t_start = time.monotonic() - t0
    print("SPEED start", round(t_start, 2), "s")
    yield 1.0
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    yield 0.3
    h.check("2x starts playing quickly on an hour's project", t_start < 1.0, t_start)


h.run(steps())
