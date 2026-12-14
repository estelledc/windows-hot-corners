# -*- coding: utf-8 -*-
"""Regression tests for the corner-detection state machine.

No real mouse movement, no real actions, no real windows. Output is ASCII-safe
so it also runs on GitHub Actions Windows runners (cp1252 console).
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import hot_corners as h

cfg = dict(h.DEFAULTS)            # never depend on the machine's config.json
obj = h.HotCorners(cfg)
FIXED_BOUNDS = (0, 0, 2560, 1440)  # CI runners have a different screen size
obj._bounds = lambda: FIXED_BOUNDS
obj.bounds = FIXED_BOUNDS
cur = [1280, 720]
fires = []
intervals = []


def fake_cursor(pp):
    obj.point.x, obj.point.y = cur[0], cur[1]
    return 1


def fake_key(vk):
    return -32768 if drag[0] else 0


drag = [False]
h.log = lambda msg: None           # keep tests out of the real runtime log
obj.get_cursor = fake_cursor          # physical or logical cursor API, per DPI mode
h.user32.GetAsyncKeyState = fake_key
obj._set_interval = lambda ms: intervals.append(ms)
obj._fire = lambda a, z: fires.append((z, a))


def ticks(n, gap=0.03):
    for _ in range(n):
        obj.tick()
        time.sleep(gap)


def check(name, cond):
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        raise SystemExit(1)


# 1. Cursor in the middle: idle polling, no trigger
ticks(6)
check("idle polling in middle", intervals[-1] == h.IDLE_MS)
check("no trigger in middle", fires == [])

# 2. Top-right dwell -> exactly one trigger, high-frequency polling
cur[:] = [2558, 1]
ticks(12)
check("active polling near edge", intervals[-1] == h.ACTIVE_MS)
check("top-right triggers taskview", fires == [("top", "taskview")])
check("edge-triggered, no repeat", len(fires) == 1)

# 3. Leave, re-arm, bottom-right -> blackscreen
cur[:] = [1280, 720]
ticks(6)
check("re-armed after leaving", obj.armed_top and obj.armed_bottom)
cur[:] = [2558, 1439]
ticks(12)
check("bottom-right triggers blackscreen", fires[-1] == ("bottom", "blackscreen"))
check("exactly two triggers so far", len(fires) == 2)

# 4. Dragging suppresses corners
cur[:] = [1280, 720]
ticks(6)
cur[:] = [2558, 1]
drag[0] = True
ticks(12)
check("drag suppresses trigger", len(fires) == 2)
drag[0] = False

# 5. Coordinate-space offset: after a DPI/zoom change the cursor can only reach
#    right-20 in the corner band. The detector must calibrate and still trigger.
cur[:] = [1280, 720]
ticks(6)
obj.stats["ticks"] = 1            # avoid the 64-tick bounds refresh during the case
obj.right_eff = None
obj.edge_probe = 0
cur[:] = [2540, 1]
ticks(12)
check("edge calibration applied", obj.right_eff == 2541)
check("trigger after calibration", fires[-1] == ("top", "taskview"))
check("exactly three triggers", len(fires) == 3)

# 6. No false calibration for ordinary cursor movement near the top edge
cur[:] = [1280, 720]
ticks(6)
obj.stats["ticks"] = 1
obj.right_eff = None
obj.edge_probe = 0
n_before = len(fires)
cur[:] = [1280, 1]
ticks(8)
check("no false calibration in middle", obj.right_eff is None)
check("no false trigger near top middle", len(fires) == n_before)

print("\nStats: %s" % obj.stats)
print("All logic regression tests passed")
