# -*- coding: utf-8 -*-
"""生成软件图标 app.ico（多尺寸，纯 Pillow）"""
import os
from PIL import Image, ImageDraw

S = 4                      # 超采样倍数
LOGICAL = 256              # 逻辑画布尺寸
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "assets", "app.ico")

img = Image.new("RGBA", (LOGICAL * S, LOGICAL * S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)


def P(*v):
    return tuple(int(x * S) for x in v)


def rr(box, r, **kw):
    d.rounded_rectangle(P(*box), radius=int(r * S), **kw)


# 深色圆角底板
rr((8, 8, 248, 248), 44, fill=(28, 34, 46, 255), outline=(70, 84, 108, 255), width=5)
# 屏幕外框 + 底座
rr((34, 42, 222, 204), 20, fill=(38, 47, 63, 255), outline=(126, 148, 180, 255), width=5)
rr((100, 206, 156, 214), 4, fill=(126, 148, 180, 255))
rr((112, 214, 144, 222), 3, fill=(126, 148, 180, 255))

# 右上角：任务视图（青蓝色小窗格）
c1 = (76, 194, 255, 255)
rr((166, 56, 212, 102), 12, fill=c1)
for bx, by in [(172, 62), (192, 62), (172, 82), (192, 82)]:
    rr((bx, by, bx + 16, by + 14), 3, fill=(20, 40, 58, 255))

# 右下角：熄屏（橙色圆环 + 暗心 + 斜杠）
c2 = (255, 176, 84, 255)
d.ellipse(P(160, 138, 212, 190), fill=c2)
d.ellipse(P(174, 152, 198, 176), fill=(28, 34, 46, 255))
d.line(P(178, 156, 194, 172), fill=c2, width=int(5 * S))

img = img.resize((256, 256), Image.LANCZOS)
img.save(OUT, format="ICO",
         sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icon written:", OUT, os.path.getsize(OUT), "bytes")
