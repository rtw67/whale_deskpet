# -*- coding: utf-8 -*-
"""颠球：她头顶上方掉下来一个沙滩球，你点球把它往上颠，别让它掉到她脚下的地面以下。
她在旁边盯着球、帮你数数，颠到 10、20、30 个会喊加油。球越颠越快（重力慢慢变大）。
球是一个单独的小透明窗口：皮肤里有 prop_ball.png 就用它，没有就用代码画。
配置（play 段）：ball_seconds 最长玩多久（默认 90）
"""

import os
import random
import time

import tkinter as tk

from deskpet import sprite
from deskpet.play import MOVE_MS

NAME = "ball"
TITLE = "颠球"
INVITE = "陪我颠球吧！点球把它颠起来，别让它掉地上～"
DESC = "颠球"
ICON = "keepup"
NEED = ()

KEY = "#ff00fd"
R = 18                     # 球半径
G = (0.25, 0.6)            # 重力：开始 ~ 颠到 30 个以后（每 MOVE_MS 速度加多少）
KICK = (11.0, 14.0)        # 颠一下往上的速度
CHEER = {1: "好！", 5: "5 个！", 10: "10 个！好厉害～", 20: "20 个！！", 30: "30 个！你是专业的吧！",
         50: "50 个……我都看呆了"}


class Play:
    def __init__(self, pet, cfg):
        self.pet = pet
        self.duration = float(cfg.get("ball_seconds", 90))
        self.phase = "play"            # play / end / done
        self.phase_until = 0.0
        self.hits = 0
        self.alive = False
        self.win = None
        self.happy_until = 0.0

    @property
    def catches(self):
        return min(self.hits // 5, 3)

    # ------------------------------------------------------------------ 生命周期
    def start(self):
        p = self.pet
        self.floor = p.root.winfo_y() + p.ch                 # 她脚下：球掉到这以下就算输
        self.x = p.root.winfo_x() + p.cw / 2
        self.y = max(p.root.winfo_y() - 260, R + 10)
        self.vx, self.vy = random.uniform(-1, 1), 0.0
        w = tk.Toplevel(p.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg=KEY)
        w.wm_attributes("-transparentcolor", KEY)
        c = tk.Canvas(w, width=2 * R + 4, height=2 * R + 4, bg=KEY, highlightthickness=0, cursor="hand2")
        c.pack()
        path = os.path.join(sprite.SKIN_DIR, "prop_ball.png")       # 皮肤里有沙滩球图就用
        self.img = None
        if os.path.exists(path):
            try:
                self.img = tk.PhotoImage(file=path)
            except tk.TclError:
                pass
        if self.img is not None:
            c.create_image(R + 2, R + 2, image=self.img)
        else:
            # 没有图：白底，红蓝黄三瓣，深色描边
            box = (2, 2, 2 * R + 2, 2 * R + 2)
            c.create_oval(*box, fill="#ffffff", outline="")
            for start, color in ((90, "#e53935"), (210, "#1e88e5"), (330, "#fdd835")):
                c.create_arc(*box, start=start, extent=60, fill=color, outline="")
            c.create_oval(*box, outline="#37474f", width=2)
            c.create_oval(R - 3, R - 3, R + 7, R + 7, fill="#ffffff", outline="#cfd8dc")
        c.bind("<Button-1>", self._kick)
        self.win = w
        self._place()
        self.end_at = time.time() + self.duration
        self.alive = True
        p.say("颠球开始！点球把它颠起来～", 2.5, fun=True)
        p.root.after(MOVE_MS, self._move)

    def stop(self):
        self.alive = False
        if self.win is not None:
            self.win.destroy()
            self.win = None

    # ------------------------------------------------------------------ 每帧
    def step(self, now, t):
        p = self.pet
        if self.phase == "play":
            if now >= self.end_at:
                self._end(now, "好啦，颠了 %d 个，休息一下！" % self.hits)
            elif now < self.happy_until:
                return ("happy", False, 4)
            else:
                return ("look", self.x < p.root.winfo_x() + p.cw / 2, 7)    # 盯着球
        if self.phase == "end":
            if now < self.phase_until:
                good = self.hits >= 10
                return ("happy" if good else "oops" if "oops" in p.skin else "idle", False, 4)
            self.phase = "done"
            p.log("颠球：%d 个" % self.hits)
        return None

    # ------------------------------------------------------------------ 内部
    def _kick(self, e):
        """点到球：往上颠，点在球的左边就往右偏一点，反之往左。"""
        if not self.alive or self.phase != "play":
            return
        self.hits += 1
        self.vy = -random.uniform(*KICK)
        self.vx = (R + 2 - e.x) * 0.25 + random.uniform(-1.5, 1.5)
        self.happy_until = time.time() + 0.4
        if self.hits in CHEER:
            self.pet.say(CHEER[self.hits], 1.5, fun=True)

    def _move(self):
        if not self.alive:
            return
        p = self.pet
        k = min(self.hits / 30.0, 1.0)
        self.vy += G[0] + (G[1] - G[0]) * k
        self.x += self.vx
        self.y += self.vy
        if self.x < R:                                   # 左右撞墙弹回来
            self.x, self.vx = R, abs(self.vx) * 0.8
        elif self.x > p.sw - R:
            self.x, self.vx = p.sw - R, -abs(self.vx) * 0.8
        if self.y < R:                                   # 撞到屏幕顶
            self.y, self.vy = R, abs(self.vy) * 0.4
        if self.y + R > self.floor:
            self.y = self.floor - R
            self._place()
            self._end(time.time(), "掉啦～一共颠了 %d 个！" % self.hits if self.hits else "啊，掉了……再来一次嘛～")
            return
        self._place()
        p.root.after(MOVE_MS, self._move)

    def _place(self):
        if self.win is not None:
            self.win.geometry("+%d+%d" % (int(self.x - R - 2), int(self.y - R - 2)))

    def _end(self, now, text):
        self.alive = False
        self.pet.say(text, 3, fun=True)
        self.phase, self.phase_until = "end", now + 3
        # 球在地上停一会儿再收
        self.pet.root.after(1500, self.stop)
