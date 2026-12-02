"""Find Edges (Ollie: "DaVinci has a find edges filter I can layer over
clips"): an effect clip on an "Effects" track that turns everything under
it into its edges, like Resolve's Edge Detect. Preview header: Find Edges
adds one over the selected clips (else the picture at the playhead).

Each clip has its own compositor node group (a Compositor modifier on an
Adjustment clip, as the Values view): the picture's edges (Blender's
Filter node: Sobel / Prewitt / Kirsch / Laplace) as a mask x Strength, the
lines drawn in a colour over a background (a flat colour, or the picture
itself), mixed back with the picture by Amount. Its look is edited in the
Clip panel straight on the nodes (no copies to keep in step); a split or
copied clip gets its own group. Nothing runs per frame: Blender's sequencer
renders it like any modifier (exports too).
"""

import bpy

from ...config import edit as cfg
from ...timeline import clips, events, tracks
from ...timeline import pause_prefetch as _stop_prefetch

MARK = "plastron_edges"
GROUP = ".PLASTRON Find Edges"


def is_edges(strip):
    return strip is not None and bool(strip.get(MARK))


def edges_track(scene):
    for track in tracks.all_tracks(scene):
        if track.kind == 'VIDEO' and tracks.name(scene, track) == cfg.EDGES_TRACK:
            return track
    return tracks.add(scene, 'VIDEO', track_name=cfg.EDGES_TRACK)


def _sock(sockets, ident):
    return next(s for s in sockets if s.identifier == ident)


def _mix(tree, name):
    n = tree.nodes.new("ShaderNodeMix")
    n.name = n.label = name
    n.data_type = 'RGBA'
    n.clamp_factor = True
    return n


def new_group():
    """A fresh node group with the default look."""
    tree = bpy.data.node_groups.new(GROUP, "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out='INPUT', socket_type='NodeSocketColor')
    tree.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    gi = tree.nodes.new("NodeGroupInput")
    go = tree.nodes.new("NodeGroupOutput")
    filt = tree.nodes.new("CompositorNodeFilter")
    filt.name = "Edges"
    bw = tree.nodes.new("CompositorNodeRGBToBW")
    strength = tree.nodes.new("ShaderNodeMath")
    strength.name = "Strength"
    strength.operation = 'MULTIPLY'
    strength.use_clamp = True
    back, lines, amount = _mix(tree, "Background"), _mix(tree, "Lines"), _mix(tree, "Amount")
    _add_line_colour(tree)
    L = tree.links.new
    L(gi.outputs[0], filt.inputs["Image"])
    L(filt.outputs[0], bw.inputs[0])
    L(bw.outputs[0], strength.inputs[0])
    L(gi.outputs[0], _sock(back.inputs, "B_Color"))                 # (Background: colour .. picture)
    L(strength.outputs[0], _sock(lines.inputs, "Factor_Float"))     # (Lines: the edges in the line colour)
    L(_sock(back.outputs, "Result_Color"), _sock(lines.inputs, "A_Color"))
    L(gi.outputs[0], _sock(amount.inputs, "A_Color"))               # (Amount: picture .. edges)
    L(_sock(lines.outputs, "Result_Color"), _sock(amount.inputs, "B_Color"))
    L(_sock(amount.outputs, "Result_Color"), go.inputs[0])
    d = cfg.EDGES_DEFAULT
    filt.inputs["Type"].default_value = d["method"]
    strength.inputs[1].default_value = d["strength"]
    _sock(amount.inputs, "Factor_Float").default_value = d["amount"]
    set_style(tree, d["style"])
    return tree


def _add_line_colour(tree):
    """The lines' colour: the chosen colour mixed with the picture's own
    ("Colour from Picture"). Also added to groups made before it existed."""
    n = tree.nodes
    if "Line Colour" in n:
        return n["Line Colour"]
    mix = _mix(tree, "Line Colour")
    lines_b = _sock(n["Lines"].inputs, "B_Color")
    _sock(mix.inputs, "A_Color").default_value = tuple(lines_b.default_value)
    _sock(mix.inputs, "Factor_Float").default_value = 0.0
    gi = next(x for x in n if x.bl_idname == "NodeGroupInput")
    tree.links.new(gi.outputs[0], _sock(mix.inputs, "B_Color"))
    tree.links.new(_sock(mix.outputs, "Result_Color"), lines_b)
    return mix


def nodes(strip):
    """The clip's node group (None if it lost it); older groups get the newer nodes."""
    mod = next((m for m in strip.modifiers if m.type == 'COMPOSITOR'), None) if strip else None
    tree = mod.node_group if mod is not None else None
    if tree is not None and "Line Colour" not in tree.nodes and "Lines" in tree.nodes:
        _add_line_colour(tree)
    return tree


def set_style(tree, key, strip=None):
    style = cfg.EDGES_STYLES[key]
    n = tree.nodes
    _sock(n["Background"].inputs, "Factor_Float").default_value = style["picture"]
    _sock(n["Background"].inputs, "A_Color").default_value = style["background"]
    _sock(n["Line Colour"].inputs, "A_Color").default_value = style["lines"]
    _sock(n["Line Colour"].inputs, "Factor_Float").default_value = style["from_picture"]
    if strip is not None:
        strip.blend_type = style["mode"]


def span_for(scene):
    """(start, end) for a new Find Edges clip: the selected picture clips'
    span, else the top picture clip at the playhead, else EDGES_SECONDS."""
    sel = [s for s in clips.top_clips(scene) if s.select and s.type != 'SOUND' and not is_edges(s)]
    if sel:
        return min(map(clips.start, sel)), max(map(clips.end, sel))
    frame = scene.frame_current
    under = [s for s in clips.top_clips(scene) if s.type not in {'SOUND', 'TEXT'} and not is_edges(s)
             and clips.start(s) <= frame < clips.end(s)]
    if under:
        top = max(under, key=lambda s: s.channel)
        return clips.start(top), clips.end(top)
    fps = scene.render.fps / scene.render.fps_base
    return frame, frame + max(1, round(cfg.EDGES_SECONDS * fps))


def add(scene):
    """A Find Edges clip over the selected clips (else the playhead's). Returns it or a message."""
    from .media import _fit, _spare
    track = edges_track(scene)
    if tracks.is_locked(scene, track):
        return f"The {cfg.EDGES_TRACK} track is locked"
    start, end = span_for(scene)
    sed = clips.editor(scene)
    _stop_prefetch(scene)          # (Blender's frames-ahead thread off before the timeline changes)
    strip = sed.strips.new_effect("Find Edges", 'ADJUSTMENT', _spare(scene), frame_start=start, length=end - start)
    strip[MARK] = True
    mod = strip.modifiers.new("Find Edges", 'COMPOSITOR')
    mod.node_group = new_group()
    strip.blend_type = cfg.EDGES_STYLES[cfg.EDGES_DEFAULT["style"]]["mode"]
    with events.batch():
        if not _fit(scene, strip, tracks.channel_of(scene, track), start):
            from ...timeline import ripple
            ripple.remove(scene, strip)
            return f"No room on the {cfg.EDGES_TRACK} track here: turn on its ripple, or make a gap"
        events.clips_changed(scene)
    for s in clips.top_clips(scene):
        s.select = s == strip
    sed.active_strip = strip
    return strip


def _own_group(scene, original, new, **_info):
    """A split / copied Find Edges clip gets its own look to change."""
    if is_edges(new):
        tree = nodes(new)
        mod = next((m for m in new.modifiers if m.type == 'COMPOSITOR'), None)
        if tree is not None and mod is not None and tree is nodes(original):
            mod.node_group = tree.copy()


class PLASTRON_OT_edges_add(bpy.types.Operator):
    """Find Edges: an effect clip that turns the picture under it into its edges
    (over the selected clips, else the picture at the playhead)"""
    bl_idname = "plastron.edges_add"
    bl_label = "Find Edges"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        got = add(context.scene)
        if isinstance(got, str):
            self.report({'WARNING'}, got)
            return {'CANCELLED'}
        for area in context.screen.areas:
            area.tag_redraw()
        return {'FINISHED'}


class PLASTRON_OT_edges_style(bpy.types.Operator):
    """Set the Find Edges look"""
    bl_idname = "plastron.edges_style"
    bl_label = "Find Edges Style"
    bl_options = {'REGISTER', 'UNDO'}

    style: bpy.props.StringProperty()

    def execute(self, context):
        sed = context.scene.sequence_editor
        tree = nodes(sed.active_strip) if sed and is_edges(sed.active_strip) else None
        if tree is None or self.style not in cfg.EDGES_STYLES:
            return {'CANCELLED'}
        set_style(tree, self.style, sed.active_strip)
        sed.active_strip.invalidate_cache('COMPOSITE')
        return {'FINISHED'}


def draw_panel(layout, context, strip):
    """Clip panel section for a Find Edges clip."""
    tree = nodes(strip)
    box = layout.box()
    box.label(text="Find Edges", icon='MOD_EDGESPLIT')
    if tree is None:
        box.label(text="(its look is missing)")
        return
    n = tree.nodes
    box.prop(n["Edges"].inputs["Type"], "default_value", text="Method")
    box.prop(n["Strength"].inputs[1], "default_value", text="Strength")
    row = box.row(align=True)
    for key, style in cfg.EDGES_STYLES.items():
        row.operator("plastron.edges_style", text=style["label"]).style = key
    box.prop(strip, "blend_type", text="Layer Mode")
    row = box.row(align=True)
    row.prop(_sock(n["Line Colour"].inputs, "A_Color"), "default_value", text="Lines")
    sub = row.row(align=True)
    picture = _sock(n["Background"].inputs, "Factor_Float")
    sub.active = picture.default_value < 0.999
    sub.prop(_sock(n["Background"].inputs, "A_Color"), "default_value", text="Paper")
    box.prop(_sock(n["Line Colour"].inputs, "Factor_Float"), "default_value", text="Colour from Picture",
             slider=True)
    box.prop(picture, "default_value", text="Picture Behind", slider=True)
    box.prop(_sock(n["Amount"].inputs, "Factor_Float"), "default_value", text="Amount", slider=True)


def draw_preview_button(layout, context):
    layout.operator("plastron.edges_add", text="Find Edges", icon='MOD_EDGESPLIT')


classes = (PLASTRON_OT_edges_add, PLASTRON_OT_edges_style)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    events.listen("clip_split", _own_group)
    events.listen("clip_duplicated", _own_group)
    from ...timeline import header
    header.add_preview_section(draw_preview_button)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
