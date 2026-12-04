"""Raising a track's / clip's volume is HEARD (Ollie: "sometimes when I
raise the volume I don't actually hear any difference"): Blender's own mix
(what plays) gets louder, for plain clips, faded clips and levelled clips."""
import os
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import harness as h  # noqa: E402
import numpy as np  # noqa: E402

media = h.module("features.edit.media")
speed = h.module("features.review.speed")
clips = h.module("timeline.clips")
tracks = h.module("timeline.tracks")
fades = h.module("timeline.fades")


def loud(a, b):
    import aud
    with h.override('SEQUENCE_EDITOR'):
        path = speed.mixdown(bpy.context, a, b)
    d = aud.Sound(path).data()
    return float(np.sqrt(np.mean(d.astype(np.float64) ** 2)))


def steps():
    yield 1.0
    sc = bpy.context.scene
    folder = os.path.join(bpy.app.tempdir, "vol")
    os.makedirs(folder, exist_ok=True)
    wav = os.path.join(folder, "voice.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "sine=frequency=300:duration=8", "-af", "volume=0.05", "-ar", "48000", wav], check=True)
    made = media.place(sc, wav, frame=1)
    yield 0.5
    clip = made[0]
    track = tracks.track_of_clip(sc, clip)
    a, b = clips.start(clip) + 30, clips.start(clip) + 90
    cases = []

    def case(label):
        cases.append(label)

    for label, setup in (("plain", None), ("faded", "fade"), ("levelled", "level"), ("faded + levelled", "both")):
        sc = bpy.context.scene
        track.volume = 1.0
        clip.plastron.volume = 1.0
        if setup in ("fade", "both"):
            fades.set_fade(sc, clip, 'IN', 12)
        if setup in ("level", "both"):
            s, e = clips.start(clip), clips.end(clip)
            fades.set_gain(clip, [(s, 1.0), ((s + e) // 2, 1.2), (e, 1.0)], "level")
            fades.touched(clip)
            h.module("timeline.events").emit("mix_changed", sc)
        for _ in range(5):
            yield 0.1
        base = loud(a, b)
        track.volume = 4.0
        for _ in range(5):
            yield 0.1
        up_track = loud(a, b)
        track.volume = 1.0
        clip.plastron.volume = 4.0
        for _ in range(5):
            yield 0.1
        up_clip = loud(a, b)
        print("VOL", label, round(base, 4), round(up_track, 4), round(up_clip, 4))
        h.check(f"{label}: track volume 400 % is heard ~4x louder", 3.5 < up_track / max(base, 1e-9) < 4.5,
                (base, up_track))
        h.check(f"{label}: clip volume 400 % is heard ~4x louder", 3.5 < up_clip / max(base, 1e-9) < 4.5,
                (base, up_clip))
    # While playing: raise it mid-play, then check what plays next.
    track.volume = 1.0
    clip.plastron.volume = 1.0
    for _ in range(3):
        yield 0.1
    base = loud(a, b)
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.screen.animation_play()
    yield 0.3
    track.volume = 4.0
    yield 0.3
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    yield 0.3
    h.check("raised while playing: heard louder", 3.5 < loud(a, b) / max(base, 1e-9) < 4.5, (base, loud(a, b)))

    # At 1.5x the sound is mixed up to two pieces ahead: a change is mixed in
    # again straight away, not heard 8-12 s later.
    track.volume = 1.0
    sc = bpy.context.scene
    sc.frame_current = clips.start(clip)
    for _ in range(3):
        yield 0.1
    with h.override('SEQUENCE_EDITOR'):
        speed.start(bpy.context, 1.5)
    for _ in range(4):
        yield 0.1
    rms = lambda src: float(np.sqrt(np.mean(src.data().astype(np.float64) ** 2)))
    before = [rms(src) for _f, _e, src in speed._state["entries"]]
    track.volume = 4.0
    for _ in range(6):
        yield 0.1
    after = speed._state["entries"]
    newest = rms(after[-1][2]) if after else 0.0
    speed.stop(sc)
    track.volume = 1.0
    h.check("1.5x: raising the volume mixes the sound still to come again, louder",
            before and after and 3.0 < newest / max(max(before), 1e-9) < 4.5, (before, newest))

    # A project saved while Blender's frames-ahead reading was off (speed
    # playback, a drag, a crash's autosave) plays slowly for good: Plastron
    # puts it back on when a project opens (Ollie: "slow at normal speed too").
    sc = bpy.context.scene
    sc.sequence_editor.use_prefetch = False
    path = os.path.join(bpy.app.tempdir, "prefetch_off.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    yield 1.0
    h.check("a project saved with frames-ahead reading off opens with it back on",
            bpy.context.scene.sequence_editor.use_prefetch)

h.run(steps())
