"""A kept layout being put back when a project is opened half way (Ollie:
Storyboard came up as five canvases: the start-up rebuild runs from a timer,
and opening a project cancels timers, leaving every area a copy of the
canvas). The rebuild starts again after the load; a mode left broken is
repaired at the next load."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import harness as h  # noqa: E402

mem = h.module("core.layout_memory")
cfg = h.module("config.layout")
settings = h.module("core.user_settings")


def wait_done():
    yield 0.5
    for _ in range(150):
        if not mem.running():
            break
        yield 0.1
    yield 1.0


def kinds(screen):
    return sorted(mem._signature(a) for a in screen.areas)


def steps():
    yield 1.0
    win = h.window()
    path = os.path.join(bpy.app.tempdir, "interrupted.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    yield 0.5
    want = kinds(win.screen)
    # Ollie's own Storyboard: tools | canvas | script over the 3D scene, timeline.
    own = {"rows": [{"size": 0.7, "columns": [
        {"size": 0.15, "area": "tools"}, {"size": 0.6, "area": "canvas"},
        {"size": 0.25, "rows": [{"size": 0.5, "area": "script"}, {"size": 0.3, "area": "scene3d"},
                                {"size": 0.2, "area": "keys"}]}]},
        {"size": 0.3, "area": "timeline"}]}
    settings.set(mem.KEY, {"Storyboard": own})
    mem.restore()
    for _ in range(8):                      # (part way through the rebuild)
        yield 0.05
    h.check("(the rebuild is under way)", mem.running())
    bpy.ops.wm.open_mainfile(filepath=path)
    yield from wait_done()
    yield from wait_done()
    screen = mem._mode_screen("Storyboard")
    got = mem.capture(screen, "Storyboard")
    h.check("a project opened mid-rebuild: the layout is still finished (no canvas copies)",
            got is not None and mem.usable("Storyboard", got) and mem.same_layout(got, own, tol=0.03),
            (got, kinds(screen)))

    # A mode left broken some other way (every area a canvas copy): the
    # next load repairs it.
    settings.set(mem.KEY, {})

    builder = h.module("core.layout")
    placed = {}
    gen = builder._build_tree(win, builder.reduce_to_one_area(win), cfg.MODES["Storyboard"], placed)
    yield 0.2
    for wait in gen:
        yield wait or 0.05
    yield 0.3
    h.check("(every area left a copy of the canvas)",
            all(a.type == 'VIEW_3D' for a in win.screen.areas) and len(win.screen.areas) > 3,
            kinds(win.screen))
    bpy.ops.wm.open_mainfile(filepath=path)
    yield from wait_done()
    yield from wait_done()
    h.check("...the next load puts Plastron's own layout back",
            kinds(mem._mode_screen("Storyboard")) == want, kinds(mem._mode_screen("Storyboard")))
    h.screenshot("layout_interrupted")

    # The script view added to Edit mode (Ollie): an Edit layout kept from
    # before (no script) is dropped once, so the script shows.
    edit = mem._mode_screen("Edit")
    h.check("Edit mode has the script view", any(a.type == 'TEXT_EDITOR' for a in edit.areas),
            sorted(a.type for a in edit.areas))
    old_edit = {"rows": [{"size": 0.6, "columns": [{"size": 0.3, "area": "media"}, {"size": 0.7, "area": "preview"}]},
                         {"size": 0.4, "area": "timeline"}]}
    settings.set(mem.ADDED_KEY, [])
    settings.set(mem.KEY, {"Edit": old_edit, "Storyboard": own})
    mem._drop_outdated()
    h.check("...a kept Edit layout without it is dropped once (others kept)",
            "Edit" not in settings.get(mem.KEY) and "Storyboard" in settings.get(mem.KEY), settings.get(mem.KEY))
    settings.set(mem.KEY, {"Edit": old_edit})
    mem._drop_outdated()
    h.check("...only once (a layout Ollie makes without it later stays)", "Edit" in settings.get(mem.KEY))
    settings.set(mem.KEY, {})
    # Ollie: the script view in Edit mode was empty (only the mode showing
    # when a project opened got the script).
    script = bpy.data.texts.get(h.module("config.project_defaults").SCRIPT_TEXT_NAME)
    for a in edit.areas:
        if a.type == 'TEXT_EDITOR':
            a.spaces.active.text = None
    bpy.context.window_manager.plastron_mode = 'Edit'
    yield 0.5
    h.redraw()
    yield 0.5
    views = [a.spaces.active.text for a in h.window().screen.areas if a.type == 'TEXT_EDITOR']
    h.check("Edit mode's script view shows the script", views and all(t == script for t in views), views)
    media = next(a for a in h.window().screen.areas if a.type == 'FILE_BROWSER')
    media.type = 'TEXT_EDITOR'                       # (an area turned into a script view by hand)
    yield 0.3
    h.redraw()
    yield 0.5
    h.redraw()
    yield 0.3
    h.check("...an area turned into a script view by hand gets the script too",
            media.spaces.active.text == script, media.spaces.active.text)
    media.type = 'FILE_BROWSER'
    yield 0.3
    bpy.context.window_manager.plastron_mode = 'Storyboard'
    yield 0.5

    # Ollie: the script view in Edit mode was empty (only the mode showing
    # when a project opened got the script).
    script = bpy.data.texts.get(h.module("config.project_defaults").SCRIPT_TEXT_NAME)
    for a in edit.areas:
        if a.type == 'TEXT_EDITOR':
            a.spaces.active.text = None
    bpy.context.window_manager.plastron_mode = 'Edit'
    yield 0.5
    h.redraw()
    yield 0.5
    views = [a.spaces.active.text for a in h.window().screen.areas if a.type == 'TEXT_EDITOR']
    h.check("Edit mode's script view shows the script", views and all(t == script for t in views), views)
    media = next(a for a in h.window().screen.areas if a.type == 'FILE_BROWSER')
    media.type = 'TEXT_EDITOR'                       # (an area turned into a script view by hand)
    yield 0.3
    h.redraw()
    yield 0.5
    h.redraw()
    yield 0.3
    h.check("...an area turned into a script view by hand gets the script too",
            media.spaces.active.text == script, media.spaces.active.text)
    media.type = 'FILE_BROWSER'
    yield 0.3
    bpy.context.window_manager.plastron_mode = 'Storyboard'
    yield 0.5


h.run(steps())
