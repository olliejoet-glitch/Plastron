"""Ripple for whole-clip drags: along its own ripple track a dragged clip
takes everything after it along (ripple move: right opens a gap, left closes
one; dropped well onto the clip before, it's a reorder); dropped on another
ripple track it goes in at the nearest cut; linked sounds follow; tracks
without ripple overwrite."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import harness as h  # noqa: E402

rm = h.module("timeline.ripple_move")
panels = h.module("features.storyboard.panels")
tracks = h.module("timeline.tracks")
clips = h.module("timeline.clips")
events = h.module("timeline.events")


def plan_checks():
    old = {"A": (4, 1, 49), "B": (4, 49, 97), "C": (4, 97, 145), "V": (2, 1, 300)}
    out = rm.plan(old, {"B": (4, 49 + 77)}, {}, {4, 2}, set(), {}, all_tracks=False)
    h.check("plan: B dropped over C's second half -> after C, the gap closed (A C B)",
            out == {"B": (4, 97, 145), "C": (4, 49, 97)}, out)
    old_v = dict(old, W=(2, 97, 145), M=(1, 97, 145))       # a voice clip under C (ripple), music (no ripple)
    out = rm.plan(old_v, {"B": (4, 49 + 77)}, {}, {4, 2}, set(), {}, all_tracks=True)
    h.check("plan: like resizing, other ripple tracks move along (the voice under C stays under C; no ripple: stays)",
            out == {"B": (4, 97, 145), "C": (4, 49, 97), "W": (2, 49, 97)}, out)
    out = rm.plan(old_v, {"B": (4, 49 + 77)}, {}, {4, 2}, {2}, {}, all_tracks=True)
    h.check("plan: ...a locked track never moves", "W" not in out, out)
    out = rm.plan(old, {"C": (4, -13)}, {}, {4, 2}, set(), {}, all_tracks=False)
    h.check("plan: C's middle dropped over A's first half -> before A (C A B)",
            out == {"C": (4, 1, 49), "A": (4, 49, 97), "B": (4, 97, 145)}, out)
    out = rm.plan(old, {"A": (4, 200)}, {}, {4}, set(), {}, all_tracks=False)
    h.check("plan: dropped into empty space: it keeps its distance from the clip before it; the gap closes",
            out == {"A": (4, 152, 200), "B": (4, 1, 49), "C": (4, 49, 97)}, out)
    old2 = {"A": (4, 1, 49), "M": (4, 49, 97), "Ms": (1, 49, 97), "C": (4, 97, 145), "Cs": (1, 97, 145)}
    links = {"M": ["Ms"], "Ms": ["M"], "C": ["Cs"], "Cs": ["C"]}
    out = rm.plan(old2, {"M": (4, 49 + 80)}, {"Ms": ("M", 1)}, {4}, set(), links)
    h.check("plan: a video's sound goes with it, and the sound of the clip moving up too",
            out == {"M": (4, 97, 145), "Ms": (1, 97, 145), "C": (4, 49, 97), "Cs": (1, 49, 97)}, out)
    out = rm.plan(old, {"B": (4, 126)}, {}, set(), set(), {})
    h.check("plan: no ripple on the track: nothing (Blender's own result stays)", out == {}, out)

    # Ripple move (Ollie: "so I don't have to select the entire timeline").
    gap = {"A": (4, 1, 49), "B": (4, 69, 117), "C": (4, 117, 165), "W": (2, 117, 165), "M": (1, 1, 300)}
    out = rm.plan_push(gap, {"B": (4, 69 + 30)}, {}, {4, 2}, set(), {}, all_tracks=True)
    h.check("push: dragged right, it and everything after it on the ripple tracks move along (music stays)",
            out == {"B": (4, 99, 147), "C": (4, 147, 195), "W": (2, 147, 195)}, out)
    out = rm.plan_push(gap, {"B": (4, 69 - 10)}, {}, {4, 2}, set(), {}, all_tracks=True)
    h.check("push: dragged left into the gap before it: the gap closes that much, the rest follow",
            out == {"B": (4, 59, 107), "C": (4, 107, 155), "W": (2, 107, 155)}, out)
    out = rm.plan_push(gap, {"B": (4, 69 - 35)}, {}, {4, 2}, set(), {}, all_tracks=True)
    h.check("push: ...dragged a bit past the clip before's end: it stops against it",
            out == {"B": (4, 49, 97), "C": (4, 97, 145), "W": (2, 97, 145)}, out)
    out = rm.plan_push(gap, {"B": (4, 69 - 60)}, {}, {4, 2}, set(), {}, all_tracks=True)
    h.check("push: ...dropped well onto the clip before: a reorder (plan() does it)", out is None, out)
    out = rm.plan_push(gap, {"B": (3, 69 + 30)}, {}, {4, 2}, set(), {}, all_tracks=True)
    h.check("push: onto another track: not a ripple move", out is None, out)
    out = rm.plan_push(gap, {"B": (4, 99)}, {}, {4, 2}, {2}, {}, all_tracks=True)
    h.check("push: a locked track never moves", "W" not in out, out)
    tight = dict(gap, V=(2, 30, 116))                      # another ripple track has only 1 frame of room
    out = rm.plan_push(tight, {"B": (4, 69 - 10)}, {}, {4, 2}, set(), {}, all_tracks=True)
    h.check("push: left only as far as every ripple track has room (sync kept)",
            out == {"B": (4, 68, 116), "C": (4, 116, 164), "W": (2, 116, 164)}, out)
    out = rm.plan_push(gap, {"A": (4, -20)}, {}, {4, 2}, set(), {}, all_tracks=True, floor=1)
    h.check("push: not before the project's start", out == {}, out)
    linked = {"A": (4, 1, 49), "B": (4, 49, 97), "Bs": (1, 49, 97), "C": (4, 97, 145), "Cs": (1, 97, 145)}
    out = rm.plan_push(linked, {"B": (4, 69)}, {"Bs": ("B", 1)}, {4}, set(),
                       {"B": ["Bs"], "Bs": ["B"], "C": ["Cs"], "Cs": ["C"]}, all_tracks=True)
    h.check("push: linked sounds go along (its own and the later clips')",
            out == {"B": (4, 69, 117), "Bs": (1, 69, 117), "C": (4, 117, 165), "Cs": (1, 117, 165)}, out)


moved = [0]          # how far Blender's drag actually went (it snaps to edges on the way)


def drag_clip(sc, strip, frames, reg, ch, keep_selection=False):
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.sequencer.view_all()
    h.redraw()
    yield 0.3
    if not keep_selection:                   # (as after a click on empty space)
        for s in clips.all_clips(sc):
            s.select = False
    v2d = reg.view2d
    x0, y0 = v2d.view_to_region(clips.start(strip) + clips.length(strip) / 2, ch + 0.5, clip=False)
    x1, _ = v2d.view_to_region(clips.start(strip) + clips.length(strip) / 2 + frames, ch + 0.5, clip=False)
    yield from h.drag((reg.x + x0, reg.y + y0), (reg.x + x1, reg.y + y0), steps=12)
    yield 1.0
    op = bpy.context.window_manager.operators[-1]
    moved[0] = round(op.properties.value[0]) if op.bl_idname == "TRANSFORM_OT_seq_slide" else 0


def steps():
    yield 1.0
    h.add_background()
    yield 0.5
    plan_checks()
    sc = bpy.context.scene
    track = tracks.video_tracks(sc)[-1]
    ch = tracks.channel_of(sc, track)
    a = panels.all_panels(sc)[0]
    clips.apply(sc, {a: (1, 49)})
    b = panels.create(sc, ch, 49, 48)
    c = panels.create(sc, ch, 97, 48)
    events.clips_changed(sc)
    yield 0.3
    bpy.ops.ed.undo_push(message="Test panels")
    tl = h.area('SEQUENCE_EDITOR')
    reg = h.region(tl)
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.sequencer.view_all()
    h.redraw()
    yield 0.5
    names = lambda: [s.name for s in sorted(clips.on_channel(bpy.context.scene, ch), key=clips.start)]  # noqa: E731
    spans = lambda: [(clips.start(s), clips.end(s)) for s in sorted(clips.on_channel(bpy.context.scene, ch), key=clips.start)]  # noqa: E731
    yield from drag_clip(sc, b, 66, reg, ch)            # B dragged right, over C
    m = moved[0]
    h.check("dragging a panel right on a ripple track: ripple move (it and the next go along, a gap opens)",
            m > 0 and names() == [a.name, b.name, c.name] and spans() == [(1, 49), (49 + m, 97 + m), (97 + m, 145 + m)],
            (names(), spans(), m))
    na, nb, nc = a.name, b.name, c.name
    h.key('Z', ctrl=True)
    yield 1.0
    sc = bpy.context.scene
    a, b, c = (sc.sequence_editor.strips_all[n] for n in (na, nb, nc))
    h.check("...one Ctrl+Z puts it back", names() == [na, nb, nc] and spans()[1] == (49, 97),
            (names(), spans()))
    # Gaps opened, then closed by dragging left.
    yield from drag_clip(sc, b, 40, reg, ch)
    m = moved[0]
    yield from drag_clip(sc, sc.sequence_editor.strips_all[nb], -(m + 30), reg, ch)
    h.check("...dragged back left past the clip before's end: it stops against it, the gap closed",
            names() == [na, nb, nc] and spans() == [(1, 49), (49, 97), (97, 145)], (names(), spans(), m, moved[0]))
    yield from drag_clip(sc, c, -110, reg, ch)          # C onto A's first half
    h.check("dragging a panel to the front: it goes in first, the rest move along",
            names() == [c.name, a.name, b.name] and spans() == [(1, 49), (49, 97), (97, 145)],
            (names(), spans()))
    # Several clips at once: Shift+click two, then drag one of them: both go.
    sc = bpy.context.scene
    a, b, c = (sc.sequence_editor.strips_all[n] for n in (na, nb, nc))
    order0 = names()
    first, second = sorted([a, b, c], key=clips.start)[:2]
    for s_ in clips.all_clips(sc):
        s_.select = False
    for strip, shift in ((first, False), (second, True)):
        x, y = reg.view2d.view_to_region(clips.start(strip) + clips.length(strip) / 2, ch + 0.5, clip=False)
        h.move(reg.x + x, reg.y + y)
        yield 0.1
        if shift:
            h._event('LEFT_SHIFT', 'PRESS')
            h._event('LEFTMOUSE', 'PRESS', shift=True)
            h._event('LEFTMOUSE', 'RELEASE', shift=True)
            h._event('LEFT_SHIFT', 'RELEASE')
        else:
            h._event('LEFTMOUSE', 'PRESS')
            h._event('LEFTMOUSE', 'RELEASE')
        yield 0.3
    picked = [s_.name for s_ in clips.all_clips(sc) if s_.select]
    h.check("Shift+click picks two clips", sorted(picked) == sorted([first.name, second.name]), picked)
    yield from drag_clip(sc, first, 30, reg, ch, keep_selection=True)
    m = moved[0]
    h.check("dragging one of two selected clips: ripple move, both and the third go along",
            m > 0 and names() == order0 and spans() == [(1 + m, 49 + m), (49 + m, 97 + m), (97 + m, 145 + m)],
            (names(), spans(), order0, m))
    yield from drag_clip(sc, sc.sequence_editor.strips_all[order0[0]], -(m + 15), reg, ch)
    h.check("...and back to the start (no further than the project's start)", spans() == [(1, 49), (49, 97), (97, 145)],
            (names(), spans(), moved[0]))

    # Dropped right on top of the next clip (Blender's own drop shuffles it
    # back where it was: Ollie's "ripple dragging does nothing").
    first_name, second_name = names()[0], names()[1]
    first = sc.sequence_editor.strips_all[first_name]
    yield from drag_clip(sc, first, 60, reg, ch)            # dropped right on the next one
    m = moved[0]
    h.check("dragging a panel onto the next one: ripple move too (even though Blender bounced it back)",
            m > 0 and names()[:2] == [first_name, second_name] and spans()[0] == (1 + m, 49 + m)
            and spans()[1] == (49 + m, 97 + m), (names(), spans(), m))
    yield from drag_clip(sc, sc.sequence_editor.strips_all[first_name], -(m + 15), reg, ch)

    # Like resizing: a clip on another ripple track (here the Script lane)
    # under the third panel moves along when the second is dragged past it.
    lane = h.module("features.storyboard.script_lane")
    p1, p2, p3 = (sc.sequence_editor.strips_all[n] for n in names())
    block = lane.new_block(sc, clips.start(p3), clips.end(p3), 0, "A line under the third panel")
    events.clips_changed(sc)
    yield 0.3
    yield from drag_clip(sc, p2, 66, reg, ch)
    block = next(b for b in lane.blocks(sc))
    p3 = sc.sequence_editor.strips_all[p3.name]
    h.check("dragging a panel past the next: the line under that one (another ripple track) moves with it",
            (clips.start(block), clips.end(block)) == (clips.start(p3), clips.end(p3)),
            ((clips.start(block), clips.end(block)), (clips.start(p3), clips.end(p3))))

    track = tracks.video_tracks(sc)[-1]
    track.ripple = False
    before = spans()
    yield from drag_clip(sc, sc.sequence_editor.strips_all[names()[1]], 200, reg, ch)   # the middle one
    h.check("ripple off: dropped in empty space it stays there; the gap it left stays", spans()[0] == before[0]
            and spans()[1] == before[2], (spans(), before))

    # Resolve's overwrite, on a track without ripple (Background).
    bg = tracks.video_tracks(sc)[0]
    bch = tracks.channel_of(sc, bg)
    bg.ripple = False
    x = panels.create(sc, bch, 300, 48)
    y = panels.create(sc, bch, 348, 48)
    z = panels.create(sc, bch, 396, 48)
    w = panels.create(sc, bch, 500, 100)
    events.clips_changed(sc)
    yield 0.3
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.sequencer.view_all()
    h.redraw()
    yield 0.4
    on_bg = lambda: [(s_.name, clips.start(s_), clips.end(s_)) for s_ in sorted(clips.on_channel(bpy.context.scene, bch), key=clips.start)]  # noqa: E731
    nx, ny, nz, nw = x.name, y.name, z.name, w.name
    yield from drag_clip(sc, x, 72, reg, bch)                 # X onto the end of Y and the start of Z
    xs = 300 + moved[0]
    h.check("overwrite: a clip dropped across two others trims both back (no ripple)",
            348 < xs < 396 and on_bg() == [(ny, 348, xs), (nx, xs, xs + 48), (nz, xs + 48, 444), (nw, 500, 600)],
            (on_bg(), xs))
    zl = 444 - (xs + 48)
    z0 = xs + 48
    yield from drag_clip(sc, sc.sequence_editor.strips_all[nz], 140, reg, bch)   # Z into W's middle
    zs = z0 + moved[0]
    got = on_bg()
    h.check("...dropped inside a longer clip, it splits it around itself",
            500 < zs and zs + zl < 600 and len(got) == 5 and got[2] == (nw, 500, zs) and got[3] == (nz, zs, zs + zl)
            and got[4][1:] == (zs + zl, 600), (got, zs, zl))
    q = panels.create(sc, bch, 700, 20)
    nq = q.name
    events.clips_changed(sc)
    rm.clear(sc, bch, 690, 730)                              # (what a drop over it does)
    yield 0.2
    h.check("...and a clip it covers completely goes", nq not in [g[0] for g in on_bg()], on_bg())

    # R: ripple on / off for the track of the clip you're on.
    for s_ in clips.all_clips(sc):
        s_.select = s_.name == ny
    sc.sequence_editor.active_strip = sc.sequence_editor.strips_all[ny]
    h.move(reg.x + reg.width // 2, reg.y + 10)
    yield 0.1
    h.key('R')
    yield 0.2
    on = tracks.video_tracks(sc)[0].ripple
    h.key('R')
    yield 0.2
    h.check("R turns ripple on / off for the selected clip's track", on and not tracks.video_tracks(sc)[0].ripple)


h.run(steps())
