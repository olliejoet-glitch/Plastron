"""The um checker (features/voice/ums.py): footage sound transcribed, ums
found and lit, separated into their own clips (video too), deleted with
ripple (the clips after close up, picture and sound stay in sync)."""
import os
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import harness as h  # noqa: E402

media = h.module("features.edit.media")
clips = h.module("timeline.clips")
tracks = h.module("timeline.tracks")
ums = h.module("features.voice.ums")
transcribe = h.module("features.voice.transcribe")
takes = h.module("features.voice.takes")


def steps():
    yield 1.0
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    folder = os.path.join(bpy.app.tempdir, "ums")
    os.makedirs(folder, exist_ok=True)
    movie = os.path.join(folder, "talk.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24:duration=7",
                    "-f", "lavfi", "-i", "sine=frequency=220:duration=7",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", movie], check=True)
    made = media.place(sc, movie, frame=100)
    video = next(s for s in made if s.type == 'MOVIE')
    sound = next(s for s in made if s.type == 'SOUND')
    media.place(sc, movie, frame=clips.end(video))
    yield 0.3
    for s in clips.top_clips(sc):
        s.select = s == sound
    os.environ["PLASTRON_FAKE_WORDS"] = "so um this is uh really good"
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='TRANSCRIBE')
    for _ in range(200):
        yield 0.1
        if not transcribe.busy():
            break
    yield 0.3
    sc = bpy.context.scene
    sound = sc.sequence_editor.strips_all[sound.name]
    h.check("footage sound gets a transcript (Transcribe in the Ums pop-up)",
            takes.is_voice(sound) and len(takes.words(takes.active_take(sound))) == 7,
            takes.words(takes.active_take(sound)) if takes.is_voice(sound) else None)
    # Ums Whisper left out: a voiced stretch in a gap between words.
    import numpy as np
    env = np.full(300, -60.0)                     # 6 s of quiet at 20 ms steps
    for a, b in ((0.0, 1.0), (2.0, 3.0), (4.5, 5.5)):  # three words, loud
        env[int(a / 0.02):int(b / 0.02)] = -12.0
    env[int(1.4 / 0.02):int(1.8 / 0.02)] = -16.0  # an "um" with no word (gap 1-2 s)
    env[int(3.3 / 0.02):int(3.6 / 0.02)] = -45.0  # a quiet breath (gap 3-4.5 s): not an um
    env[int(4.0 / 0.02):int(4.05 / 0.02)] = -14.0 # a click, too short: not an um
    words = [("one", 0.0, 1.0), ("two", 2.0, 3.0), ("three", 4.5, 5.5)]
    got = ums.gap_sounds(env, words)
    h.check("a voiced sound between words with no word of its own counts as an um",
            len(got) == 1 and abs(got[0][0] - 1.4) < 0.07 and abs(got[0][1] - 1.8) < 0.07, got)

    found = ums.find(sc)
    h.check("Find: the two ums in it (in both clips of that footage: 4)",
            [takes.words(takes.active_take(u[0]))[u[3]][0] for u in found] == ["um", "uh", "um", "uh"], found)
    h.check("...each with half the gap either side", all(f1 - f0 >= 0.5 * 7 / 7 * fps * 0.8 for _s, f0, f1, _i in found),
            [(f0, f1) for _s, f0, f1, _i in found])
    um_frames = sum(f1 - f0 for _s, f0, f1, _i in found)
    vch = video.channel

    def span():
        on = clips.on_channel(bpy.context.scene, vch)
        return max(map(clips.end, on)) - min(map(clips.start, on))
    total = span()
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='FIND')
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.sequencer.view_all()
    h.redraw()
    yield 0.5
    h.screenshot("ums_found")

    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='SEPARATE')
    yield 0.3
    sc = bpy.context.scene
    marked = ums.marked(sc)
    h.check("Separate: each um is its own clip, the picture with it (8 clips), selected",
            len(marked) == 8 and sorted(s.type for s in marked) == ['MOVIE'] * 4 + ['SOUND'] * 4
            and all(s.select for s in marked) and not any(s.select for s in clips.top_clips(sc) if s not in marked),
            [(s.name, s.type) for s in marked])
    h.screenshot("ums_separated")

    # Choosing which ums go (Ollie): Shift+click one to keep it; Delete takes the rest.
    keep = sorted((s for s in marked if s.type == 'SOUND'), key=clips.start)[0]
    keep_name = keep.name
    area = h.area('SEQUENCE_EDITOR')
    reg = h.region(area)
    x, y = reg.view2d.view_to_region((clips.start(keep) + clips.end(keep)) / 2, keep.channel + 0.5, clip=False)
    h.move(reg.x + x, reg.y + y)
    yield 0.2
    h._event('LEFT_SHIFT', 'PRESS')
    h._event('LEFTMOUSE', 'PRESS', shift=True)
    h._event('LEFTMOUSE', 'RELEASE', shift=True)
    h._event('LEFT_SHIFT', 'RELEASE')
    yield 0.3
    sc = bpy.context.scene
    keep = sc.sequence_editor.strips_all[keep_name]
    h.check("Shift+click an um: it and its picture are deselected (kept)",
            not keep.select and not any(o.select for o in clips.linked(keep))
            and sum(1 for s in ums.marked(sc) if s.select) == 6,
            (keep.select, sum(1 for s in ums.marked(sc) if s.select)))
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='DELETE')
    yield 0.4
    sc = bpy.context.scene
    h.check("...the Ums Delete button removes only the selected ums; the kept one stays",
            keep_name in sc.sequence_editor.strips_all and len(ums.marked(sc)) == 2,
            [s.name for s in ums.marked(sc)])
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='DELETE')            # (nothing selected now: the rest go too)
    yield 0.4
    sc = bpy.context.scene
    after = span()
    h.check("Delete: the ums go and the clips after close up (ripple)", not ums.marked(sc) and after == total - um_frames,
            (total, um_frames, after))
    pics = sorted((clips.start(s), clips.end(s)) for s in clips.on_channel(sc, vch))
    snds = sorted((clips.start(s), clips.end(s)) for s in clips.on_channel(sc, sound.channel))
    h.check("...picture and sound still line up", pics == snds and len(pics) == 6, (pics, snds))
    h.check("...and no ums are left to find", ums.find(sc) == [], ums.find(sc))

    # The Verbatim speech model (CrisperWhisper) writes fillers as [UM] / [UH].
    h.check("fillers written [UM] / [UH] count as ums", ums.is_um("[UM]") and ums.is_um("[uh]") and not ums.is_um("[music]"))
    tr = h.module("features.voice.transcribe")
    cfg = h.module("config.voice")
    h.check("one speech model again (Ollie: back to the first one, it found most ums): no model choice",
            not hasattr(bpy.context.window_manager, "plastron_speech_model") and not hasattr(cfg, "TRANSCRIBE_MODELS"))
    started = []
    real_popen = tr.subprocess.Popen
    tr.subprocess.Popen = lambda args, **kw: started.append((args, kw)) or real_popen(args, **kw)
    try:
        wav = os.path.join(bpy.app.tempdir, "model_check.wav")
        import wave as _wave
        with _wave.open(wav, "w") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"\0\0" * 16000)
        tr._start("model_check", wav)
        yield 1.0
    finally:
        tr.subprocess.Popen = real_popen
    args, kw = started[0] if started else ([], {})
    env = kw.get("env", {})
    h.check("a transcription job: small.en with the um prompt and the second listen",
            cfg.TRANSCRIBE_MODEL in args and args[4] == "small.en" and args[5] == cfg.TRANSCRIBE_PROMPT
            and "PLASTRON_FILLERS" in env, (args[3:6], "PLASTRON_FILLERS" in env))
    h.check("...at a lower priority than Plastron, on fewer cores (Plastron stays quick meanwhile)",
            kw.get("preexec_fn") is not None and 1 <= int(env.get("PLASTRON_THREADS", 0)) <= max(1, os.cpu_count() - 1),
            (kw.get("preexec_fn"), env.get("PLASTRON_THREADS")))
    captions = h.module("features.export.captions")
    h.check("captions leave [UM] out too", "[um]".strip(" ,.!?;:-…[]()") in h.module("config.export").CAPTION_FLUFFS)

    # Newly imported footage (Ollie: "it's not finding ums on that new
    # video"): Find transcribes clips without a transcript first, by itself.
    for _ in range(100):                         # (the model check's job above finishing)
        if not transcribe.busy():
            break
        yield 0.1
    sc = bpy.context.scene
    new_movie = os.path.join(folder, "new_talk.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24:duration=5",
                    "-f", "lavfi", "-i", "sine=frequency=330:duration=5",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", new_movie], check=True)
    end = max(clips.end(s) for s in clips.top_clips(sc))
    new_sound = next(s for s in media.place(sc, new_movie, frame=end + 48) if s.type == 'SOUND')
    new_name = new_sound.name
    yield 0.3
    sc = bpy.context.scene
    for s in clips.top_clips(sc):
        s.select = False
    os.environ["PLASTRON_FAKE_WORDS"] = "well um okay"
    h.check("(the new video's sound has no transcript yet)", ums.needs_transcript(sc.sequence_editor.strips_all[new_name]))
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='FIND')
    for _ in range(200):
        yield 0.1
        if not transcribe.busy():
            break
    yield 0.3
    sc = bpy.context.scene
    new_sound = sc.sequence_editor.strips_all[new_name]
    h.check("Find on newly imported footage transcribes it by itself, then finds its um",
            takes.is_voice(new_sound) and any(u[0].name == new_name for u in ums.find(sc)),
            [(u[0].name, u[1]) for u in ums.find(sc)])


    # A failed transcription (Ollie: newer audio "still doesn't find the
    # ums"): Find used to skip that clip for good. Now Find tries it again.
    sc = bpy.context.scene
    third = os.path.join(folder, "third_talk.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24:duration=5",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", third], check=True)
    end = max(clips.end(s) for s in clips.top_clips(sc))
    third_name = next(s for s in media.place(sc, third, frame=end + 48) if s.type == 'SOUND').name
    yield 0.3
    for s in clips.top_clips(bpy.context.scene):
        s.select = False
    os.environ["PLASTRON_FAKE_FAIL"] = "out of memory"
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='FIND')
    for _ in range(200):
        yield 0.1
        if not transcribe.busy():
            break
    os.environ.pop("PLASTRON_FAKE_FAIL")
    yield 0.3
    clip = bpy.context.scene.sequence_editor.strips_all[third_name]
    h.check("(its transcription failed)", takes.active_take(clip).status == 'FAILED')
    os.environ["PLASTRON_FAKE_WORDS"] = "so um there"
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='FIND')
    for _ in range(200):
        yield 0.1
        if not transcribe.busy():
            break
    yield 0.3
    sc = bpy.context.scene
    clip = sc.sequence_editor.strips_all[third_name]
    h.check("Find tries a failed clip again, then finds its um",
            takes.active_take(clip).status == 'DONE' and any(u[0].name == third_name for u in ums.find(sc)),
            (takes.active_take(clip).status, [(u[0].name, u[1]) for u in ums.find(sc)]))
    # Transcribe Selected Again on footage (its sound is a video file: it always failed).
    os.environ["PLASTRON_FAKE_WORDS"] = "uh one more um time"
    for s in clips.top_clips(sc):
        s.select = s.name == third_name
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.ums(action='AGAIN')
    for _ in range(200):
        yield 0.1
        if not transcribe.busy():
            break
    yield 0.3
    clip = bpy.context.scene.sequence_editor.strips_all[third_name]
    got = [w for w, _s, _e in takes.words(takes.active_take(clip))]
    h.check("Transcribe Selected Again works on footage sound", takes.active_take(clip).status == 'DONE'
            and got == ["uh", "one", "more", "um", "time"], (takes.active_take(clip).status, got))


    # Pieces of ONE recording with different take uids and no words (Ollie:
    # "an hour in and isn't even half way through the 360": each piece's job
    # transcribed the whole recording again). Find: one job for the recording.
    import uuid
    sc = bpy.context.scene
    long_movie = os.path.join(folder, "pieces.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc=size=160x90:rate=24:duration=12",
                    "-f", "lavfi", "-i", "sine=frequency=300:duration=12",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", long_movie], check=True)
    end = max(clips.end(s) for s in clips.top_clips(sc))
    snd = next(s for s in media.place(sc, long_movie, frame=end + 48) if s.type == 'SOUND')
    s0 = clips.start(snd)
    ripple_ = h.module("timeline.ripple")
    for k in range(1, 6):
        f = s0 + k * 48
        ripple_.split(sc, [c for c in clips.top_clips(sc) if c.type == 'SOUND' and clips.start(c) < f < clips.end(c)], f)
    yield 0.3
    sc = bpy.context.scene
    sound_ptr = sc.sequence_editor.strips_all[snd.name].sound
    pieces = [c for c in clips.top_clips(sc) if c.type == 'SOUND' and c.sound == sound_ptr]
    for c in pieces:                                  # (the state Ollie's project was in)
        t = h.module("features.voice.takes")._add_take(c, c.sound, 12.0)
        t.uid, t.status = uuid.uuid4().hex[:10], 'FAILED'
        c.plastron_voice.active = len(c.plastron_voice.takes) - 1
    names = [c.name for c in pieces]
    started = []
    real_queue = transcribe.queue
    transcribe.queue = lambda take, path: started.append(take.uid) or real_queue(take, path)
    try:
        os.environ["PLASTRON_FAKE_WORDS"] = "a b um c d e f g h i j k"
        for c in clips.top_clips(sc):
            c.select = False
        with h.override('SEQUENCE_EDITOR'):
            bpy.ops.plastron.ums(action='FIND')
        for _ in range(300):
            yield 0.1
            if not transcribe.busy():
                break
    finally:
        transcribe.queue = real_queue
    yield 0.3
    sc = bpy.context.scene
    got = [takes.active_take(sc.sequence_editor.strips_all[n]) for n in names]
    h.check(f"{len(names)} pieces of one recording, each its own empty take: Find makes ONE job for the recording",
            len(started) == 1 and len(names) >= 5, (len(started), len(names)))
    h.check("...and every piece gets the transcript", all(t.words_json and t.status == 'DONE' for t in got),
            [t.status for t in got])
    # One piece has words, the others none: the others share it, no job.
    for t in got[1:]:
        t.uid, t.words_json, t.status = uuid.uuid4().hex[:10], "", 'FAILED'
    started.clear()
    transcribe.queue = lambda take, path: started.append(take.uid) or real_queue(take, path)
    try:
        with h.override('SEQUENCE_EDITOR'):
            bpy.ops.plastron.ums(action='FIND')
        yield 0.3
    finally:
        transcribe.queue = real_queue
    sc = bpy.context.scene
    got = [takes.active_take(sc.sequence_editor.strips_all[n]) for n in names]
    h.check("a recording with a transcript on one piece: the other pieces share it (no job)",
            not started and all(t.words_json == got[0].words_json for t in got), (started, [bool(t.words_json) for t in got]))


h.run(steps())
