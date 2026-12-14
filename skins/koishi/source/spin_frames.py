# -*- coding: utf-8 -*-
"""转圈精灵表 -> spin_1..spin_8.png（原地转一圈）。

原图是同一姿势的 5 个角度（正面 / 右前 / 右侧 / 右后 / 背面），5 格横排。
按身体中线（不透明像素的中位 x）左右对齐、按脚底对齐，再镜像出左半边拼成 8 帧。
旋转图的裁切框不能像 --each 那样按包围盒算（细绳左右不对称，人会左右跳）。

    python skins/koishi/source/spin_frames.py [原图] [输出目录]
"""
import sys, os
try:
    from PIL import Image
except ImportError:
    sys.exit("要装 Pillow：pip install pillow")

SRC = sys.argv[1] if len(sys.argv) > 1 else "spin_source.png"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCALE = 0.32
im = Image.open(SRC).convert("RGBA")
w, h = im.size; cw = w // 5
cells = []
for i in range(5):
    cell = im.crop((i * cw, 0, (i + 1) * cw, h))
    box = cell.getbbox()
    fig = cell.crop(box)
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
for i, f in enumerate(order, 1):
    f = f.resize((max(1, round(f.width * SCALE)), max(1, round(f.height * SCALE))), Image.LANCZOS)
    f.save(os.path.join(OUT, "spin_%d.png" % i))
print("输出 %dx%d -> 缩放后 %dx%d" % (canvas_w, canvas_h, order[0].width * SCALE, order[0].height * SCALE))
