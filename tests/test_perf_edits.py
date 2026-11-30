"""Edits stay quick on a big timeline (Ollie: "navigating and moving clips
has got really slow again"): what runs after an edit, profiled."""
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
panels = h.module("features.storyboard.panels")
tracks = h.module("timeline.tracks")
bake = h.module("features.motion.bake")
shots = h.module("features.scene3d.shots")


def prof(label, func, n=3):
    pr = cProfile.Profile()
    t0 = time.monotonic()
    pr.enable()
    for _ in range(n):
        func()
    pr.disable()
    dt = (time.monotonic() - t0) / n
    s = io.StringIO()
    pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(18)
    print(f"PERF {label}: {dt:.3f} s\n" + s.getvalue())
    return dt


def steps():
    yield 1.0
    sc = bpy.context.scene
    folder = os.path.join(bpy.app.tempdir, "perf")
    os.makedirs(folder, exist_ok=True)
    movie = os.path.join(folder, "long.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc=size=160x90:rate=24:duration=600",
                    "-f", "lavfi", "-i", "sine=frequency=220:duration=600",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", movie], check=True)
    track = next(t for t in tracks.video_tracks(sc) if t.ripple)
    ch = tracks.channel_of(sc, track)
    for s in list(clips.on_channel(sc, ch)):
        ripple.remove(sc, s)
    made = [panels.create(sc, ch, 1 + i * 48, 48) for i in range(60)]
    for s in made[:4]:                                # (some animated)
        shots.key(sc, s, shots.CARD_PROPS, clips.start(s), ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 1.0))
        shots.set_card(sc, s, (2.0, 0.0, 0.0), (0, 0, 0), 1.0, clips.end(s) - 1)
    media.place(sc, movie, frame=1)
    yield 1.0
    sc = bpy.context.scene
    t0 = time.monotonic()
    with events.batch():
        for f in range(1 + 12, 600 * 24, 24):
            ripple.split(sc, [c for c in clips.top_clips(sc) if clips.start(c) < f < clips.end(c)
                              and c.type in {'MOVIE', 'SOUND'}], f)
    print("SPLIT", round(time.monotonic() - t0, 1), "clips", len(clips.top_clips(sc)))
    yield 1.0
    sc = bpy.context.scene
    t_changed = prof("clips_changed", lambda: events.clips_changed(bpy.context.scene))
    prof("bake.needs", lambda: (bake._forget(), bake.needs(bpy.context.scene)))
    prof("bake.check", lambda: bake.check(bpy.context.scene))
    area = h.area('VIEW_3D')

    def redraw_all():
        for a in bpy.context.screen.areas:
            a.tag_redraw()
        bake._forget()
        h.redraw()
    prof("redraw all (after an edit)", redraw_all)
    # Ums shown on a long transcribed recording cut into hundreds of pieces.
    ums = h.module("features.voice.ums")
    transcribe = h.module("features.voice.transcribe")
    words = " ".join(("um" if i % 15 == 0 else f"word{i}") for i in range(1800))   # (~3 words/s over 10 min)
    os.environ["PLASTRON_FAKE_WORDS"] = words
    for c in clips.top_clips(bpy.context.scene):
        c.select = False
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='FIND')
    for _ in range(600):
        yield 0.1
        if not transcribe.busy():
            break
    yield 0.5
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='FIND')
    print("UMS found", len(ums.found(bpy.context.scene)))
    t_find = prof("ums find (after any edit, while ums are shown)", lambda: (ums._dirty(), ums.found(bpy.context.scene)))
    t_edit = prof("clips_changed + redraw with ums shown", lambda: (events.clips_changed(bpy.context.scene), redraw_all()))
    h.check("ums shown on a long recording in hundreds of pieces: finding them again after an edit is quick",
            len(ums.found(bpy.context.scene)) >= 100 and t_find < 0.2, (len(ums.found(bpy.context.scene)), t_find))
    h.check("...and a whole edit (timeline refresh + redraw) stays well under a second", t_edit < 0.8, t_edit)
    h.check("timeline refresh after an edit with ~1260 clips stays quick", t_changed < 0.5, t_changed)


h.run(steps())
