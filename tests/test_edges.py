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
    import shutil                                   # (kept to look at: tests/output/edges_<name>.png)
    shutil.copy(path, os.path.join(os.environ.get("PLASTRON_TEST_OUTPUT", folder := os.path.dirname(path)),
                                   "edges_" + os.path.basename(path)))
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
    # Colour (Ollie: "it inherits some of the colour from below"): lines in the picture's colours.
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.edges_style(style="COLOUR")
    col = render(os.path.join(folder, "colour.png"))
    lit = col.mean(axis=2) > 0.25
    sat = (col.max(axis=2) - col.min(axis=2))[lit]
    h.check("Colour: the lines take the picture's colours", lit.mean() > 0.01 and float(np.median(sat)) > 0.15,
            (float(lit.mean()), float(np.median(sat)) if lit.any() else None))
    # Lines in a colour of your own (red).
    fx = bpy.context.scene.sequence_editor.strips_all[fx.name]
    tree = edges.nodes(fx)
    edges._sock(tree.nodes["Line Colour"].inputs, "Factor_Float").default_value = 0.0
    edges._sock(tree.nodes["Line Colour"].inputs, "A_Color").default_value = (1.0, 0.0, 0.0, 1.0)
    fx.invalidate_cache('COMPOSITE')
    red = render(os.path.join(folder, "red.png"))
    lit = red.max(axis=2) > 0.3
    h.check("...or a line colour of your own (red lines)", lit.mean() > 0.01
            and float(np.median(red[lit][:, 0] - red[lit][:, 1])) > 0.3, float(lit.mean()))
    # Layer modes: Over = dark lines multiplied onto the picture, its colours kept.
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.edges_style(style="OVER")
    fx = bpy.context.scene.sequence_editor.strips_all[fx.name]
    over = render(os.path.join(folder, "over.png"))
    same = (np.abs(over - before).max(axis=2) < 0.05).mean()
    darker = (over.mean(axis=2) < before.mean(axis=2) - 0.2).mean()
    h.check("Over: layer mode Multiply: the picture stays, darkened along its edges",
            fx.blend_type == 'MULTIPLY' and same > 0.5 and darker > 0.005, (fx.blend_type, float(same), float(darker)))
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.edges_style(style="GLOW")
    fx = bpy.context.scene.sequence_editor.strips_all[fx.name]
    fx.blend_type = 'SCREEN'
    screen = render(os.path.join(folder, "screen.png"))
    h.check("layer mode Screen: light lines over the picture (it shows through)",
            (np.abs(screen - before).max(axis=2) < 0.05).mean() > 0.5
            and (screen.mean(axis=2) > before.mean(axis=2) + 0.2).mean() > 0.005)
    fx.blend_type = 'REPLACE'
    # A Find Edges clip made before Colour from Picture existed gets it.
    tree = edges.nodes(fx)
    lc = tree.nodes["Line Colour"]
    tree.links.new(next(x for x in tree.nodes if x.bl_idname == "NodeGroupInput").outputs[0],
                   edges._sock(tree.nodes["Lines"].inputs, "B_Color"))
    tree.nodes.remove(lc)
    h.check("an older Find Edges clip gets Colour from Picture when its look is opened",
            "Line Colour" in edges.nodes(fx).nodes)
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

    # A picture pasted while the Effects track is the active one (Ollie:
    # pasting from the clipboard "stopped working": clicking the Find Edges
    # clip made its track active, and the picture was sent there).
    ip = h.module("features.canvas_edit.image_paste")
    attrs = h.module("features.edit.attributes")
    sc = bpy.context.scene
    fx_track = tracks.track_of_channel(sc, halves[0].channel)
    tracks.set_active(sc, fx_track)
    sc.frame_current = clips.start(halves[0]) + 2
    pic = np.zeros((90, 160, 4), np.float32)
    pic[..., 1], pic[..., 3] = 1.0, 1.0
    real = (ip.read_system, ip.sequence)
    ip.read_system, ip.sequence = (lambda window=None: pic), (lambda: None)
    try:
        with h.override('SEQUENCE_EDITOR'):
            got = attrs.paste_picture(bpy.context)
    finally:
        ip.read_system, ip.sequence = real
    yield 0.3
    sc = bpy.context.scene
    placed = sc.sequence_editor.strips_all.get(got.name) if not isinstance(got, (str, type(None))) else None
    where = tracks.name(sc, tracks.track_of_channel(sc, placed.channel)) if placed else got
    h.check("a picture pasted while the Effects track is active goes on a video track for pictures, at the playhead",
            placed is not None and where not in ("Effects", "Titles") and clips.start(placed) == sc.frame_current,
            where)


h.run(steps())
