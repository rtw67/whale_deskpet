# -*- coding: utf-8 -*-
"""她的样子：皮肤目录（默认 skins/whale/）里的图片。

换图规则（准备好了直接放进去，不用改代码）：
    <皮肤目录>/<表情>_<序号>.png       比如 idle_1.png、idle_2.png、alarm_1.png
    表情: idle（发呆） blink（眨眼） talk（说话） alarm（举红牌：有事要你处理） qr（要扫码）
          happy（开心） sleep（睡觉） eat（吃白饭） oops（滑跪认错）
    移动: walk（走路，4 帧） stroll（背手踱步，4 帧） hop（1 下蹲 2 腾空） roll（抱成球，1 帧）
          spin（原地转一圈，按序号播；有它就代替 roll）
          dizzy（滚完晕乎乎）—— 都只画朝右的，往左走程序镜像；roll 程序转出 4 个角度
    小动作: stretch yawn look wave fish sit dance dust（见 behavior.py 的 ACTIONS）
    同一个表情多张就按序号轮播。缺的表情退回 idle；idle 是必须有的。
    精灵表（一整张大图）用 tools/slice_sheet.py 切成上面这样的小图。
    PNG 用**硬边**（像素风、没有半透明边）：窗口是靠一个颜色抠透明的，
    半透明的边会混出一圈粉边。角色建议 100 像素高左右（窗口大小会跟着图走）。
"""

import glob
import os
import re

import tkinter as tk

from deskpet.util import ROOT

SKIN_DIR = os.path.join(ROOT, "skins", "whale")      # app 启动时按 config.json 的 skin 改
EXPRESSIONS = ("idle", "blink", "talk", "alarm", "qr", "happy", "sleep", "eat", "oops",
               "walk", "stroll", "hop", "roll", "spin", "dizzy",
               "stretch", "yawn", "look", "wave", "fish", "sit", "dance", "dust",
               # 捉迷藏探头用（可选）：只画伸出来的那部分，图的边就是屏幕边
               "peek_side", "peek_side_oops", "peek_top", "peek_top_oops",
               # 木头人数数（背影 / 捂眼）、猜拳出拳、聊天表情（害羞 / 安慰），都是可选的
               "back", "cover", "rps_rock", "rps_scissors", "rps_paper", "shy", "comfort")
# 不算进窗口大小的表情：探头图只露半截，形状和站着的不一样
NO_SIZE = ("peek_side", "peek_side_oops", "peek_top", "peek_top_oops")
EMPTY_SIZE = (64, 64)      # 皮肤目录不对（没有 idle）时窗口的大小


def load_skin():
    """读皮肤目录（SKIN_DIR）下的图片，返回 {表情: [PhotoImage, ...]}。没有 idle 就返回空 dict。
    必须在 Tk 根窗口建好之后调用。
    """
    out = {}
    for expr in EXPRESSIONS:
        # 只认 <动作>_<数字>.png：精灵表原图之类的（比如 idle_source.png）别被当成一帧
        files = sorted(f for f in glob.glob(os.path.join(SKIN_DIR, "%s_*.png" % expr))
                       if re.fullmatch(r"%s_\d+\.png" % expr, os.path.basename(f)))
        frames = []
        for f in files:
            try:
                frames.append(tk.PhotoImage(file=f))
            except tk.TclError:
                continue
        if frames:
            out[expr] = frames
    if "spin" in out:
        # 有原地转圈的图（spin_1.. 按顺序转一圈）就用它代替翻滚：抱不成球的形象（比如戴大帽子）转图片很怪
        out["roll"] = out.pop("spin")
    elif "roll" in out:
        # 翻滚：一张抱成球的图，转出 0/90/180/270 四帧（往右滚是顺时针）
        ball = out["roll"][0]
        r90 = rotate90(ball)
        out["roll"] = [ball, r90, rotate90(r90), rotate90(rotate90(r90))]
    return out if "idle" in out else {}


def flipped(img, x=True, y=False):
    """翻转：x 左右镜像，y 上下颠倒（两个都翻 = 转 180 度）。Tk 的 copy 支持负的 subsample。"""
    out = tk.PhotoImage()
    out.tk.call(out, "copy", img, "-subsample", -1 if x else 1, -1 if y else 1)
    return out


def mirror(img):
    """左右镜像。"""
    return flipped(img)


def rotate90(img):
    """顺时针转 90 度。一次性的（加载时），慢一点无所谓。"""
    w, h = img.width(), img.height()
    rows = img.tk.splitlist(img.tk.call(img, "data"))
    px = [img.tk.splitlist(r) for r in rows]
    out = tk.PhotoImage(width=h, height=w)
    # 新图 (x', y') = 原图 (y', h-1-x')
    data = " ".join("{" + " ".join(px[h - 1 - nx][ny] for nx in range(h)) + "}"
                    for ny in range(w))
    out.put(data)
    for ny in range(w):
        for nx in range(h):
            if img.transparency_get(ny, h - 1 - nx):
                out.transparency_set(nx, ny, True)
    return out


_MIRRORS = {}


def _mirrored(img):
    key = str(img)
    if key not in _MIRRORS:
        _MIRRORS[key] = mirror(img)
    return _MIRRORS[key]


def size(skin):
    """角色的宽高（像素）：所有帧里最大的。"""
    frames = [f for k, fs in (skin or {}).items() if k not in NO_SIZE for f in fs]
    if not frames:
        return EMPTY_SIZE
    return max(f.width() for f in frames), max(f.height() for f in frames)


def draw(canvas, expr, cx, bottom, skin, tick=0, flip=False):
    """在 canvas 上画一帧：底边中点在 (cx, bottom)。图元都带 "sprite" 标签，方便整帧擦掉。

    缺的表情退回 idle。flip=True 左右镜像（往左走、扭头）。返回实际画的表情。
    """
    canvas.delete("sprite")
    if not skin:
        return None
    if expr not in skin:
        expr = "idle"
    frames = skin[expr]
    img = frames[tick % len(frames)]
    if flip:
        img = _mirrored(img)
    canvas.create_image(cx, bottom, image=img, anchor="s", tags="sprite")
    return expr
