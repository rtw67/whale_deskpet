# -*- coding: utf-8 -*-
"""转圈精灵表 -> spin_1..spin_8.png（原地转一圈）。

原图是同一姿势的 5 个角度（正面 / 右前 / 右侧 / 右后 / 背面），5 格横排。
按身体中线（不透明像素的中位 x）左右对齐、按脚底对齐，再镜像出左半边拼成 8 帧。
旋转图的裁切框不能像 --each 那样按包围盒算（细绳左右不对称，人会左右跳）。
缩小按方块多数决（同 slice_sheet.py），输出只能是全透明或全不透明，否则描边会混出品红色的边。

    python skins/koishi/source/spin_frames.py [原图] [输出目录]
"""
import sys, os
try:
    from PIL import Image
except ImportError:
    sys.exit("要装 Pillow：pip install pillow")

SRC = sys.argv[1] if len(sys.argv) > 1 else "spin_source.png"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCALE = 0.305
im = Image.open(SRC).convert("RGBA")
from collections import deque


def drop_debris(fig):
    """去掉和主体不相连的小碎块（相邻格子的绳子尾巴串进了这一格）。"""
    px = fig.load()
    w, h = fig.size
    seen = set()
    comps = []
    for y in range(h):
        for x in range(w):
            if px[x, y][3] and (x, y) not in seen:
                q = deque([(x, y)]); seen.add((x, y)); pts = []
                while q:
                    cx_, cy_ = q.popleft(); pts.append((cx_, cy_))
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            nx, ny = cx_ + dx, cy_ + dy
                            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and px[nx, ny][3]:
                                seen.add((nx, ny)); q.append((nx, ny))
                comps.append(pts)
    if len(comps) < 2:
        return fig
    big = max(len(c) for c in comps)
    for c in comps:
        if len(c) < big * 0.05:
            for x, y in c:
                px[x, y] = (0, 0, 0, 0)
            print("  去掉碎块 %d 像素" % len(c))
    return fig


w, h = im.size; cw = w // 5
cells = []
for i in range(5):
    cell = im.crop((i * cw, 0, (i + 1) * cw, h))
    fig = drop_debris(cell)
    box = fig.getbbox()
    fig = fig.crop(box)
    px = fig.load(); xs = []
    for x in range(fig.width):
        for y in range(fig.height):
            if px[x, y][3]:
                xs.append(x)
    xs.sort()
    cells.append({"fig": fig, "cx": xs[len(xs) // 2], "bottom": fig.height})   # 中位 x 当身体中心
    print("格 %d: %dx%d 身体中心 x=%d" % (i + 1, fig.width, fig.height, xs[len(xs) // 2]))

W = max(c["fig"].width for c in cells); H = max(c["fig"].height for c in cells)
canvas_w = W + 20; canvas_h = H
frames = []
for c in cells:
    f = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    f.alpha_composite(c["fig"], (canvas_w // 2 - c["cx"], canvas_h - c["bottom"]))
    frames.append(f)
# 8 帧：正面 -> 右前 -> 右侧 -> 右后 -> 背面 -> 镜像回来
order = [frames[0], frames[1], frames[2], frames[3], frames[4],
         frames[3].transpose(Image.FLIP_LEFT_RIGHT), frames[2].transpose(Image.FLIP_LEFT_RIGHT),
         frames[1].transpose(Image.FLIP_LEFT_RIGHT)]
def shrink(f, k):
    """按 k 缩小，跟 tools/slice_sheet.py 一样按方块多数决合成：半透明的边会混出粉边（窗口用品红抠色），
    所以结果只有「全透明 / 全不透明」两种像素。"""
    w, h = max(1, round(f.width * k)), max(1, round(f.height * k))
    src = f.load()
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dst = out.load()
    for y in range(h):
        y0, y1 = int(y / k), min(int((y + 1) / k) + 1, f.height)
        for x in range(w):
            x0, x1 = int(x / k), min(int((x + 1) / k) + 1, f.width)
            rs = gs = bs = n = total = 0
            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    total += 1
                    r, g, b, a = src[xx, yy]
                    if a >= 128:
                        rs += r; gs += g; bs += b; n += 1
            if n and n * 2 >= total:
                dst[x, y] = (rs // n, gs // n, bs // n, 255)
    return out


for i, f in enumerate(order, 1):
    drop_debris(shrink(f, SCALE)).save(os.path.join(OUT, "spin_%d.png" % i))
print("输出 %dx%d -> 缩放后 %dx%d" % (canvas_w, canvas_h, order[0].width * SCALE, order[0].height * SCALE))
