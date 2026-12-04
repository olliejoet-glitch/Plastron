"""Exports at another size than the project's keep its framing (Ollie: a
1080p export of his 4K project came out zoomed in 2x, the edges cut off):
footage, a moved picture, a panel, a title and an info window, rendered at
1080p and 360p, look like the project frame shrunk (Blender's own
resolution percentage), and every clip is put back after."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import harness as h  # noqa: E402

animatic = h.module("features.export.animatic")
media = h.module("features.edit.media")
titles = h.module("features.edit.titles")
windows = h.module("features.edit.windows")


def load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, hh = img.size
    px = np.empty(w * hh * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(hh, w, 4)[..., :3]


def shrink(a, w):
    """Block mean down to width w (sizes divide evenly)."""
    k = a.shape[1] // w
    hh = a.shape[0] // k
    return a[:hh * k, :w * k].reshape(hh, k, w, k, 3).mean(axis=(1, 3))


def transforms(sc):
    return {s.name: (s.transform.offset_x, s.transform.offset_y, s.transform.scale_x, s.transform.scale_y,
                     getattr(s, "font_size", None))
            for s in sc.sequence_editor.strips_all if s.type != 'SOUND'}


def steps():
    yield 1.0
    sc = bpy.context.scene
    bpy.context.window_manager.plastron_mode = 'Edit'
    yield 1.0
    folder = os.path.join(bpy.app.tempdir, "framing")
    os.makedirs(folder, exist_ok=True)
    movie = os.path.join(folder, "uhd.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "testsrc=size=3840x2160:rate=24:duration=1",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", movie], check=True)
    pic = os.path.join(folder, "pic.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "testsrc2=size=800x600", "-frames:v", "1", pic], check=True)

    clip = media.place(sc, movie, frame=1)[0]
    clip.transform.offset_x, clip.transform.scale_x, clip.transform.scale_y = 300.0, 0.8, 0.8
    small = media.place(sc, pic, frame=1)[0]
    small.transform.offset_x, small.transform.offset_y = -1200.0, 500.0
    title = titles.add(sc, frame=1, text="FRAMING")
    yield 0.5
    ws = windows.new_window(sc, dict(windows.styles())["Green Book"], frame=1)
    yield 0.5
    sc.frame_current = 5
    yield 0.5
    h.check("a 4K project with footage, a moved picture, a title and a window",
            sc.render.resolution_x == 3840 and clip and small and title and ws is not None,
            (sc.render.resolution_x, ws))

    # The project frame at 50 % (Blender's own shrink: the framing to match).
    r = sc.render
    saved = (r.resolution_percentage, r.filepath, r.use_sequencer, r.image_settings.file_format)
    truth = os.path.join(folder, "truth.png")
    r.resolution_percentage, r.filepath, r.use_sequencer = 50, truth, True
    r.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)
    r.resolution_percentage, r.filepath, r.use_sequencer, r.image_settings.file_format = saved
    want = shrink(load(truth), 640)

    before = transforms(sc)
    size_before = (r.resolution_x, r.resolution_y, r.resolution_percentage)
    for size in ((1920, 1080), (640, 360)):
        out = os.path.join(folder, f"export_{size[0]}.png")
        with h.override('SEQUENCE_EDITOR'):
            animatic.still(bpy.context, out, size)
        got = shrink(load(out), 640)
        err = float(np.abs(got - want).mean())
        h.check(f"export at {size[0]}x{size[1]}: the same framing as the project frame (not zoomed)",
                got.shape == want.shape and err < 0.03, (got.shape, round(err, 4)))
    h.check("...every clip's position, size and font size put back", transforms(sc) == before)
    h.check("...and the project's size", (r.resolution_x, r.resolution_y, r.resolution_percentage) == size_before,
            (r.resolution_x, r.resolution_y, r.resolution_percentage))

    # The video export (blocking render) too: a frame of it matches.
    mp4 = os.path.join(folder, "v.mp4")
    with h.override('SEQUENCE_EDITOR'):
        animatic.export(bpy.context, mp4, size=(640, 360), frames=(5, 5))
    frame = os.path.join(folder, "v.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-frames:v", "1", frame], check=True)
    err = float(np.abs(load(frame) - want).mean())
    h.check("Export Video at 360p: the same framing", err < 0.05, round(err, 4))
    h.check("...clips put back after the video too", transforms(sc) == before)


h.run(steps())
