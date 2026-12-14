# -*- coding: utf-8 -*-
"""Reproduce the 'works once, then never again' report without touching the mouse."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import hot_corners as h

cfg = dict(h.DEFAULTS)
obj = h.HotCorners(cfg)
BOUNDS = (0, 0, 2560, 1440)
obj._bounds = lambda: BOUNDS
obj.bounds = BOUNDS
cur = [1280, 720]
fires = []
h.log = lambda msg: None
obj.get_cursor = lambda pp: (setattr(obj.point, "x", cur[0]), setattr(obj.point, "y", cur[1]), 1)[2]
h.user32.GetAsyncKeyState = lambda vk: 0
obj._set_interval = lambda ms: None
obj._fire = lambda a, z: fires.append((z, a, getattr(obj, "right_eff", None)))


def ticks(n, gap=0.026):
    for _ in range(n):
        obj.tick()
        time.sleep(gap)


def move(x, y, n=12):
    cur[:] = [x, y]
    ticks(n)
    print("  move (%4d,%4d) -> fires=%d armed_top=%s right_eff=%s"
          % (x, y, len(fires), obj.armed_top, getattr(obj, "right_eff", None)))


print("CASE A: small movements in the top-right area after one trigger")
obj.stats["ticks"] = 1          # keep away from the 64-tick bounds refresh
move(2558, 1)
move(2529, 1, 10)              # ordinary movement, still near the corner band
move(2558, 1)                  # back to the exact corner
move(1280, 720, 6)
move(2558, 1)
print("  CASE A result: %s\n" % ("BROKEN - corner stopped working" if len(fires) == 1 else "ok, %d triggers" % len(fires)))

print("CASE B: re-arm threshold (release_px=70) with a short pull-back")
fires.clear()
obj2 = h.HotCorners(dict(h.DEFAULTS))
obj2._bounds = lambda: BOUNDS
obj2.bounds = BOUNDS
obj2.get_cursor = lambda pp: (setattr(obj2.point, "x", cur[0]), setattr(obj2.point, "y", cur[1]), 1)[2]
obj2._set_interval = lambda ms: None
obj2._fire = lambda a, z: fires.append((z, a, getattr(obj2, "right_eff", None)))


def ticks2(n, gap=0.026):
    for _ in range(n):
        obj2.tick()
        time.sleep(gap)


def move2(x, y, n=12):
    cur[:] = [x, y]
    ticks2(n)
    print("  move (%4d,%4d) -> fires=%d armed_top=%s"
          % (x, y, len(fires), obj2.armed_top))


move2(2558, 1)
move2(2500, 30, 8)             # pull back 58px horizontally / 29px vertically
move2(2558, 1)
move2(2500, 30, 8)
move2(2558, 1)
print("  CASE B result: %s" % ("BROKEN - only the first trigger works" if len(fires) == 1 else "ok, %d triggers" % len(fires)))
