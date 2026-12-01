"""Rules the code keeps (checked by reading it):
- clips are removed only through timeline/ripple.remove (Blender's Delete,
  which stops the frames-ahead thread first: Python's strips.remove crashed
  Blender while that thread was rendering the clip, e.g. a big dropped video).
- before Python makes, cuts or re-pictures a clip (strips.new_*, strip.split,
  elements.append / pop) the frames-ahead thread is stopped (pause_prefetch
  within the lines just before): Ollie's crash in seq::give_frame_index came
  from a clip changed under that thread."""
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as h  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plastron")


def steps():
    yield 0.5
    found = []
    for folder, _dirs, files in os.walk(ROOT):
        for name in files:
            if not name.endswith(".py"):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    if re.search(r"strips\.remove\(", line):
                        found.append(f"{os.path.relpath(path, ROOT)}:{n}")
    allowed = {"timeline/ripple.py"}
    bad = [w for w in found if w.split(":")[0].replace(os.sep, "/") not in allowed]
    h.check("clips are only removed through ripple.remove", not bad, bad)

    risky = re.compile(r"strips\.new_\w+\(|\.split\(frame=|\b(els|elements)\.(append|pop)\(")
    unguarded = []
    for folder, _dirs, files in os.walk(ROOT):
        for name in files:
            if not name.endswith(".py"):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8") as f:
                lines = f.read().split("\n")
            for n, line in enumerate(lines):
                if risky.search(line):
                    # the function this line is in must stop prefetch before it
                    start = n
                    while start > 0 and not re.match(r"\s*def ", lines[start]):
                        start -= 1
                    if not any("pause_prefetch" in l or "_stop_prefetch" in l for l in lines[start:n]):
                        unguarded.append(f"{os.path.relpath(path, ROOT)}:{n + 1}")
    h.check("clips are made / cut / re-pictured only after the frames-ahead thread is stopped",
            not unguarded, unguarded)


h.run(steps())
