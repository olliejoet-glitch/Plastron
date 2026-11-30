"""Stage 5 with simulated keys and mouse: rectangle / lasso selection (add,
take away, deselect, undo), V move, Ctrl+T scale / distort / warp, Esc
cancel, Delete, copy / paste between panels, flips."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import harness as h  # noqa: E402

pixels = h.module("features.canvas_edit.pixels")
selection = h.module("features.canvas_edit.selection")
panels = h.module("features.storyboard.panels")
canvas_view = h.module("features.storyboard.canvas_view")
clips_mod = h.module("timeline.clips")


def layer_px():
    mat = pixels.material()
    return pixels.array(mat.plastron_stack.active.paint_image)


def painted(a=None):
    a = layer_px() if a is None else a
    return a[..., 3] > 0.5


def win(px, py):
    """Canvas pixel -> window pixel."""
    with h.override('VIEW_3D'):
        x, y = pixels.region_point(bpy.context, px, py)
    r = h.region(h.area('VIEW_3D'))
    return r.x + x, r.y + y


def sel():
    m = selection.mask(bpy.context)
    return None if m is None else m > 0.5


def steps():
    yield 1.0
    with h.override('VIEW_3D'):
        bpy.ops.plastron.canvas_fit()
    yield 0.5
    h.redraw()
    mat = pixels.material()
    layer = mat.plastron_stack.active
    w, hh = pixels.size()
    a = np.zeros((hh, w, 4), np.float32)
    a[600:700, 1000:1200] = (1.0, 0.0, 0.0, 1.0)          # a red block
    pixels.write(layer.paint_image, a)
    base_count = int(painted().sum())

    # --- M: rectangle selection --------------------------------------------------------------
    h.move(*win(1100, 650))
    yield
    h.key('M')
    yield 0.2
    yield from h.drag(win(980, 580), win(1220, 720))
    yield 0.3
    s = sel()
    h.check("M + drag selects a rectangle", s is not None and s[650, 1100] and not s[650, 900]
            and abs(int(s.sum()) - 240 * 140) < 240 * 140 * 0.08, None if s is None else int(s.sum()))
    stencil = bpy.context.scene.tool_settings.image_paint
    h.check("...and painting is kept inside it (stencil mask)",
            stencil.use_stencil_layer and stencil.stencil_image is not None)
    yield from h.drag(win(1300, 580), win(1400, 720), shift=True)
    yield 0.3
    added = sel()
    h.check("Shift+drag adds to it", added[650, 1350] and added[650, 1100])
    yield from h.drag(win(1300, 580), win(1400, 720), alt=True)
    yield 0.3
    h.check("Alt+drag takes away", not sel()[650, 1350] and sel()[650, 1100])
    h.screenshot("selection")
    h.key('ESC')
    yield 0.2
    h.key('D', ctrl=True)
    yield 0.2
    h.check("Ctrl+D deselects", sel() is None)
    h.key('Z', ctrl=True)
    yield 0.5
    h.check("Ctrl+Z brings the selection back", sel() is not None and sel()[650, 1100])

    # --- L: lasso ------------------------------------------------------------------------------
    h.key('D', ctrl=True)
    yield 0.2
    h.key('L')
    yield 0.2
    path = [(900, 500), (1300, 500), (1100, 800), (900, 500)]
    h.move(*win(*path[0]))
    yield
    h._event('LEFTMOUSE', 'PRESS')
    yield
    for (ax, ay), (bx, by) in zip(path, path[1:]):
        for t in np.linspace(0, 1, 8)[1:]:
            h.move(*win(ax + (bx - ax) * t, ay + (by - ay) * t))
            yield
    h._event('LEFTMOUSE', 'RELEASE')
    yield 0.3
    s = sel()
    h.check("L + drag selects a lasso shape", s is not None and s[550, 1100] and not s[780, 920],
            None if s is None else int(s.sum()))
    # New Panel (N over the timeline) leaves the lasso on (Ollie: "I've made
    # a new panel, and now my lasso tool seems to not be working").
    h.key('D', ctrl=True)
    yield 0.2
    tl = h.area('SEQUENCE_EDITOR')
    sc = bpy.context.scene
    frame0 = sc.frame_current
    sc.frame_current = max(clips_mod.end(s_) for s_ in panels.all_panels(sc)) + 5
    h.move(*h.center(h.region(tl)))
    yield 0.2
    h.key('N')
    yield 0.8
    on = any(o.bl_idname == 'PLASTRON_OT_select_tool' for o in bpy.context.window.modal_operators)
    h.check("...New Panel (N) leaves the lasso on", on and len(panels.all_panels(sc)) == 2)
    h.key('Z', ctrl=True)                      # (the rest of this test works on the first panel)
    yield 0.8
    sc = bpy.context.scene
    sc.frame_current = frame0
    yield 0.5
    h.move(*win(*path[0]))
    yield
    h._event('LEFTMOUSE', 'PRESS')
    yield
    for (ax, ay), (bx, by) in zip(path, path[1:]):
        for t in np.linspace(0, 1, 8)[1:]:
            h.move(*win(ax + (bx - ax) * t, ay + (by - ay) * t))
            yield
    h._event('LEFTMOUSE', 'RELEASE')
    yield 0.3
    s = sel()
    h.check("...and still lassos straight after", s is not None and s[550, 1100] and not s[780, 920],
            None if s is None else int(s.sum()))
    h.key('ESC')
    yield 0.2

    # --- V: move -------------------------------------------------------------------------------
    h.key('A', ctrl=True)      # select all: moves everything on the layer
    yield 0.2
    h.key('V')
    yield 0.2
    yield from h.drag(win(1100, 650), win(1100 + 150, 650 + 100))
    yield 0.5
    p = painted()
    h.check("V + drag moves the pixels", p[750, 1250] and not p[620, 1020] and
            abs(int(p.sum()) - base_count) < base_count * 0.05, int(p.sum()))
    h.check("...and the selection with them", sel()[750, 1250] if sel() is not None else True)
    h.key('ESC')
    yield 0.2
    h.key('Z', ctrl=True)
    yield 0.6
    p = painted()
    h.check("Ctrl+Z puts them back", p[620, 1020] and not p[790, 1340], int(p.sum()))

    # --- Ctrl+T: scale (corner drag), apply with Enter ---------------------------------------
    h.key('D', ctrl=True)
    yield 0.2
    h.move(*win(1100, 650))
    h.key('T', ctrl=True)
    yield 0.3
    yield from h.drag(win(1200, 700), win(1400, 800))     # top-right corner, away
    yield 0.2
    h.screenshot("transform")
    h.key('RET')
    yield 0.6
    p = painted()
    h.check("Ctrl+T, drag a corner, Enter: scaled (corner opposite stays put)",
            p[610, 1010] and p[790, 1390] and int(p.sum()) > base_count * 3.5, int(p.sum()))
    h.key('Z', ctrl=True)
    yield 0.6
    h.check("...undoable", abs(int(painted().sum()) - base_count) < 50, int(painted().sum()))

    # Esc cancels.
    h.key('T', ctrl=True)
    yield 0.3
    yield from h.drag(win(1100, 650), win(1300, 650))
    yield 0.2
    h.key('ESC')
    yield 0.4
    p = painted()
    h.check("Esc cancels a transform", p[650, 1100] and not p[650, 1350]
            and abs(int(p.sum()) - base_count) < 50, int(p.sum()))

    # Ctrl+drag a corner: distort (corner pin).
    h.key('T', ctrl=True)
    yield 0.3
    yield from h.drag(win(1200, 700), win(1300, 900), ctrl=True)
    yield 0.2
    h.key('RET')
    yield 0.6
    p = painted()
    h.check("Ctrl+drag a corner distorts (only that corner moves)",
            p[610, 1010] and p[880, 1290] and not p[880, 1010], int(p.sum()))
    h.key('Z', ctrl=True)
    yield 0.6

    # W: warp, drag a grid point.
    h.key('T', ctrl=True)
    yield 0.3
    h.key('W')
    yield 0.2
    before = layer_px().copy()
    yield from h.drag(win(1133.3, 666.7), win(1133.3, 850))   # an inner warp point, upwards
    yield 0.2
    h.screenshot("warp")
    h.key('RET')
    yield 0.6
    p = painted()
    h.check("W warps: the drawing follows the dragged grid point",
            p[835, 1133] and not painted(before)[835, 1133] and not p[835, 1010], int(p.sum()))
    h.key('Z', ctrl=True)
    yield 0.6

    # --- Delete with a selection erases inside it ----------------------------------------------
    h.key('M')
    yield 0.2
    yield from h.drag(win(980, 580), win(1100, 720))
    yield 0.3
    h.key('ESC')
    yield 0.2
    h.key('DEL')
    yield 0.4
    p = painted()
    h.check("Delete erases the selected pixels", not p[650, 1050] and p[650, 1150])
    h.key('Z', ctrl=True)                              # X erases like Delete (Ollie)
    yield 0.6
    h.check("(Ctrl+Z brings the pixels back)", painted()[650, 1050])
    h.key('X')
    yield 0.4
    p = painted()
    h.check("X erases the selected pixels like Delete", not p[650, 1050] and p[650, 1150])

    # --- Flip ----------------------------------------------------------------------------------
    h.key('D', ctrl=True)
    yield 0.2
    h.key('F', ctrl=True, alt=True)
    yield 0.4
    p = painted()
    h.check("Ctrl+Alt+F with nothing selected flips the layer left-right",
            p[650, w - 1 - 1150] and not p[650, w - 1 - 1050])
    h.key('F', ctrl=True, alt=True, shift=True)
    yield 0.4
    p = painted()
    h.check("Ctrl+Alt+Shift+F flips it upside down", p[hh - 1 - 650, w - 1 - 1150])

    # --- Copy / paste between panels ------------------------------------------------------------
    copied_from = layer_px().copy()
    h.key('C', ctrl=True)
    yield 0.2
    sc = bpy.context.scene
    first = pixels.material()
    sc.frame_current = 49
    yield
    h.key('N')
    yield 0.4
    second = pixels.material()
    h.check("(a new panel is on the canvas)", second is not None and second != first)
    h.key('V', ctrl=True)
    yield 0.4
    names = [l.name for l in second.plastron_stack.layers]
    pasted = layer_px()
    h.check("Ctrl+V pastes in place, as a new layer, on another panel",
            "Pasted" in names and np.array_equal(painted(pasted), painted(copied_from)), names)
    h.screenshot("pasted")

    # Pasting from a panel painted at another size (e.g. an older, smaller one)
    # rescales, so the drawing keeps its place in the frame.
    clipboard = h.module("features.canvas_edit.clipboard")
    small = np.zeros((hh // 2, w // 2, 4), np.float32)
    small[hh // 4 - 10:hh // 4 + 10, w // 4 - 20:w // 4 + 20] = (0, 0, 1, 1)   # centre block
    clipboard._clip["pixels"] = small
    clipboard._clip["frame"] = (w // 2 * 0.8, hh // 2 * 0.8)        # its camera frame, as a copy records it
    h.key('V', ctrl=True)
    yield 0.4
    p = painted()
    h.check("pasting from a smaller panel scales up to this one's size",
            p[hh // 2, w // 2] and p[hh // 2 + 15, w // 2 + 35] and not p[hh // 2 + 30, w // 2],
            int(p.sum()))

    # A picture copied anywhere else (Ollie: "paste images into the panels").
    ip = h.module("features.canvas_edit.image_paste")
    types = [a.type for a in h.window().screen.areas]
    h.check("reading the clipboard (no picture on it here) leaves the layout as it was",
            ip.read_system(h.window()) is None and [a.type for a in h.window().screen.areas] == types)
    pic = np.zeros((90, 160, 4), np.float32)
    pic[..., :] = (0.2, 0.6, 0.3, 1.0)
    pic[:45, :, 0] = 1.0                       # bottom half red (rows bottom-up)
    real_read, real_seq = ip.read_system, ip.sequence
    seq = [5]
    ip.read_system = lambda window=None: pic
    ip.sequence = lambda: seq[0]
    try:
        clipboard._clip["pixels"] = small
        ip.mark_copied()                       # (copied in Plastron at clipboard change 5)
        h.key('V', ctrl=True)
        yield 0.4
        h.check("pixels copied in Plastron last still paste first",
                pixels.active_layer().name == "Pasted", pixels.active_layer().name)
        seq[0] = 6                             # (then a screenshot was copied)
        h.key('V', ctrl=True)
        yield 0.4
        layer = pixels.active_layer()
        a = pixels.array(layer.paint_image)
        from_frame = h.module("features.storyboard.canvas_sync").frame_px(pixels.material().plastron_stack)
        fw = from_frame[0]
        h.check("a picture copied elsewhere pastes as a new layer 'Image'", layer.name == "Image", layer.name)
        h.check("...fitted to the camera frame (16:9 fills it), right way up",
                a[hh // 2 - int(from_frame[1] * 0.3), w // 2, 0] > 0.9
                and a[hh // 2 + int(from_frame[1] * 0.3), w // 2, 0] < 0.5
                and a[hh // 2, int(w / 2 + fw * 0.48), 3] > 0.9 and a[hh // 2, int(w / 2 + fw * 0.52), 3] < 0.1,
                (a[hh // 2, w // 2], a[hh // 2, int(w / 2 + fw * 0.52)]))
        tall = np.ones((200, 50, 4), np.float32)
        out = ip.fitted(tall, 400, 300, (320, 180), "contain")
        cover = ip.fitted(tall, 400, 300, (320, 180), "cover")
        h.check("a tall picture fits inside the frame ('contain') or fills it ('cover')",
                out[150, 200, 3] > 0.9 and out[150, 100, 3] < 0.1 and out[245, 200, 3] < 0.1
                and cover[150, 60, 3] > 0.9 and cover[150, 30, 3] < 0.1 and cover[245, 200, 3] < 0.1)
        h.screenshot("pasted_image")
    finally:
        ip.read_system, ip.sequence = real_read, real_seq


h.run(steps())
