"""Find Edges (Ollie: "DaVinci has a find edges filter I can layer over
clips"): an effect clip over clips turns the picture into its edges."""
import os
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import harness as h  # noqa: E402

media = h.module("features.edit.media")
edges = h.module("features.edit.edges")
clips = h.module("timeline.clips")
tracks = h.module("timeline.tracks")
ripple = h.module("timeline.ripple")
animatic = h.module("features.export.animatic")
modes = h.module("core.modes")


def render(path):
    with h.override('SEQUENCE_EDITOR'):
        animatic.still(bpy.context, path, (320, 180))
    img = bpy.data.images.load(path)
    try:
        px = np.empty(img.size[0] * img.size[1] * 4, np.float32)
        img.pixels.foreach_get(px)
        return px.reshape(img.size[1], img.size[0], 4)[..., :3]
    finally:
        bpy.data.images.remove(img)


def steps():
    yield 1.0
    folder = os.path.join(bpy.app.tempdir, "edges")
    os.makedirs(folder, exist_ok=True)
    pic = os.path.join(folder, "shapes.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc=size=640x360:rate=1:duration=1", "-frames:v", "1", pic], check=True)
    sc = bpy.context.scene
    made = media.place(sc, pic, frame=1)
    picture = made[0]
    name = picture.name
    yield 0.5
    sc = bpy.context.scene
    sc.frame_current = 10
    before = render(os.path.join(folder, "before.png"))
    for s in clips.top_clips(sc):
        s.select = s.name == name
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.edges_add()
    yield 0.5
    sc = bpy.context.scene
    fx = next((s for s in clips.top_clips(sc) if edges.is_edges(s)), None)
    pic_strip = sc.sequence_editor.strips_all[name]
    track = tracks.track_of_channel(sc, fx.channel) if fx else None
    h.check("Find Edges: an effect clip over the selected clip, on the Effects track above it",
            fx is not None and (clips.start(fx), clips.end(fx)) == (clips.start(pic_strip), clips.end(pic_strip))
            and tracks.name(sc, track) == "Effects" and fx.channel > pic_strip.channel,
            (fx and (clips.start(fx), clips.end(fx)), track and tracks.name(sc, track)))
    after = render(os.path.join(folder, "after.png"))
    paper = np.array([0.89, 0.86, 0.80]) ** (1 / 2.2)            # (roughly, as displayed)
    near_paper = (np.abs(after - after.mean(axis=(0, 1))) < 1).all(axis=2).mean()
    dark = (after.mean(axis=2) < 0.25).mean()
    light = (after.mean(axis=2) > 0.6).mean()
    h.check("...the picture becomes dark lines on pale paper (Ink)",
            light > 0.5 and 0.01 < dark < 0.4 and np.abs(after - before).max() > 0.3,
            (round(float(light), 3), round(float(dark), 3)))
    h.screenshot("edges_ink")
    # Glow: white lines on black.
    sc.sequence_editor.active_strip = fx
    fx.select = True
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.edges_style(style="GLOW")
    glow = render(os.path.join(folder, "glow.png"))
    h.check("Glow: light lines on black", (glow.mean(axis=2) < 0.15).mean() > 0.5 and (glow.mean(axis=2) > 0.5).mean() > 0.01,
            float((glow.mean(axis=2) < 0.15).mean()))
    # Amount 0: the picture as it was.
    tree = edges.nodes(fx)
    edges._sock(tree.nodes["Amount"].inputs, "Factor_Float").default_value = 0.0
    fx.invalidate_cache('COMPOSITE')
    none = render(os.path.join(folder, "none.png"))
    h.check("Amount 0: the picture untouched", np.abs(none - before).max() < 0.03, float(np.abs(none - before).max()))
    edges._sock(tree.nodes["Amount"].inputs, "Factor_Float").default_value = 1.0
    # A split clip gets its own look.
    ripple.split(sc, [fx], clips.start(fx) + 5)
    yield 0.3
    sc = bpy.context.scene
    halves = sorted((s for s in clips.top_clips(sc) if edges.is_edges(s)), key=clips.start)
    h.check("a split Find Edges clip: each half has its own look to change",
            len(halves) == 2 and edges.nodes(halves[0]) is not edges.nodes(halves[1])
            and edges.nodes(halves[1]) is not None, [edges.nodes(s) and edges.nodes(s).name for s in halves])
    # The Clip panel shows its controls (Edit mode).
    modes.switch_to("Edit")
    yield 1.0
    sc = bpy.context.scene
    for s in clips.top_clips(sc):
        s.select = False
    halves[0].select = True
    sc.sequence_editor.active_strip = halves[0]
    h.redraw()
    yield 0.5
    h.screenshot("edges_panel")


h.run(steps())
