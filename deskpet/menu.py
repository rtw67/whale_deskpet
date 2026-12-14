# -*- coding: utf-8 -*-
"""桌宠的右键菜单：在她身边冒出一圈蓝色泡泡，可以一层套一层。

    menu = BubbleMenu(root, key_color, owner=她的窗口, log=..., icons=load_icons(...))
    menu.open(cx, cy, items, side)      # cx, cy 是她在屏幕上的中心点

每个泡泡是一个 dict：
    {"label": "消息",                   泡泡上的字，**2~3 个字**（有图标时不显示，也别拿它当说明用）
     "tip": "构建完成",                  悬停时外侧标签的说明，**最多 4 个字**，默认 = label
     "cb": 回调,                         普通项：点了先收起菜单再执行；None = 灰掉不能点
     "sub": True,                        子菜单项：cb 返回下一层的泡泡列表
     "icon": "job"}                      可选：用皮肤里的 menu_job.png 当图标

点子菜单项：这一圈缩回她身上，再冒出下一圈；下一圈的第一个是「返回」。层数不限。
一圈最多 MAX_ITEMS 个，放不下自动分页：最后一个变「下一页」，翻过去后第一个功能位是「上一页」。
泡泡排成弧线：她在屏幕右半边就往左上展开，左半边就往右上展开。

收起：点了普通项 / 点到别处 / 再右键她一次 / 8 秒没碰。
窗口用抠色透明，泡泡之外的地方点击会直接穿透到下面的窗口。

「点到别处」不能靠窗口失焦来判断：右键她的时候 Windows 会把焦点交给她的窗口，
菜单刚弹出来就会收到失焦、立刻又收回去（看起来就是右键没反应）。
所以菜单开着时直接每 50ms 看一眼鼠标键，按下时指针不在泡泡上、也不在她身上，才收起。
"""

import math
import os
import time

import tkinter as tk

from deskpet import winapi
from deskpet.card import overlay_window
from deskpet.theme import BG, BUBBLE, BUBBLE_EDGE, FONT

BUBBLE_HOVER = "#4a9cf0"
SHINE = "#bfe0ff"          # 左上角的高光
DANGER = "#3b4a63"         # 「退出」「返回」用深灰蓝，和功能泡泡分开
DANGER_HOVER = "#556580"
DISABLED = "#6b7586"
TEXT = "#ffffff"

R = 160                    # 弧线半径
D = 50                     # 泡泡直径
SPAN = 140                 # 弧线张开的角度（8 个泡泡时相邻间距约 56，比直径大一点，不挤）
MAX_ITEMS = 8              # 一圈最多几个（含「返回」），再多就挤了
AUTO_CLOSE_MS = 8000
POP_FRAMES = 7             # 冒出来的帧数（16ms 一帧）
FOLD_FRAMES = 5            # 缩回去的帧数

# 泡泡图标：<皮肤目录>/menu_<名字>.png，悬停用 menu_<名字>_hover.png（大一号）。
# 泡泡项里写 "icon": "名字" 就用那个图标；没写的按下面这张表用文字找；都没有就用代码画的泡泡。
# 皮肤里自带的备用图标：msg play feed status home exit back prev next job work perf daily qr
# dnd refresh calendar today chat alarm timer gift trophy outfit sleep sound mute more ok close
# add delete search folder log power save team help fish dice gear start pause music
ICON_KEYS = {"消息": "msg", "互动": "interact", "游戏": "play", "投喂": "feed", "状态": "status",
             "复位": "home", "重启": "refresh", "退出": "exit", "返回": "back", "上一页": "prev", "下一页": "next"}
DARK_LABELS = ("退出", "返回")


def load_icons(skin_dir, into=None):
    """返回 {图标名: (普通图, 悬停图)}，把目录里所有 menu_*.png 都读进来。
    into 给了就合并进这个字典（扩展加自己的图标用：pet.add_icons(目录)）。
    必须在 Tk 根窗口建好之后调用。
    """
    out = {} if into is None else into
    if not os.path.isdir(skin_dir):
        return out
    for f in sorted(os.listdir(skin_dir)):
        if not (f.startswith("menu_") and f.endswith(".png")) or f.endswith("_hover.png"):
            continue
        key = f[5:-4]
        hover = os.path.join(skin_dir, "menu_%s_hover.png" % key)
        try:
            img = tk.PhotoImage(file=os.path.join(skin_dir, f))
            out[key] = (img, tk.PhotoImage(file=hover) if os.path.exists(hover) else img)
        except tk.TclError:
            continue
    return out


def _tint_color(r, g, b, fill, line):
    """蓝色泡泡上的一个像素 -> 换成 fill / line 配色。不是蓝色系的（白色图案、高光、黑、红…）原样返回。"""
    if b < 60 or b < r + 25:
        return r, g, b
    wt = min(1.0, r / 255)                             # 蓝色系里 R 越高，混进去的白越多
    base_b = (b - wt * 255) / (1 - wt) if wt < 0.98 else b
    t = max(0.0, min(1.0, (base_b / 253 - 0.5) / 0.5))  # 描边 B≈128，填充 B≈253
    return tuple(max(0, min(255, round(wt * 255 + (1 - wt) * (line[k] + (fill[k] - line[k]) * t)))) for k in range(3))


class TintedIcons(dict):
    """图标库，放进来的图标自动把蓝色泡泡换成皮肤的配色（皮肤目录的 skin.json 里写 icon_fill / icon_line）。

    扩展直接往 menu.icons 里写的也会换。换好的图存在 cache_dir（按原图文件的路径、修改时间、大小算名字），下次启动直接读。
    """

    def __init__(self, fill, line, cache_dir):
        super().__init__()
        hexrgb = lambda h: tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))  # noqa: E731
        self.fill, self.line, self.cache_dir = hexrgb(fill), hexrgb(line), cache_dir
        os.makedirs(cache_dir, exist_ok=True)

    def __setitem__(self, key, pair):
        done = {}
        for img in pair:                               # 普通图和悬停图是同一张时只换一次
            if id(img) not in done:
                done[id(img)] = self._tint(img)
        super().__setitem__(key, tuple(done[id(img)] for img in pair))

    @staticmethod
    def _rows(img):
        """一次拿到所有像素：每行一个颜色列表。"""
        rows = img.tk.call(img.name, "data")
        return [r.split() if isinstance(r, str) else list(r) for r in (rows if isinstance(rows, tuple) else img.tk.splitlist(rows))]

    def _tint(self, img):
        import hashlib
        rows = None
        src = img.cget("file")                         # 从文件读的图：按路径 + 修改时间 + 大小当缓存键，不用读像素（读像素慢）
        if src and os.path.exists(src):
            st = os.stat(src)
            ident = "%s|%s|%s" % (os.path.abspath(src), st.st_mtime_ns, st.st_size)
        else:
            rows = self._rows(img)
            ident = str(rows)
        key = hashlib.md5(("%s%s%s" % (self.fill, self.line, ident)).encode("utf-8")).hexdigest()
        path = os.path.join(self.cache_dir, key + ".png")
        if os.path.exists(path):
            try:
                return tk.PhotoImage(file=path)
            except tk.TclError:
                pass
        rows = rows or self._rows(img)
        w, h = img.width(), img.height()
        out = tk.PhotoImage(width=w, height=h)
        data = []
        for row in rows:
            line = []
            for c in row:
                r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
                line.append("#%02x%02x%02x" % _tint_color(r, g, b, self.fill, self.line))
            data.append("{" + " ".join(line) + "}")
        out.put(" ".join(data))
        for y in range(h):                             # 透明的地方照原图抠掉
            for x in range(w):
                if img.transparency_get(x, y):
                    out.transparency_set(x, y, True)
        try:
            out.write(path, format="png")
        except tk.TclError:
            pass
        return out


def _off_center(img):
    """图里那个圆的圆心离图片正中差多少 (dx, dy)。

    皮肤里的图标是从一张大图上切下来的，圆不一定在正中（差个五六像素很常见），
    直接按图片中心摆，弧线上的间距就忽大忽小、看着像挤在一起。
    圆心的横坐标 = 中间那一行不透明部分的中点，纵坐标同理看中间那一列（圆偏得不多，中线一定穿过它）。
    """
    w, h = img.width(), img.height()

    def mid(points):
        hit = [i for i, (x, y) in enumerate(points) if not img.transparency_get(x, y)]
        return (hit[0] + hit[-1]) / 2.0 if hit else None

    cx = mid([(x, h // 2) for x in range(w)])
    cy = mid([(w // 2, y) for y in range(h)])
    return (cx - (w - 1) / 2.0 if cx is not None else 0.0,
            cy - (h - 1) / 2.0 if cy is not None else 0.0)


def _norm(item):
    it = dict(item)
    it.setdefault("tip", it["label"])
    it.setdefault("sub", False)
    return it


def _width(text):
    """按「一个汉字算 2、其他算 1」量文字宽度：泡泡名最多 6（三个字），悬停说明最多 8（四个字）。"""
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in text.replace(" ", ""))


def _dark(it):
    return it["label"] in DARK_LABELS or it.get("back")


class BubbleMenu:
    def __init__(self, root, key, owner=None, log=None, icons=None):
        """owner: 她自己的窗口。点在她身上不算「点到别处」，交给她自己的事件处理。
        icons: load_icons() 的结果；有图标的泡泡画图，没有的用代码画。
        """
        self.log = log or (lambda msg: None)
        self.icons = icons if icons is not None else {}
        self.offsets = {}          # 图片 -> 圆心偏了多少，量一次记住（见 _off_center）
        self.root = root
        self.key = key
        self.owner = owner or root
        self.win = None
        self.canvas = None
        self.stack = []            # 每一层 {"items", "page", "sub"}，最后一个是当前这层
        self.targets = []          # 当前这层每个泡泡的最终位置 [(x, y, item)]
        self.animating = False
        self.clicked_at = 0.0      # 画布最后一次收到点击的时间
        self.phase = None          # 正在播的动画：pop（冒出来）/ fold（缩回去）
        self.anim = 0              # 动画编号：开新动画后，旧动画剩下的帧自己停掉
        self.timer = None
        self.watching = False
        self.was_down = True

    @property
    def is_open(self):
        return self.win is not None

    # ------------------------------------------------------------------ 打开 / 收起
    def open(self, cx, cy, items, side="right"):
        """side: 她在屏幕哪半边（决定往哪边展开）。"""
        self.close()
        self.size = 2 * (R + D + 130)             # 多留一大圈给悬停时的文字标签（透明的，不挡点击）
        self.side = side
        win = overlay_window(self.root, key=self.key)
        win.geometry("%dx%d+%d+%d" % (self.size, self.size,
                                      cx - self.size // 2, cy - self.size // 2))
        c = tk.Canvas(win, width=self.size, height=self.size, bg=self.key, highlightthickness=0)
        c.pack()
        # 点击统一在画布上按泡泡的最终位置判断：冒出来的动画还没播完时，
        # 泡泡还在半路上，按图形判断会点空（以前这一下会被当成「点到别处」直接收起）
        c.bind("<Button-1>", self._canvas_click)
        self.win, self.canvas = win, c
        self.stack = [{"items": [_norm(i) for i in items], "page": 0, "sub": False}]
        self._pop(self._visible())
        self._arm()

    def close(self, reason=""):
        if self.win is not None and reason:
            self.log("菜单收起：%s" % reason)
        if self.timer is not None:
            try:
                self.root.after_cancel(self.timer)
            except tk.TclError:
                pass
            self.timer = None
        if self.win is not None:
            self.win.destroy()
            self.win = self.canvas = None
        self.stack, self.targets = [], []
        self.animating, self.phase = False, None
        self.anim += 1

    # ------------------------------------------------------------------ 层级
    def _enter(self, item):
        """点了子菜单项：这一圈缩回去，下一圈冒出来（第一个是「返回」）。"""
        children = [_norm(i) for i in (item["cb"]() or [])]
        if not children:
            children = [_norm({"label": "空", "tip": "无内容", "cb": None})]
        self.stack.append({"items": children, "page": 0, "sub": True})
        self._refresh()

    def _back(self):
        if len(self.stack) > 1:
            self.stack.pop()
            self._refresh()

    def _turn(self, delta):
        self.stack[-1]["page"] += delta
        self._refresh()

    def _refresh(self):
        """当前这圈缩回去，按 stack 顶上那层（和它的页码）重新冒出来。"""
        self._fold(lambda: self._pop(self._visible()))
        self._arm()

    def _pages(self, level):
        """把这一层的项分页。第一页之后要留一个「上一页」，不是最后一页要留一个「下一页」。"""
        items = level["items"]
        cap = MAX_ITEMS - (1 if level["sub"] else 0)            # 子菜单要留「返回」
        if len(items) <= cap:
            return [items]
        pages, i = [], 0
        while i < len(items):
            room = cap - (1 if pages else 0)
            if len(items) - i <= room:
                pages.append(items[i:])
                break
            room -= 1
            pages.append(items[i:i + room])
            i += room
        return pages

    def _visible(self):
        """当前这层、当前这页实际要画的泡泡（带上返回 / 上一页 / 下一页）。"""
        level = self.stack[-1]
        pages = self._pages(level)
        level["page"] = max(0, min(level["page"], len(pages) - 1))
        p, n = level["page"], len(pages)
        out = []
        if level["sub"]:
            out.append(_norm({"label": "返回", "tip": "上级菜单", "cb": self._back, "nav": True,
                              "back": True}))
        if p > 0:
            out.append(_norm({"label": "上一页", "tip": "%d/%d页" % (p, n),
                              "cb": lambda: self._turn(-1), "nav": True}))
        out += pages[p]
        if p < n - 1:
            out.append(_norm({"label": "下一页", "tip": "%d/%d页" % (p + 2, n),
                              "cb": lambda: self._turn(1), "nav": True}))
        return out

    # ------------------------------------------------------------------ 动画
    def _layout(self, items):
        o = self.size / 2
        center = 135 if self.side == "right" else 45            # 左上 / 右上
        n = len(items)
        # 少的时候别摊太开：按 8 个时的间距排，整体还是以左上 / 右上为中心
        step = SPAN / (MAX_ITEMS - 1)
        span = step * (n - 1)
        start = center + span / 2
        out = []
        for i, it in enumerate(items):
            if _width(it["label"]) > 6:
                self.log("泡泡名太长：%s（提示：%s）" % (it["label"], it["tip"]))
            if _width(it["tip"]) > 8:
                self.log("泡泡说明太长：%s（%s）" % (it["tip"], it["label"]))
            a = math.radians(start - i * step)
            out.append((o + R * math.cos(a), o - R * math.sin(a), it))
        return out

    def _pop(self, items):
        """从她身上一个接一个冒出来。"""
        c, o = self.canvas, self.size / 2
        if c is None:
            return
        self.targets = self._layout(items)
        self.animating, self.phase = True, "pop"
        self.anim += 1
        me = self.anim
        n = len(self.targets)

        def frame(k):
            if self.canvas is not c or self.anim != me:
                return
            c.delete("all")
            for i, (tx, ty, it) in enumerate(self.targets):
                p = min(max((k - i * 0.6) / POP_FRAMES, 0), 1)
                if p <= 0:
                    continue
                e = 1 - (1 - p) ** 3                             # 先快后慢
                self._bubble(c, i, o + (tx - o) * e, o + (ty - o) * e,
                             D * (0.4 + 0.6 * e), it, final=(p >= 1))
            if k < POP_FRAMES + n * 0.6:
                c.after(16, frame, k + 1)
            else:
                self.animating, self.phase = False, None

        frame(1)

    def _fold(self, then):
        """当前这圈缩回她身上，缩完调 then()。"""
        c, o = self.canvas, self.size / 2
        if c is None:
            return
        old = self.targets
        self.animating, self.phase = True, "fold"
        self.anim += 1
        me = self.anim

        def frame(k):
            if self.canvas is not c or self.anim != me:
                return
            c.delete("all")
            e = 1 - k / FOLD_FRAMES
            if e > 0:
                for i, (tx, ty, it) in enumerate(old):
                    self._bubble(c, i, o + (tx - o) * e, o + (ty - o) * e,
                                 D * (0.4 + 0.6 * e), it, final=False)
                c.after(16, frame, k + 1)
            else:
                then()

        frame(1)

    # ------------------------------------------------------------------ 画一个泡泡
    def _bubble(self, c, i, x, y, d, it, final):
        tag = "b%d" % i
        label = it["label"]
        icon = self._icon(it)
        if icon:
            # 图标泡泡：Tk 缩放不了图片，飞的路上就是图本身。按圆心摆，不按图片中心
            dx, dy = self._offset(icon[0])
            c.create_image(x - dx, y - dy, image=icon[0], tags=tag)
        else:
            fill = DISABLED if it.get("cb") is None else DANGER if _dark(it) else BUBBLE
            r = d / 2
            c.create_oval(x - r, y - r, x + r, y + r, fill=fill, outline=BUBBLE_EDGE,
                          width=2, tags=tag)
            c.create_oval(x - r * 0.62, y - r * 0.68, x - r * 0.18, y - r * 0.3,
                          fill=SHINE, outline="", tags=tag)
            if d > D * 0.8:
                text = label
                size = 9
                if len(text) > 3 and text.isascii():             # 时间、数字：小一号放一行
                    size = 8
                elif len(text) > 3:                              # 中文放不下：折成两行
                    text = text[:3] + "\n" + text[3:6]
                c.create_text(x, y + 2, text=text, fill=TEXT, font=(FONT, size, "bold"),
                              justify="center", tags=tag)
        if final and it.get("cb") is not None:
            self._hover(c, tag, it, x, y)

    def _hover(self, c, tag, it, x, y):
        """悬停：变大变亮，外侧（背对她的方向）出一个深色标签写完整说明。"""
        icon = self._icon(it)
        o = self.size / 2
        items = c.find_withtag(tag)
        img = items[0]

        def enter(e):
            if self.animating:
                return
            if icon:
                dx, dy = self._offset(icon[1])           # 悬停的大图，圆心偏得又不一样
                c.itemconfigure(img, image=icon[1])
                c.coords(img, x - dx, y - dy)
            else:
                c.itemconfigure(items[0], fill=DANGER_HOVER if _dark(it) else BUBBLE_HOVER)
                c.scale(tag, x, y, 1.12, 1.12)
            c.configure(cursor="hand2")
            dx, dy = x - o, y - o
            n = math.hypot(dx, dy) or 1
            t = c.create_text(0, 0, text=it["tip"], fill=TEXT, font=(FONT, 9), tags="cap")
            x0, y0, x1, y1 = c.bbox(t)
            # 标签沿径向往外放，长的标签多推一点，免得压到泡泡上
            dist = D / 2 + 14 + abs(dx / n) * (x1 - x0) / 2 + abs(dy / n) * (y1 - y0) / 2
            c.move(t, x + dx / n * dist, y + dy / n * dist)
            x0, y0, x1, y1 = c.bbox(t)
            # 她贴着屏幕边时，外侧的标签会伸出屏幕：往回挪到屏幕里
            wx, wy = self.win.winfo_rootx(), self.win.winfo_rooty()
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            shift_x = min(0, sw - 12 - (wx + x1)) or max(0, 12 - (wx + x0))
            shift_y = min(0, sh - 12 - (wy + y1)) or max(0, 12 - (wy + y0))
            if shift_x or shift_y:
                c.move(t, shift_x, shift_y)
                x0, y0, x1, y1 = c.bbox(t)
            c.create_rectangle(x0 - 8, y0 - 3, x1 + 8, y1 + 3, fill=BG, outline=BUBBLE_EDGE,
                               tags="cap")
            c.tag_raise(t)

        def leave(e):
            if icon:
                dx, dy = self._offset(icon[0])
                c.itemconfigure(img, image=icon[0])
                c.coords(img, x - dx, y - dy)
            elif c.coords(items[0]):
                c.itemconfigure(items[0], fill=DANGER if _dark(it) else BUBBLE)
                c.scale(tag, x, y, 1 / 1.12, 1 / 1.12)
            c.configure(cursor="")
            c.delete("cap")

        c.tag_bind(tag, "<Enter>", enter)
        c.tag_bind(tag, "<Leave>", leave)

    def _icon(self, it):
        return self.icons.get(it.get("icon") or ICON_KEYS.get(it["label"], ""))

    def _offset(self, img):
        key = str(img)
        if key not in self.offsets:
            try:
                self.offsets[key] = _off_center(img)
            except tk.TclError:
                self.offsets[key] = (0.0, 0.0)
        return self.offsets[key]

    def _target_at(self, lx, ly):
        """画布坐标 (lx, ly) 落在哪个泡泡的最终位置上（比泡泡大一圈，好点）。"""
        for tx, ty, it in self.targets:
            if math.hypot(lx - tx, ly - ty) <= D / 2 + 6:
                return it
        return None

    def _canvas_click(self, e):
        self.clicked_at = time.time()
        it = self._target_at(e.x, e.y)
        if it is not None and it.get("cb") is not None:
            self._click(it)

    def _missed_click(self, it, t):
        if self.win is not None and self.clicked_at < t - 0.3 and it in [p[2] for p in self.targets]:
            self.log("菜单：点击从透明处漏了，补上「%s」" % it["label"])
            self._click(it)

    def _click(self, it):
        if self.phase == "fold":                  # 正在换一圈：这一下不算
            return
        if it.get("sub"):
            self._enter(it)
        elif it.get("nav"):                       # 返回 / 翻页：菜单不收起
            it["cb"]()
        else:
            # 先收起再执行：「退出」会把整个窗口销毁，收起放在后面就会去碰已经没了的窗口
            self.close()
            self.root.after(10, it["cb"])

    # ------------------------------------------------------------------ 点到别处
    def _arm(self):
        """点到别处就收、一段时间没碰也收（每进一层重新计时）。"""
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.timer = self.root.after(AUTO_CLOSE_MS, lambda: self.close("超时"))
        if not self.watching:
            self.watching = True
            self.was_down = True          # 打开菜单的那一下右键还按着，不算
            self.root.after(50, self._watch)

    def _watch(self):
        if self.win is None:
            self.watching = False
            return
        down = winapi.mouse_down()
        if down and not self.was_down:                 # 刚按下去的那一刻
            x, y = self.root.winfo_pointerxy()
            it = self._target_at(x - self.win.winfo_rootx(), y - self.win.winfo_rooty())
            if it is not None and it.get("cb") is not None:
                # 点在泡泡上，但窗口的透明色会让点击穿透：图标里透明的像素点下去，
                # 画布收不到。过一会儿看画布收到没有，没收到就替它点
                t = time.time()
                self.root.after(150, lambda: self._missed_click(it, t))
            if not (self._on_bubble(x, y) or self._inside(self.owner, x, y)):
                self.close("点到别处 (%d,%d) %s" % (x, y, self._where(x, y)))
                self.watching = False
                return
        self.was_down = down
        self.root.after(50, self._watch)

    @staticmethod
    def _inside(w, x, y):
        try:
            return (w.winfo_rootx() <= x < w.winfo_rootx() + w.winfo_width()
                    and w.winfo_rooty() <= y < w.winfo_rooty() + w.winfo_height())
        except tk.TclError:
            return False

    def _on_bubble(self, x, y):
        """指针下面是不是一个泡泡（泡泡之间的透明空隙不算）。"""
        if self.win is None or not self._inside(self.win, x, y):
            return False
        lx, ly = x - self.win.winfo_rootx(), y - self.win.winfo_rooty()
        return bool(self.canvas.find_overlapping(lx, ly, lx, ly)) or self._target_at(lx, ly) is not None

    def _where(self, x, y):
        """日志用：点的位置在菜单里的哪、离最近的泡泡多远（排查「点了泡泡却收起」）。"""
        try:
            lx, ly = x - self.win.winfo_rootx(), y - self.win.winfo_rooty()
            d = min((math.hypot(lx - tx, ly - ty) for tx, ty, _ in self.targets), default=-1)
            return "画布内 (%d,%d)，离最近的泡泡 %d，%s" % (lx, ly, d, self.phase or "静止")
        except tk.TclError:
            return ""
