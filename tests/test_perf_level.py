"""Edits stay quick after Level Voice (Ollie: "it's got weirdly slow after
using the level voice button"): a long recording with a busy level curve,
whole and cut into hundreds of pieces."""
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
level = h.module("features.audio.level")
fades = h.module("timeline.fades")

MIN = int(os.environ.get("PLASTRON_LEVEL_MINUTES", "10"))


def prof(label, func, n=3):
    pr = cProfile.Profile()
    t0 = time.monotonic()
    pr.enable()
    for _ in range(n):
        func()
    pr.disable()
    dt = (time.monotonic() - t0) / n
    s = io.StringIO()
    pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(14)
    print(f"PERF {label}: {dt:.3f} s\n" + s.getvalue())
    return dt


def sounds(sc):
    return [c for c in clips.top_clips(sc) if c.type == 'SOUND']


def steps():
    yield 1.0
    sc = bpy.context.scene
    folder = os.path.join(bpy.app.tempdir, "perf")
    os.makedirs(folder, exist_ok=True)
    wav = os.path.join(folder, "voice.wav")
    # A "voice" whose loudness wanders all the time (leaning in and out).
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"anoisesrc=d={MIN * 60}:c=pink:r=48000:a=0.3",
                    "-af", "volume='0.15+0.85*abs(sin(t*1.7)*sin(t*0.31))':eval=frame", wav], check=True)
    h.module("core.modes").switch_to("Audio")
    yield 1.0
    media.place(sc, wav, frame=1)
    yield 0.5
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.sequencer.view_all()
    for _ in range(40):                       # (waveforms are built in the background)
        h.redraw()
        yield 0.25
    sc = bpy.context.scene
    clip = sounds(sc)[0]
    for c in clips.top_clips(sc):
        c.select = c == clip
    def frames():
        for f in range(100, 100 + 48 * 10, 48):
            bpy.context.scene.frame_set(f)

    def redraw():
        for a in bpy.context.screen.areas:
            a.tag_redraw()
        h.redraw()
    b_redraw = prof("redraw before levelling", redraw)
    b_frames = prof("10 frame changes before levelling", frames, n=1)
    t0 = time.monotonic()
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.level_voice()
    t_level = time.monotonic() - t0
    n_pts = len(sc.sequence_editor.strips_all[clip.name].sound[level.KEY]) // 2
    print("LEVEL", round(t_level, 2), "s,", n_pts, "points")
    h.check("Level Voice made a busy curve on a long recording", n_pts > 1000, n_pts)
    a_redraw = prof("redraw after levelling", redraw)
    a_frames = prof("10 frame changes after levelling", frames, n=1)
    print("BEFORE/AFTER redraw", b_redraw, a_redraw, "frames", b_frames, a_frames)
    t_one = prof("clips_changed, one long levelled clip", lambda: events.clips_changed(bpy.context.scene))

    with events.batch():
        for f in range(1 + 24, MIN * 60 * 24, 48):
            ripple.split(sc, [c for c in sounds(sc) if clips.start(c) < f < clips.end(c)], f)
    yield 0.5
    sc = bpy.context.scene
    print("PIECES", len(sounds(sc)))
    t_many = prof("clips_changed, levelled recording in pieces", lambda: events.clips_changed(bpy.context.scene))
    first = sorted(sounds(sc), key=clips.start)[0]
    t_move = prof("moving one piece", lambda: (clips.apply(bpy.context.scene, {first: (clips.start(first),
                                                clips.end(first) - 1)}), events.clips_changed(bpy.context.scene)), n=1)
    h.check("one long levelled clip: a timeline refresh stays quick", t_one < 0.2, t_one)
    h.check("a levelled recording in hundreds of pieces: a timeline refresh stays quick", t_many < 0.4, t_many)
    h.check("...and an edit too", t_move < 0.6, t_move)
    h.check("Level Voice itself is quick on a long recording", t_level < 8, t_level)


h.run(steps())
