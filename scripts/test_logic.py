# -*- coding: utf-8 -*-
"""优化后 tick 逻辑的回归测试（不移动真实鼠标、不触发真实动作）"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import hot_corners as h

cfg = h.load_config()
obj = h.HotCorners(cfg)
cur = [1280, 720]
fires = []
intervals = []


def fake_cursor(pp):
    obj.point.x, obj.point.y = cur[0], cur[1]
    return 1


def fake_key(vk):
    return -32768 if drag[0] else 0


drag = [False]
h.user32.GetCursorPos = fake_cursor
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


# 1. 屏幕中间：低频、零触发
ticks(6)
check("中间位置使用低频轮询", intervals[-1] == h.IDLE_MS)
check("中间位置无触发", fires == [])

# 2. 右上角停留 -> 恰好触发一次，且切到高频
cur[:] = [2558, 1]
ticks(12)
check("接近右边缘切到高频", intervals[-1] == h.ACTIVE_MS)
check("右上角触发一次 taskview", fires == [("top", "taskview")])
check("边沿触发不重复", len(fires) == 1)

# 3. 回到中间重新武装，再到右下角 -> 触发黑屏
cur[:] = [1280, 720]
ticks(6)
check("离开后重新武装", obj.armed_top and obj.armed_bottom)
cur[:] = [2558, 1439]
ticks(12)
check("右下角触发 blackscreen", fires[-1] == ("bottom", "blackscreen"))
check("累计仅两次触发", len(fires) == 2)

# 4. 拖拽时不触发
cur[:] = [1280, 720]
ticks(6)
cur[:] = [2558, 1]
drag[0] = True
ticks(12)
check("拖拽不触发", len(fires) == 2)
drag[0] = False

# 5. 快速路径的 API 调用量
print("\n统计:", obj.stats)
print("完成，逻辑回归通过")
