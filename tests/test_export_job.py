"""Export Video runs in the background (Ollie: a 42 min export froze Plastron
for 15+ min with no sign of progress): Blender's render job, frames counted,
time left in the top bar, settings put back when it ends; cancelling works."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import harness as h  # noqa: E402

panels = h.module("features.storyboard.panels")
clips = h.module("timeline.clips")
job = h.module("features.export.job")


def _settings(sc):
    r = sc.render
    return (r.resolution_x, r.resolution_y, r.filepath, r.image_settings.file_format,
            sc.frame_start, sc.frame_end, r.use_lock_interface)


def steps():
    yield 1.0
    sc = bpy.context.scene
    first = panels.all_panels(sc)[0]
    panels.create(sc, first.channel, clips.end(first), 96)
    sc.render.use_lock_interface = False
    sc.plastron_timeline.range_auto = False
    sc.frame_start, sc.frame_end = 1, 120
    before = _settings(sc)
    display = bpy.context.preferences.view.render_display_type
    out = os.path.join(bpy.app.tempdir, "job")
    os.makedirs(out, exist_ok=True)
    mp4 = os.path.join(out, "video.mp4")

    with h.override('SEQUENCE_EDITOR'):
        result = bpy.ops.plastron.export_video('EXEC_DEFAULT', filepath=mp4, preset="Animatic (quick)",
                                               resolution="360p")
    h.check("Export Video returns straight away, the render running as a job",
            result == {'FINISHED'} and job.running(), (result, job.running()))
    seen, texts = [], []
    for _ in range(600):
        if not job.running():
            break
        seen.append(job.progress()[0])
        texts.append(job.text())
        yield 0.1
    h.check("the job ends", not job.running())
    h.check("frames are counted as they render (progress goes up)",
            len(set(seen)) >= 3 and seen == sorted(seen), seen[:: max(1, len(seen) // 12)])
    h.check("the top bar line says frames and, after a few, the time left",
            any("/ 120 frames" in t for t in texts) and any(" left" in t and "working" not in t for t in texts),
            texts[-1:] if texts else None)
    h.redraw()
    yield 0.3
    h.screenshot("export_job_done")
    probe = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                            "-show_entries", "stream=width,height,nb_read_frames", "-of", "csv=p=0", mp4],
                           capture_output=True, text=True).stdout.strip()
    h.check("the video is written whole at the chosen size", probe.startswith("640,360,120"), probe)
    h.check("the project's own settings are back", _settings(sc) == before, (_settings(sc), before))
    h.check("...and the render window setting", bpy.context.preferences.view.render_display_type == display)

    # Cancel: a longer export stopped part way with the X on Blender's progress bar.
    sc.frame_end = 3000
    before = _settings(sc)
    with h.override('SEQUENCE_EDITOR'):
        bpy.ops.plastron.export_video('EXEC_DEFAULT', filepath=os.path.join(out, "cut.mp4"),
                                      preset="Animatic (quick)", resolution="360p")
    for _ in range(100):
        if job.progress()[0] >= 5:
            break
        yield 0.1
    with h.override('SEQUENCE_EDITOR'):
        again = bpy.ops.plastron.export_video('EXEC_DEFAULT', filepath=os.path.join(out, "x.mp4"),
                                              preset="Animatic (quick)", resolution="360p")
    h.check("a second export waits for the first", again == {'CANCELLED'})
    h.redraw()
    yield 0.2
    h.screenshot("export_job_running")
    # Blender's cancel X sits at the end of its progress bar in the top bar.
    h.move(1760, 1067)
    yield 0.2
    for x in (1806, 1800, 1812):          # (just left of "Unsaved project" at the right end)
        if not job.running():
            break
        yield from h.drag((x, 1067), (x, 1067), steps=1)
        yield 0.3
    for _ in range(100):
        if not job.running():
            break
        yield 0.1
    h.check("the top bar X stops the export part way", not job.running() and job.last["outcome"] == "cancelled", job.last)
    h.check("...and puts the settings back", _settings(sc) == before, (_settings(sc), before))


h.run(steps())
