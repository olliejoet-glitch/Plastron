"""A failed transcription mustn't slow Plastron down (Ollie: "plastron is
now quite slow when navigating after a failed transcription")."""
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
ums = h.module("features.voice.ums")
transcribe = h.module("features.voice.transcribe")
takes = h.module("features.voice.takes")


def redraw_time(n=8):
    area = h.area('SEQUENCE_EDITOR')
    t0 = time.monotonic()
    for _ in range(n):
        area.tag_redraw()
        h.redraw()
    return (time.monotonic() - t0) / n


def profile_redraws():
    pr = cProfile.Profile()
    pr.enable()
    redraw_time(5)
    pr.disable()
    s = io.StringIO()
    pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(25)
    print("PROFILE\n" + s.getvalue())


def steps():
    yield 1.0
    sc = bpy.context.scene
    folder = os.path.join(bpy.app.tempdir, "fail")
    os.makedirs(folder, exist_ok=True)
    movie = os.path.join(folder, "talk.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc=size=160x90:rate=24:duration=60",
                    "-f", "lavfi", "-i", "sine=frequency=220:duration=60",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", movie], check=True)
    made = media.place(sc, movie, frame=1)
    sound = next(s for s in made if s.type == 'SOUND')
    yield 0.5
    sc = bpy.context.scene
    with events.batch():                              # (Ollie's timeline is cut up)
        for f in range(1 + 12, 60 * 24, 12):
            ripple.split(sc, [c for c in clips.top_clips(sc) if clips.start(c) < f < clips.end(c)], f)
    events.clips_changed(sc)
    yield 1.0
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.sequencer.view_all()
    yield 0.5
    before = redraw_time()
    print("REDRAW BEFORE", round(before, 4))
    os.environ["PLASTRON_FAKE_FAIL"] = "out of memory"
    for s in clips.top_clips(sc):
        s.select = False
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='FIND')
    for _ in range(300):
        yield 0.1
        if not transcribe.busy():
            break
    os.environ.pop("PLASTRON_FAKE_FAIL")
    yield 1.0
    sc = bpy.context.scene
    voice = [s for s in clips.top_clips(sc) if takes.is_voice(s)]
    h.check("(the transcription failed)", voice and all(takes.active_take(s).status == 'FAILED' for s in voice),
            {takes.active_take(s).status for s in voice})
    after = redraw_time()
    print("REDRAW AFTER", round(after, 4))
    profile_redraws()
    t0 = time.monotonic()
    for f in range(1, 400, 20):
        sc.frame_set(f)
        yield 0.0
    scrub = (time.monotonic() - t0) / 20
    print("SCRUB AFTER", round(scrub, 4))
    h.check("after a failed transcription, the timeline redraws as fast as before",
            after < before * 1.5 + 0.02, (before, after))
    h.check("...and nothing is left running or waiting (no job retried over and over)",
            not transcribe.busy() and not bpy.app.timers.is_registered(transcribe._tick))


h.run(steps())
