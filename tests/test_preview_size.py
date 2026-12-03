"""Changing the preview size (25 / 50 / 100 %) while footage plays, at 1x and
1.5x (Ollie: "changing the display size to 25% is crashing plastron,
especially when 1.5x speed is chosen")."""
import os
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import harness as h  # noqa: E402

media = h.module("features.edit.media")
speed = h.module("features.review.speed")
proxies = h.module("features.edit.proxies")


def preview_space():
    for area in bpy.context.screen.areas:
        if area.type == 'SEQUENCE_EDITOR' and area.spaces[0].view_type == 'PREVIEW':
            return area, area.spaces[0]
    return None, None


def steps():
    yield 1.0
    sc = bpy.context.scene
    folder = os.path.join(bpy.app.tempdir, "psize")
    os.makedirs(folder, exist_ok=True)
    movie = os.path.join(folder, "big.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "testsrc=size=1920x1080:rate=30:duration=20", "-f", "lavfi",
                    "-i", "sine=frequency=440:duration=20", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", movie], check=True)
    bpy.context.window_manager.plastron_mode = 'Edit'
    yield 1.0
    media.place(sc, movie, frame=1)
    for _ in range(40):
        yield 0.1
    area, space = preview_space()
    h.check("there's a video preview", space is not None)
    video = next(c for c in sc.sequence_editor.strips_all if c.type == 'MOVIE')
    for _ in range(300):
        yield 0.1
        if not proxies.missing(video):
            break
    h.check("placed footage gets 25 % copies as well as 50 % (Ollie: 25 % decoded his 4K footage every frame)",
            proxies.has_copy(video, 'PROXY_25') and proxies.has_copy(video, 'PROXY_50'),
            proxies.proxy_files(video))
    sc.frame_current = 10
    for rate in (1.0, 1.5):
        with h.override('SEQUENCE_EDITOR'):
            bpy.ops.plastron.play_speed(speed=rate)
        yield 0.2
        h.move(*h.center(h.region(h.area('SEQUENCE_EDITOR'))))
        h.key('SPACE')
        for size in ('PROXY_25', 'PROXY_50', 'PROXY_100', 'PROXY_25', 'PROXY_50', 'PROXY_25'):
            for _ in range(3):
                yield 0.1
            with h.override('SEQUENCE_EDITOR'):
                bpy.ops.plastron.preview_size(size=size)
            h.check(f"{rate}x: the preview size menu switches to {size} straight away (copies there)",
                    space.proxy_render_size == size, space.proxy_render_size)
        for _ in range(5):
            yield 0.1
        h.key('SPACE')
        yield 0.5
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.play_speed(speed=1.0)
        bpy.ops.plastron.preview_size(size='PROXY_50')
    # A size whose copies aren't made yet: they're made first, then it switches.
    import os as _os
    _os.remove(proxies.proxy_files(video)[0])
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.preview_size(size='PROXY_25')
    h.check("25 % without its copies: stays at 50 % while they're made", space.proxy_render_size == 'PROXY_50')
    h.redraw()
    yield 0.3
    h.screenshot("preview_size_making")
    for _ in range(300):
        yield 0.1
        if space.proxy_render_size == 'PROXY_25':
            break
    h.check("...then switches to 25 % once they're ready",
            space.proxy_render_size == 'PROXY_25' and proxies.has_copy(video, 'PROXY_25'), space.proxy_render_size)


h.run(steps())
