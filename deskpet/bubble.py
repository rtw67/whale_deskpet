# -*- coding: utf-8 -*-
"""说话气泡：蓝色云朵 + 白字，跟着她走。

摆法：优先放在她头顶上方（尾巴朝下指着她）；上面放不下就放左边，再不行放右边，
两种情况都**和她留出一条缝、不压在她身上**。
窗口只在要说的话变了时重建；她挪位置时 layout() 重算位置、重画画布，不重建窗口。
"""

import time

import tkinter as tk
from tkinter import font as tkfont

from deskpet.card import cloud, overlay_window
from deskpet.theme import BUBBLE, BUBBLE_HINT, BUBBLE_TEXT, FONT, KEY

TAIL, GAP = 10, 6          # 气泡尾巴长度、气泡和她之间的空隙
MAX_W = 430                # 气泡最宽多少像素，字再长就折行
PAD = 44                   # 文字左右留白（云朵的鼓包）


def _wrap(f, text, max_px):
    """按像素宽度折行：中文没有空格按字折；英文行优先在空格处断。"""
    out = []
    for para in text.split("\n"):
        cur = ""
        for ch in para:
            if cur and f.measure(cur + ch) > max_px:
                cut = cur.rfind(" ")
                if ch != " " and 0 < cut and f.measure(cur[:cut]) > max_px * 0.5:
                    out.append(cur[:cut])
                    cur = cur[cut + 1:] + ch
                else:
                    out.append(cur)
                    cur = ch
            else:
                cur += ch
        out.append(cur)
    return out


class SpeechBubble:
    def __init__(self, pet):
        self.pet = pet
        self.win = None
        self.canvas = None
        self.item = None
        self.key = None            # 现在显示的是哪条（变了才重建）
        self.dim = (0, 0)
        self.gap = TAIL
        self.urgent = self.closable = False
        self._at = None            # 上次画在哪、什么时候画的：没挪就不重画
        self._drawn = 0.0

    def update(self, it):
        """每个 tick 调：it 是现在该显示的那条（None = 不显示）。和上次不一样才重建。"""
        key = ((it.get("sign") and id(it["sign"])) or id(it), it["text"]) if it else None
        if key != self.key:
            self.key = key
            self.show(it)

    def show(self, it):
        if self.win is not None:
            self.win.destroy()
            self.win = None
        self.item = None
        if it is None:
            return
        text = it["text"]
        self.urgent = it["kind"] == "sign"
        self.closable = not self.urgent and not it.get("on_yes")
        f = tkfont.Font(font=self._font())
        extra = 16 if self.closable else 0
        lines = text.split("\n") or [""]
        if max(f.measure(ln) for ln in lines) > MAX_W - PAD - extra:
            lines = _wrap(f, text, MAX_W - PAD - extra)       # 一行放不下：折行，不然字伸出云朵
        self.shown = "\n".join(lines)
        tw = max(f.measure(ln) for ln in lines)
        th = f.metrics("linespace") * len(lines)
        bw = int(min(max(tw + PAD + extra, 120), MAX_W))
        bh = int(th + 26)
        # 尾巴长度跟着这一侧算：朝上的尾巴会伸进「她头顶以上」那段空间，得让出来，
        # 不然算「上面放得下吗」会算错，气泡贴到她的脚边
        self.gap = max(TAIL, int(self.pet.head_y - bh - GAP))
        self.item, self.dim = it, (bw, bh)
        self.win = overlay_window(self.pet.root, key=KEY)
        self.canvas = tk.Canvas(self.win, width=bw, height=bh + self.gap + GAP, bg=KEY,
                                highlightthickness=0)
        self.canvas.pack()
        if self.pet.dnd.full:
            self.win.withdraw()
        self._at = None            # 新窗口一定要画：上一个气泡在同一个位置时也不能跳过
        self.layout()

    def hide(self, hidden):
        """有程序全屏时连气泡一起藏。"""
        if self.win is not None:
            if hidden:
                self.win.withdraw()
            else:
                self.win.deiconify()

    def _font(self):
        return (FONT, 9, "bold") if self.urgent else (FONT, 9)

    def layout(self):
        """按她当前位置算气泡在哪、尾巴朝哪，然后重画。"""
        p, it = self.pet, self.item
        if self.win is None or it is None:
            return
        bw, bh = self.dim
        px, py, pw = p.root.winfo_x(), p.root.winfo_y(), p.cw
        # 她的头和脸在哪（不是窗口/脚）：气泡要贴着这里
        face_top = py + p.head_top + 18
        face_mid = py + p.head_top + p.base_h * 0.45
        gap = self.gap
        above_y = face_top - bh - GAP - gap
        left_x = px - bw - GAP - TAIL
        right_x = px + pw + GAP + TAIL
        mid_y = min(max(face_mid - bh / 2, 4), p.sh - bh - 4)
        if above_y >= 0:                            # 头顶放得下：放头顶正中
            side, bx, by = "above", min(max(px + pw // 2 - bw // 2, 4), p.sw - bw - 4), above_y
        elif left_x >= 0:                           # 放不下就往左，气泡和她头齐平
            side, bx, by = "left", left_x, mid_y
        elif right_x + bw <= p.sw:
            side, bx, by = "right", right_x, mid_y
        else:                                       # 屏幕太挤，只好压一点
            side, bx, by = "left", max(p.sw - bw - 4, 4), mid_y

        # 重画会把文字控件重建一遍；走的时候每秒调 25 次，只有位置真的变了才重画
        now = time.time()
        if self._at == (bx, by) and now - self._drawn < 2.0:
            return
        self._at, self._drawn = (bx, by), now
        if side == "above":
            tipx = min(max(px + pw * 0.45 - bx, 30), bw - 30)       # 尾巴落在她头顶
            tail = (tipx, bh - 6, tipx, bh + GAP + gap, 8)
        elif side == "left":                        # 尾巴指向她的脸
            tipy = min(max(face_mid - by, 20), bh - 20)
            tail = (bw - 6, tipy, bw + TAIL - 1, tipy, 7)
        else:
            tipy = min(max(face_mid - by, 20), bh - 20)
            tail = (6, tipy, 1, tipy, 7)

        c = self.canvas
        c.delete("all")
        cloud(c, 4, 4, bw - 4, bh - 4, tail=tail)
        lbl = tk.Label(c, text=getattr(self, "shown", it["text"]), bg=BUBBLE, fg=BUBBLE_TEXT, font=self._font(),
                       justify="left", anchor="w", cursor="hand2")
        c.create_window(20, bh / 2, window=lbl, anchor="w")
        lbl.bind("<Button-1>", lambda e, it=it: p.activate(it))
        if self.closable:
            x = tk.Label(c, text="×", bg=BUBBLE, fg=BUBBLE_HINT, font=(FONT, 11), cursor="hand2")
            c.create_window(bw - 14, 16, window=x, anchor="e")
            x.bind("<Button-1>", lambda e, it=it: p.dismiss(it))
        self.win.geometry("%dx%d+%d+%d" % (bw, bh + gap + GAP, bx, by))
