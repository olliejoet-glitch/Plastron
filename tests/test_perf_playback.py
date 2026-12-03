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

MIN = int(os.environ.get("PLASTRON_LEVEL_MINUTES", "20"))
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


def blender_updates(label):
    """Blender's own work after an edit (depsgraph), a playhead click, a selection."""
    sc = bpy.context.scene
    pieces = sorted(sounds(sc), key=clips.start)
    p = pieces[len(pieces) // 2]
    times = {}
    t0 = time.monotonic()
    clips.apply(sc, {p: (clips.start(p), clips.end(p) - 1)})
    bpy.context.view_layer.update()
    times["edit"] = time.monotonic() - t0
    t0 = time.monotonic()
    sc.frame_set(sc.frame_current + 100)
    times["frame"] = time.monotonic() - t0
    t0 = time.monotonic()
    p.select = not p.select
    bpy.context.view_layer.update()
    times["select"] = time.monotonic() - t0
    t0 = time.monotonic()
    p.volume = p.volume
    bpy.context.view_layer.update()
    times["volume"] = time.monotonic() - t0
    print("UPDATES", label, {k: round(v, 3) for k, v in times.items()})
    return times


def redraws(label, n=5):
    """Timeline redraws (what navigating costs), Blender's drawing included."""
    area = h.area('SEQUENCE_EDITOR')
    h.redraw()
    t0 = time.monotonic()
    for _ in range(n):
        area.tag_redraw()
        bpy.ops.wm.redraw_timer(type='DRAW_WIN', iterations=1)
    dt = (time.monotonic() - t0) / n
    print(f"REDRAW {label}: {dt * 1000:.0f} ms")
    return dt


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
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.sequencer.view_all()
    yield 0.5
    r0 = redraws("pieces, not levelled")
    u0 = blender_updates("not levelled")
    yield from play(f"{len(sounds(sc))} pieces, not levelled")
    for c in clips.top_clips(sc):
        c.select = c.type == 'SOUND'
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.level_voice()
    yield 0.5
    count = [0]
    count[0] = 0
    events.listen("clips_changed", lambda *a, **k: count.__setitem__(0, count[0] + 1))
    for _ in range(20):
        yield 0.1
    print("IDLE refreshes in 2 s after levelling:", count[0])
    fades = h.module("timeline.fades")
    unkeyed = [c.name for c in sounds(bpy.context.scene) if fades.gain_points(c, "level") and fades.SIG not in c]
    h.check("every levelled piece gets its level (pieces between two curve points too)", not unkeyed,
            unkeyed[:5])
    r1 = redraws("pieces, levelled")
    u1 = blender_updates("levelled")
    count[0] = 0
    for _ in range(20):
        yield 0.1
    print("IDLE refreshes in 2 s after an edit:", count[0])
    h.check("...and after an edit too", count[0] <= 2, count[0])
    for k in u0:
        h.check(f"Blender's own update ({k}) as quick after levelling", u1[k] < 2 * u0[k] + 0.05, (u0[k], u1[k]))
    yield from play("pieces, levelled")
    h.check("navigating (timeline redraws) as quick after levelling as before", r1 < 1.3 * r0 + 0.01, (r0, r1))
    h.check("playback after levelling as quick as before", out[2] > 0.8 * out[1], out)
    speed = h.module("features.review.speed")
    t0 = time.monotonic()
    speed.mixdown(bpy.context, 2000, 2000 + 359)
    print("SPEED mixdown 15 s:", round(time.monotonic() - t0, 2))
    t0 = time.monotonic()
    import aud
    snd = aud.Sound(speed.mix_path(0)).timeStretchPitchScale(0.5, 1.0).cache()
    print("SPEED stretch+cache:", round(time.monotonic() - t0, 2))
    pr = cProfile.Profile()
    t0 = time.monotonic()
    pr.enable()
    with h.override('SEQUENCE_EDITOR'):
        speed.start(bpy.context, 2.0)
    pr.disable()
    t_start = time.monotonic() - t0
    st = io.StringIO()
    pstats.Stats(pr, stream=st).sort_stats("cumulative").print_stats(15)
    print("SPEED profile\n" + st.getvalue())
    print("SPEED start", round(t_start, 2), "s")
    # Pieces mixed WHILE playing (Ollie's log: first 0.39 s, then 12 s each on his project).
    pieces = []
    real_add = speed._add_chunk

    def timed(context):
        t = time.monotonic()
        out_ = real_add(context)
        pieces.append(round(time.monotonic() - t, 2))
        return out_
    speed._add_chunk = timed
    for _ in range(60):
        yield 0.1
        if len(pieces) >= 3:
            break
    speed._add_chunk = real_add
    print("SPEED pieces while playing:", pieces)
    speed.stop(bpy.context.scene)
    yield 0.3
    h.check("pieces of sound mixed while playing are quick too (well under the 3 s they play at 2x)",
            pieces and max(pieces) < 1.0, pieces)
    h.check("2x starts playing quickly on an hour's project", t_start < 1.0, t_start)


h.run(steps())
