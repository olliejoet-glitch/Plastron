"""Timeline header: transport, add track, snapping, loop range, clip volume.
Features add their own controls with add_section() (e.g. voice recording)."""

from ..core import hidden_ui

_sections = []     # draw(layout, context) functions from features
_prefixes = []     # ...drawn first (both headers); True = draw nothing else in the timeline's
_preview = []      # ...in the video preview's header
SIZE_DRAW = []     # draws the preview size menu instead of Blender's (features/edit/proxies)


def add_section(func):
    """func(layout, context) draws after the track buttons."""
    _sections.append(func)


def add_prefix(func):
    """func(layout, context) draws at the start of the timeline and preview headers."""
    _prefixes.append(func)


def add_preview_section(func):
    """func(layout, context) draws in the video preview's header."""
    _preview.append(func)


def draw_preview(layout, context):
    """Edit mode's video preview: transport, frame, how big the picture plays."""
    scene = context.scene
    playing = context.screen.is_animation_playing
    row = layout.row(align=True)
    row.operator("screen.frame_jump", text="", icon='REW').end = False
    row.operator("screen.animation_play", text="", icon='PAUSE' if playing else 'PLAY')
    row.operator("screen.frame_jump", text="", icon='FF').end = True
    layout.prop(scene, "frame_current", text="")
    for func in _prefixes:
        func(layout, context)
    for func in _preview:
        layout.separator(type='LINE')
        func(layout, context)
    layout.separator_spacer()
    if SIZE_DRAW:
        for func in SIZE_DRAW:
            func(layout, context)
    else:
        layout.prop(context.space_data, "proxy_render_size", text="")
    layout.operator("sequencer.view_all_preview", text="", icon='ZOOM_ALL')


def draw(self, context):
    layout = self.layout
    scene = context.scene
    playing = context.screen.is_animation_playing
    if getattr(context.space_data, "view_type", 'SEQUENCER') == 'PREVIEW':
        draw_preview(layout, context)
        return
    for func in _prefixes:
        func(layout, context)

    row = layout.row(align=True)
    row.operator("screen.frame_jump", text="", icon='REW').end = False
    row.operator("screen.animation_play", text="", icon='PAUSE' if playing else 'PLAY')
    row.operator("screen.frame_jump", text="", icon='FF').end = True
    layout.prop(scene, "frame_current", text="")

    layout.separator(type='LINE')
    from .edit_tools import active_tool
    tool = active_tool(context)
    row = layout.row(align=True)
    row.operator("plastron.timeline_tool", text="Move", icon='RESTRICT_SELECT_OFF',
                 depress=tool == 'MOVE').tool = 'MOVE'
    row.operator("plastron.timeline_tool", text="Slice", icon='SCULPTMODE_HLT',
                 depress=tool == 'SLICE').tool = 'SLICE'

    layout.separator(type='LINE')
    row = layout.row(align=True)
    row.operator("plastron.panel_new", text="New Panel", icon='ADD')
    row.operator("plastron.clip_split", text="", icon='SCULPTMODE_HLT')

    layout.separator(type='LINE')
    row = layout.row(align=True)
    row.operator("plastron.track_add", text="Video Track", icon='ADD').kind = 'VIDEO'
    row.operator("plastron.track_add", text="Audio Track", icon='ADD').kind = 'AUDIO'
    row.operator("plastron.track_remove", text="", icon='REMOVE')

    for section in _sections:
        layout.separator(type='LINE')
        section(layout, context)

    layout.separator_spacer()

    strip = scene.sequence_editor.active_strip if scene.sequence_editor else None
    if strip and strip.type == 'SOUND' and strip.select:
        layout.prop(strip.plastron, "volume", text="Clip Volume", slider=True)

    ts = scene.tool_settings
    layout.prop(ts, "use_snap_sequencer", text="", icon='SNAP_ON' if ts.use_snap_sequencer else 'SNAP_OFF')
    from . import rate
    rate.draw_header(layout, context)
    tl = scene.plastron_timeline
    row = layout.row(align=True)
    row.prop(tl, "range_auto", text="Auto" if tl.range_auto else "Range", toggle=True,
             icon='AUTO' if tl.range_auto else 'PREVIEW_RANGE')
    row.prop(tl, "range_start", text="")
    row.prop(tl, "range_end", text="")
    row = layout.row(align=True)
    row.prop(scene, "use_preview_range", text="Loop", toggle=True)
    sub = row.row(align=True)
    sub.active = scene.use_preview_range
    sub.prop(scene, "frame_preview_start", text="")
    sub.prop(scene, "frame_preview_end", text="")


def register():
    hidden_ui.replace("SEQUENCER_HT_header", "draw", draw)


def unregister():
    pass
