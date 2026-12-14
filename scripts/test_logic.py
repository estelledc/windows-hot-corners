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


def move(x, y, n=12):
    cur[:] = [x, y]
    ticks(n)


def check(name, cond):
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        raise SystemExit(1)


# 1. Cursor in the middle: idle polling, no trigger
ticks(6)
check("idle polling in middle", intervals[-1] == h.IDLE_MS)
check("no trigger in middle", fires == [])

# 2. Top-right dwell -> exactly one trigger, high-frequency polling
move(2558, 1)
check("active polling near edge", intervals[-1] == h.ACTIVE_MS)
check("top-right triggers taskview", fires == [("top", "taskview")])
check("edge-triggered, no repeat", len(fires) == 1)

# 3. Leave, re-arm, bottom-right -> blackscreen
move(1280, 720, 6)
check("re-armed after leaving", obj.armed_top and obj.armed_bottom)
move(2558, 1439)
check("bottom-right triggers blackscreen", fires[-1] == ("bottom", "blackscreen"))
check("exactly two triggers so far", len(fires) == 2)

# 4. Dragging suppresses corners
move(1280, 720, 6)
drag[0] = True
move(2558, 1)
check("drag suppresses trigger", len(fires) == 2)
drag[0] = False

# 5. REGRESSION: short pull-back must re-arm. Old code required 70px from the
#    screen edge, so a user hovering in the corner area could only ever trigger once.
move(1280, 720, 6)
move(2558, 1)
n = len(fires)
for _ in range(3):
    move(2500, 30, 8)      # pull back 58px / 29px, nowhere near 70px from edge
    move(2558, 1)
check("repeated triggers after short pull-back", len(fires) == n + 3)

# 6. REGRESSION: small movements in the corner band must NOT shift the active
#    hit zone. Old adaptive calibration rewrote right 2560 -> 2530 permanently.
move(1280, 720, 6)
n = len(fires)
move(2558, 1)
move(2529, 1, 10)
time.sleep(0.5)                 # let the short action cooldown expire
move(2558, 1)
check("no permanent boundary shift", len(fires) == n + 2)

# 7. Coordinates slightly beyond the cached edge are still a valid corner
move(1280, 720, 6)
n = len(fires)
move(2563, 1)
check("x beyond cached right edge still hits", len(fires) == n + 1)

# 8. Cursor on the top edge but far from the right does not trigger
move(1280, 720, 6)
n = len(fires)
move(1280, 1, 10)
check("no false trigger near top middle", len(fires) == n)
check("no calibration state at all", not hasattr(obj, "right_eff"))

# 9. REGRESSION: Win+Tab is a toggle. Re-triggering while Task View is open
#    must NOT send another Win+Tab (which would close it => "works only once").
calls = []
real_fire = type(obj)._fire
h.taskview_visible = lambda: True
h.send_win_key = lambda vk: calls.append(vk)
real_fire(obj, "taskview", "top")
check("no toggle when task view already open", calls == [])
check("skip counter incremented", obj.stats["skips"] == 1)
h.taskview_visible = lambda: False
obj.taskview_requested_at = 0.0
real_fire(obj, "taskview", "top")
check("Win+Tab sent when task view closed", calls == [h.VK_TAB])
real_fire(obj, "taskview", "top")
check("grace window suppresses a second toggle", calls == [h.VK_TAB])
check("skip counter after grace", obj.stats["skips"] == 2)

# 10. x-direction slack: cursor a few px short of the cached edge still hits
move(1280, 720, 6)
n = len(fires)
move(2538, 1)                 # right=2560, hit=10, slack=16 -> threshold 2534
check("x slack covers near-edge cursor", len(fires) == n + 1)

print("\nStats: %s" % obj.stats)
print("All logic regression tests passed")
