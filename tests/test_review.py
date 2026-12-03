"""Stage 7 (planning and review): shot status (and the clip's colour), panel
notes, framing guides."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import harness as h  # noqa: E402

cfg = h.module("config.review")
notes = h.module("features.review.notes")
guides = h.module("features.review.guides")
canvas_sync = h.module("features.storyboard.canvas_sync")
user_settings = h.module("core.user_settings")


def steps():
    yield 1.0
    h.add_background()
    yield 0.5
    sc = bpy.context.scene
    strip = canvas_sync.panel_on_canvas(sc)
    info = strip.plastron_panel
    h.check("a panel starts as a sketch", info.status == "SKETCH")
    info.status = "BLOCKING"
    h.check("setting its status colours its clip on the timeline",
            strip.color_tag == dict((s, t) for s, _l, t, _h in cfg.STATUS)["BLOCKING"], strip.color_tag)
    info.note = "Slow push in; door creak"
    h.check("panels keep notes", strip.plastron_panel.note == "Slow push in; door creak")
    h.redraw()
    yield 0.3
    h.screenshot("panel_info")

    # Guides: toggles remembered; thirds / safe areas / 9:16 drawn in the frame.
    wm = bpy.context.window_manager
    for gid, _label in cfg.GUIDES:
        setattr(wm, guides._prop_name(gid), True)
    h.check("guides toggle on and are remembered",
            set(user_settings.get("guides")) == {g for g, _l in cfg.GUIDES})
    from mathutils import Vector
    frame = (Vector((0, 0)), Vector((160, 0)), Vector((160, 90)), Vector((0, 90)))
    ls = guides.lines(frame, {"THIRDS"})
    xs = sorted({round(p.x, 3) for _c, pts in ls for p in pts if 0 < p.x < 160})
    h.check("rule of thirds lines at a third and two thirds", xs == [53.333, 106.667], xs)
    short = guides.lines(frame, {"SHORT"})[0][1]
    width = max(p.x for p in short) - min(p.x for p in short)
    h.check("the 9:16 frame is full height, 9/16 of it wide", abs(width - 90 * 9 / 16) < 1e-3, width)
    h.move(*h.center(h.region(h.area('VIEW_3D'))))
    yield 0.5
    h.redraw()
    yield 1.0                         # (through the camera the screen updates on a real redraw)
    h.screenshot("guides")
    for gid, _label in cfg.GUIDES:
        setattr(wm, guides._prop_name(gid), False)
    h.check("...and off again", not guides.shown())

    # --- Temp sounds: a bin (folder; subfolders are tags), dropped at the playhead.
    import wave
    import numpy as np
    sounds = h.module("features.review.sounds")
    tag_dir = os.path.join(sounds.folder(), "doors")
    os.makedirs(tag_dir, exist_ok=True)
    wav = os.path.join(tag_dir, "creak.wav")
    tone = (np.sin(2 * np.pi * 330 * np.arange(48000) / 48000) * 12000).astype(np.int16)
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(tone.tobytes())
    found = sounds.matching("door")
    h.check("the bin finds sounds by tag", [n for n, _t, _p in found] == ["creak"], found)
    sc.frame_current = 10
    s1 = sounds.drop(sc, wav)
    s2 = sounds.drop(sc, wav)
    clips = h.module("timeline.clips")
    tracks = h.module("timeline.tracks")
    track = sounds.temp_track(sc)
    h.check("dropped at the playhead on a Temp Sounds track, pink and named TEMP",
            clips.start(s1) == 10 and s1.channel == tracks.channel_of(sc, track)
            and s1.name.startswith("TEMP ") and s1.color_tag == cfg.TEMP_SOUND_COLOR and sounds.is_temp(s1))
    h.check("a second drop goes after the first", clips.start(s2) == clips.end(s1) and s2.channel == s1.channel,
            (clips.start(s2), clips.end(s1)))
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.sounds_select_temp()
    h.check("Select Temp Sounds finds them", s1.select and s2.select)

    # --- Speed playback: the sound sped up with its pitch kept; the picture faster.
    speed = h.module("features.review.speed")
    with h.override('SEQUENCE_EDITOR'):
        path = speed.mixdown(bpy.context)
    snd = speed.stretched(path, 2.0, 0.0)
    out = os.path.join(bpy.app.tempdir, "speed_test.wav")
    import aud
    snd.write(out, 48000, aud.CHANNELS_MONO, aud.FORMAT_S16, aud.CONTAINER_WAV)
    with wave.open(out) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
        rate = w.getframerate()
    fps = sc.render.fps / sc.render.fps_base
    mix_seconds = (sc.frame_end - sc.frame_start + 1) / fps
    piece = data[int(10 / fps / 2 * rate) + 200:int(10 / fps / 2 * rate) + 200 + 8192]
    peak = np.argmax(np.abs(np.fft.rfft(piece))) * rate / len(piece)
    h.check("2x: half as long, same pitch", abs(len(data) / rate - mix_seconds / 2) < 0.3 and abs(peak - 330) < 15,
            (len(data) / rate, mix_seconds / 2, peak))
    with h.override('SEQUENCE_EDITOR'):
        piece = speed.mixdown(bpy.context, 1, 24)
    h.check("a piece of the mix: only those frames (1 s)",
            abs(aud.Sound(piece).length / 48000 - 1.0) < 0.05 and (sc.frame_start, sc.frame_end) != (1, 24),
            aud.Sound(piece).length / 48000)
    # No clicks where pieces join (Ollie: "lots of crackling"): pieces go into
    # one sequence, sped up as a whole, so the joined sound is as smooth as
    # the whole mix sped up in one go.
    snd_clips = [c for c in sc.sequence_editor.strips_all if c.type == 'SOUND']
    a0 = min(clips.start(c) for c in snd_clips)
    seq = aud.Sequence(2, 48000.0, fps)
    for k in range(4):
        piece = speed.own_mix(sc, a0 + 12 * k, a0 + 12 * k + 11)
        seq.add(aud.Sound.buffer(np.ascontiguousarray(piece), 48000.0), 12 * k / fps, 12 * (k + 1) / fps, 0.0)
    whole = speed.own_mix(sc, a0, a0 + 47)
    joined = speed.stretched(seq, 1.5).limit(0.0, 47 / fps / 1.5).data()[2400:, 0]
    once = speed.stretched(aud.Sound.buffer(np.ascontiguousarray(whole), 48000.0), 1.5).limit(0.0, 47 / fps / 1.5).data()[2400:, 0]
    jumps = lambda y: float(np.abs(np.diff(y)).max()) if len(y) > 1 else 9.0
    h.check("1.5x: pieces join without clicks (no bigger jumps than the whole mix sped up)",
            len(joined) > 1000 and jumps(joined) <= 1.2 * jumps(once) + 1e-3, (jumps(joined), jumps(once)))
    base = sc.render.fps_base
    sc.plastron_timeline.range_auto = False
    range_before = (sc.frame_start, sc.frame_end)
    sc.frame_end = max(sc.frame_end, 240)     # (long enough that 2x can't reach the end mid-check)
    sc.frame_current = 1
    import time
    rcfg = h.module("config.review")
    rcfg.SPEED_CHUNK_SECONDS = 0.5            # (tiny pieces: the short project needs several, fed as it plays)
    sc.sequence_editor.use_prefetch = True
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.play_speed(speed=2.0)
    yield 0.2
    h.check("choosing 2x doesn't play by itself; it stays chosen",
            speed.chosen() == 2.0 and not speed._state["active"] and not bpy.context.screen.is_animation_playing)
    h.move(*h.center(h.region(h.area('SEQUENCE_EDITOR'))))
    h.key('SPACE')                            # (Ollie: pick the speed, then press play)
    for _ in range(3):                       # (short waits: the test's long ones hold up other timers)
        yield 0.1
    h.check("then play (Space) plays at 2x", speed._state["active"] and speed._state["speed"] == 2.0)
    for _ in range(3):
        yield 0.1
    moved = sc.frame_current - speed._state["origin"]
    should = min(sc.frame_end - 1, (time.monotonic() - speed._state["t0"]) * fps * 2)
    late = 0.4 * fps * 2                     # (under Xvfb the loop runs timers ~5x a second)
    h.check("...the playhead moving twice as fast, the project's own sound muted, its rate untouched",
            should - late <= moved <= should + 1 and moved > 0 and not sc.use_audio
            and abs(sc.render.fps_base - base) < 1e-9, (moved, should))
    h.check("...with Blender's frames-ahead thread off while it jumps frames (Ollie: 1.5x hung Blender)",
            not sc.sequence_editor.use_prefetch)
    h.check("...the sound fed piece by piece as it plays (kept ahead of the picture)",
            speed._state["n"] >= 3 and (speed._state["next"] > speed._state["end"]
                                        or (speed._state["next"] - speed._state["origin"]) / (fps * 2)
                                        > time.monotonic() - speed._state["t0"]),
            (speed._state["n"], speed._state["next"], speed._state["end"]))
    h.key('SPACE')
    for _ in range(3):
        yield 0.1
    stopped = sc.frame_current
    yield 0.3
    h.check("Space again stops it all and puts the sound back",
            sc.use_audio and sc.frame_current == stopped and not speed._state["active"]
            and not bpy.context.screen.is_animation_playing and sc.sequence_editor.use_prefetch)
    sc.frame_start, sc.frame_end = range_before
    sc.plastron_timeline.range_auto = True
    # Plastron's own mix of a piece (used while playing: Blender's mixdown took
    # 12 s a piece on Ollie's project) matches Blender's, fades and volume included.
    snds = [c for c in sc.sequence_editor.strips_all if c.type == 'SOUND']
    fades = h.module("timeline.fades")
    if snds:
        fades.set_fade(sc, snds[0], 'IN', 12)
        snds[0].volume = snds[0].volume * 0.7
        fades.write(sc, snds[0])
    a0 = min(clips.start(c) for c in snds) if snds else 1
    with h.override('SEQUENCE_EDITOR'):
        theirs = aud.Sound(speed.mixdown(bpy.context, a0, a0 + 47)).rechannel(2).data()
    ours = speed.own_mix(sc, a0, a0 + 47)
    n = min(len(theirs), len(ours)) if ours is not None else 0
    err = float(np.sqrt(np.mean((theirs[:n] - ours[:n]) ** 2)) / (np.sqrt(np.mean(theirs[:n] ** 2)) + 1e-9)) if n else 9
    h.check("Plastron's own piece mix sounds like Blender's mixdown (fade + volume)",
            ours is not None and abs(len(ours) - len(theirs)) < 1024 and err < 0.15,
            (None if ours is None else len(ours), len(theirs), err))
    sc.frame_current = 1
    h.key('SPACE')
    for _ in range(3):
        yield 0.1
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.play_speed(speed=1.5)
    for _ in range(2):
        yield 0.1
    h.check("choosing 1.5x while playing switches straight away", speed._state["active"] and speed._state["speed"] == 1.5)
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.play_speed(speed=1.0)
    for _ in range(2):
        yield 0.1
    h.check("...and 1x goes back to normal playback", not speed._state["active"] and sc.use_audio
            and bpy.context.screen.is_animation_playing)
    h.key('SPACE')
    yield 0.3
    rcfg.SPEED_CHUNK_SECONDS = 6
    h.screenshot("timeline_header")

    # --- Board view: the panels as cards; drag to reorder.
    board = h.module("features.review.board")
    panels = h.module("features.storyboard.panels")
    tracks = h.module("timeline.tracks")
    first = panels.all_panels(sc)[0]
    ch = first.channel
    p2 = panels.create(sc, ch, clips.end(first), 24)
    p3 = panels.create(sc, ch, clips.end(p2), 36)
    names = [s.name for s in board.board_panels(sc)]
    wm.plastron_board = True
    yield 0.3
    tl = h.area('SEQUENCE_EDITOR')
    reg = h.region(tl)
    rects = board.layout(reg, 3)
    c0 = ((rects[0][0] + rects[0][2]) / 2 + reg.x, (rects[0][1] + rects[0][3]) / 2 + reg.y)
    after = (rects[2][2] + reg.x + 4, (rects[2][1] + rects[2][3]) / 2 + reg.y)
    h.move(*c0)
    yield 0.2
    h.redraw()
    yield 0.2
    h.screenshot("board")
    yield from h.drag(c0, after)
    yield 0.4
    now = [s.name for s in board.board_panels(sc)]
    h.check("dragging the first card to the end reorders the panels",
            now == names[1:] + names[:1], (names, now))
    strips = board.board_panels(sc)
    h.check("...one after another, lengths kept",
            all(clips.end(a) == clips.start(b) for a, b in zip(strips, strips[1:]))
            and clips.length(strips[0]) == 24 and clips.length(strips[1]) == 36, [(clips.start(s), clips.length(s)) for s in strips])
    h.move(*c0)
    yield
    h._event('LEFTMOUSE', 'PRESS')
    h._event('LEFTMOUSE', 'RELEASE')
    yield 0.2
    h.check("clicking a card puts the playhead on that panel", sc.frame_current == clips.start(strips[0]))
    wm.plastron_board = False
    yield 0.2

    # The board is the storyboard: the track with the most panels, even when
    # another track (with one panel) is active (Ollie saw just one card).
    other = next(t for t in tracks.video_tracks(sc) if tracks.channel_of(sc, t) != ch)
    lone = panels.create(sc, tracks.channel_of(sc, other), 1, 24)
    tracks.set_active(sc, other)
    h.check("the board shows the track with the most panels, not just the active one",
            [s.name for s in board.board_panels(sc)] == [s.name for s in strips], [s.name for s in board.board_panels(sc)])
    # Many panels: the cards scroll (wheel, or a pen drag).
    last = strips[-1]
    for _i in range(14):
        last = panels.create(sc, ch, clips.end(last), 24)
    wm.plastron_board = True
    yield 0.3
    count = len(board.board_panels(sc))
    h.check("...more cards than fit: there's somewhere to scroll", board.max_scroll(reg, count) > 0,
            board.max_scroll(reg, count))
    h.move(reg.x + reg.width // 2, reg.y + reg.height // 2)
    yield 0.1
    h._event('WHEELDOWNMOUSE', 'PRESS')
    yield 0.2
    after_wheel = board._scroll["y"]
    yield from h.drag((reg.x + reg.width // 2, reg.y + 40), (reg.x + reg.width // 2, reg.y + 160), alt=True, shift=True)
    yield 0.2
    h.check("the wheel scrolls the board, and so does an Alt+Shift drag",
            after_wheel > 0 and board._scroll["y"] > after_wheel, (after_wheel, board._scroll["y"]))
    h.redraw()
    yield 0.2
    h.screenshot("board_scrolled")
    wm.plastron_board = False
    yield 0.2

    # --- Versions: keep the drawing as a version, flip between, compare faintly.
    versions = h.module("features.review.versions")
    strip = canvas_sync.panel_on_canvas(sc)
    info = strip.plastron_panel
    old = info.material
    versions.new_version(sc, strip)
    h.check("New Version keeps the drawing stacked under the panel and carries on with a copy",
            len(info.versions) == 1 and info.versions[0].material == old and info.material != old
            and len(info.material.plastron_stack.layers) == len(old.plastron_stack.layers),
            (len(info.versions), info.material, old))
    new = info.material
    versions.flip(sc, strip, -1)
    h.check("flipping shows the old version", info.material == old and info.versions[0].material == new
            and info.version_shown == 0)
    versions.flip(sc, strip, 1)
    h.check("...and back", info.material == new and info.version_shown == 1)
    wm.plastron_compare = True
    yield 0.2
    cmp_obj = bpy.data.objects.get(versions.COMPARE)
    h.check("Compare shows the version before, faintly, in front of the canvas",
            cmp_obj is not None and not cmp_obj.hide_viewport and cmp_obj.material_slots[0].material == old
            and abs(cmp_obj.color[3] - cfg.COMPARE_ALPHA) < 1e-4)
    h.redraw()
    yield 0.3
    h.screenshot("compare")
    wm.plastron_compare = False
    yield 0.1
    h.check("...and off", cmp_obj.hide_viewport)


h.run(steps())
