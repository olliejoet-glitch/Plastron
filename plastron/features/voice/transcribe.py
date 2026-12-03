"""Transcription jobs: one per take, run once after recording, in a separate
process (transcribe_worker.py) so Blender never waits. A timer checks on the
running job (only while there is one).
"""

import json
import os
import subprocess
import sys
import time

import bpy

from ...config import voice as cfg
from ...core import deps
from . import takes

WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transcribe_worker.py")

_queue = []                    # [(take uid, wav path)]
_job = {"proc": None, "uid": None, "wav": None, "out": None, "started": 0.0, "log": None}
TIMEOUT = 30 * 60              # seconds: a job running longer than this is stuck (long takes: more)
_listeners = []                # func() after a transcript arrives
_last_error = [""]


def listen(func):
    _listeners.append(func)


def fake():
    return bool(os.environ.get("PLASTRON_FAKE_TRANSCRIBE"))


def queue(take, wav_path):
    if pending(take.uid):               # (already waiting / running: once is enough)
        return
    take.status = 'WAITING'
    _queue.append((take.uid, wav_path))
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=0.1, persistent=True)


def busy():
    return bool(_queue) or _job["proc"] is not None


def log_path():
    return os.path.join(bpy.utils.user_resource('CONFIG'), "plastron_transcribe.log")


def status():
    if _job["proc"] is not None:
        secs = int(time.monotonic() - _job["started"])
        try:
            with open(_job["out"] + ".status", encoding="utf-8") as f:
                doing = f.read().strip()
        except OSError:
            doing = ""
        more = f", {len(_queue)} more waiting" if _queue else ""
        return f"{doing or 'Transcribing...'}  ({secs // 60}:{secs % 60:02d}{more})"
    if _queue:
        return deps.status() or "Transcription waiting..."
    return _last_error[0]


def pending(uid):
    """Is this take waiting or being transcribed right now?"""
    return _job["uid"] == uid or any(u == uid for u, _w in _queue)


def write_wav(sound, path, rate=16000):
    """Any sound (a recording, footage's sound, packed or not) as the 16 kHz
    mono WAV the worker reads. False if it has no audio."""
    import wave
    import numpy as np
    from ..audio import analysis
    data = analysis.read(analysis.sound_path(sound), rate, keep=False)
    if not len(data):
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return True


def queue_again(take):
    """Transcribe a take again (e.g. after a failure). Its sound is written
    out as a WAV first: footage's sound is a video file, which the worker
    can't read (Transcribe Again on footage always failed)."""
    if take.sound is None or pending(take.uid):
        return False
    path = os.path.join(bpy.app.tempdir, "plastron_recordings", take.uid + "_again.wav")
    try:
        if not write_wav(take.sound, path):
            return False
    except Exception as err:            # (a sound that can't be read)
        _fail(take.uid, f"couldn't read its sound ({err})")
        return False
    queue(take, path)
    return True


def _set(uid, **values):
    """Set values on every copy of the take (split clips share takes)."""
    for scene in bpy.data.scenes:
        if not hasattr(scene, "plastron_timeline") or scene.sequence_editor is None:
            continue
        for _strip, take in takes.all_takes(scene):
            if take.uid == uid:
                for key, value in values.items():
                    if key == "words":
                        takes.set_words(take, value)
                    else:
                        setattr(take, key, value)


def time_limit(wav):
    """How long a job may run before it counts as stuck: TIMEOUT, or for a
    long take 4x its length + 10 min (slow computers transcribe at about
    real time)."""
    try:
        import wave
        with wave.open(wav) as w:
            seconds = w.getnframes() / w.getframerate()
    except (OSError, EOFError, wave.Error):
        seconds = 0.0
    return max(TIMEOUT, seconds * 4 + 600)


def packages():
    """The packages transcription needs."""
    return dict(cfg.PACKAGES)


def _ready():
    """The packages are in place (installing them once, in the background)."""
    return deps.ensure(cfg.PACKAGES, "transcription")


def _threads():
    return max(1, (os.cpu_count() or 2) - cfg.TRANSCRIBE_SPARE_CORES)


def _start(uid, wav):
    out = wav + ".json"
    env = dict(os.environ)
    env["PYTHONPATH"] = deps.folder()
    if cfg.UMS.get("second_pass"):                     # (listen again for ums Whisper left out)
        env["PLASTRON_FILLERS"] = json.dumps(list(cfg.UMS["words"]))
    env["PLASTRON_THREADS"] = str(_threads())
    env.setdefault("HF_HOME", os.path.join(bpy.utils.user_resource('CONFIG'), "plastron_models"))
    python = deps.python()
    if python is None:
        _fail(uid, "Blender's Python wasn't found")
        return
    args = [python, WORKER, wav, out, cfg.TRANSCRIBE_MODEL, cfg.TRANSCRIBE_PROMPT]
    if fake():
        args.append("--fake")
    for stale in (out, out + ".status"):
        if os.path.exists(stale):
            os.remove(stale)
    os.makedirs(os.path.dirname(log_path()), exist_ok=True)     # (a fresh install: no config folder yet)
    log = open(log_path(), "a", encoding="utf-8")
    log.write(f"\n--- {time.ctime()}  {' '.join(args[:4])}\n")
    log.flush()
    # No console window, and a lower priority than Plastron (Ollie: Plastron
    # was "quite slow when navigating" around a transcription).
    flags = (0x08000000 | 0x00004000) if sys.platform == "win32" else 0   # NO_WINDOW | BELOW_NORMAL
    nice = None if sys.platform == "win32" else (lambda: os.nice(10))
    _job.update(proc=subprocess.Popen(args, env=env, creationflags=flags, stdout=log,
                                      stderr=subprocess.STDOUT, preexec_fn=nice),
                uid=uid, wav=wav, out=out, started=time.monotonic(), log=log, limit=time_limit(wav))
    _set(uid, status='RUNNING')


def _fail(uid, why):
    _set(uid, status='FAILED', error=why)
    _last_error[0] = f"Transcription failed: {why[:80]} (Transcribe Again on the clip)"
    print("Plastron: transcription failed:", why)


def _finish():
    uid, out = _job["uid"], _job["out"]
    if _job["log"] is not None:
        _job["log"].close()
    _job.update(proc=None, uid=None, wav=None, out=None, log=None)
    try:
        with open(out, encoding="utf-8") as f:
            result = json.load(f)
    except (OSError, ValueError) as err:
        result = {"error": f"no result ({err})"}
    if "words" in result:
        _set(uid, words=result["words"], status='DONE', error="")
        _last_error[0] = ""
    else:
        _fail(uid, result.get("error", "unknown error") + f" - details: {log_path()}")
    for func in _listeners:
        func()
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type in {'SEQUENCE_EDITOR', 'TEXT_EDITOR'}:
                area.tag_redraw()


def _tick():
    from ...core.handlers import rendering
    if rendering():                     # a video export is reading the clips
        return 1.0
    try:
        return _step()
    except Exception as err:            # never let the queue stop for good
        import traceback
        traceback.print_exc()
        if _job["uid"]:
            _fail(_job["uid"], str(err))
            _job.update(proc=None, uid=None, wav=None, out=None, log=None)
        return 1.0 if _queue else None


def _step():
    proc = _job["proc"]
    if proc is not None:
        if proc.poll() is None:
            if time.monotonic() - _job["started"] > _job.get("limit", TIMEOUT):
                proc.kill()
                proc.wait()
            else:
                _redraw_header()
                return 0.5
        _finish()
    if not _queue:
        return None
    if not fake() and not _ready():
        return 2.0                       # waiting for the one-time install
    uid, wav = _queue.pop(0)
    _start(uid, wav)
    return 0.5


def _redraw_header():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'SEQUENCE_EDITOR':
                for region in area.regions:
                    if region.type == 'HEADER':
                        region.tag_redraw()


def wait_all(timeout=60.0):
    """Tests: run the queue to the end now."""
    import time
    end = time.monotonic() + timeout
    while busy() and time.monotonic() < end:
        delay = _tick()
        if delay is None and not busy():
            break
        time.sleep(0.1)


def register():
    pass


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
