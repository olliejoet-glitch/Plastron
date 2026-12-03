"""Exports (File menu): animatic video, panel sheet (PDF), shot list (CSV)."""

# Animatic video: size (each panel is re-made at this size, not the small
# timeline thumbnail), container / codecs (Blender's FFmpeg names).
ANIMATIC_SIZE = (1920, 1080)
ANIMATIC_FORMAT = 'MPEG4'
ANIMATIC_CODEC = 'H264'
ANIMATIC_AUDIO = 'AAC'
ANIMATIC_QUALITY = 'HIGH'          # constant rate factor: LOW / MEDIUM / HIGH / PERC_LOSSLESS ...

# Panel sheet (PDF): page size in points (A4 landscape), margin, grid.
SHEET_PAGE = (842, 595)
SHEET_MARGIN = 30
SHEET_COLUMNS = 3
SHEET_ROWS = 2
SHEET_GAP = 14
SHEET_FONT_SIZE = 9

# Captions (File > Export Captions): from the voice clips' transcripts.
CAPTION_MAX_CHARS = 42          # a caption line (YouTube reads these well)
CAPTION_MAX_SECONDS = 5.0
CAPTION_GAP = 0.6               # a pause this long starts a new caption
CAPTION_MIN_SECONDS = 0.8       # captions stay up at least this long (if there's room)
CAPTION_FLUFFS = ("um", "umm", "uh", "uhh", "erm", "er", "hmm", "mm", "ah")   # left out

# Export Video: resolution choices in its dialog ("From preset" = the
# preset's own size). (name, width, height), first = the default after the preset.
VIDEO_RESOLUTIONS = [
    ("4K (2160p)", 3840, 2160),
    ("1440p", 2560, 1440),
    ("1080p", 1920, 1080),
    ("720p", 1280, 720),
    ("480p", 854, 480),
    ("360p", 640, 360),
]

# Export Audio (File menu): the whole mix, or only the selected clips.
# (name, extension, Blender container, codec, sample format)
AUDIO_FORMATS = [
    ("WAV", ".wav", 'WAV', 'PCM', 'S24'),
    ("FLAC", ".flac", 'FLAC', 'FLAC', 'S24'),
    ("MP3", ".mp3", 'MP3', 'MP3', 'S16'),
]
AUDIO_RATE = 48000

# Exports running in the background (Export Video / Animatic): the top bar's
# "Exporting n / m frames  ·  x min left" is redrawn this often (seconds);
# the time left shows once this many frames are done (the first are slow).
EXPORT_PROGRESS_REDRAW = 1.0
EXPORT_ETA_AFTER_FRAMES = 10
