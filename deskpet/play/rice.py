# -*- coding: utf-8 -*-
"""接白饭：屏幕上方往下掉东西，你左右挪鼠标，她跟着跑过去用头顶接：

    白饭  +1        小鱼  +3（少见）        辣椒  吓一跳、晕一下动不了，-1

掉落的东西画在一层盖满屏幕的透明窗口上（抠色透明：透明的地方点击直接穿透，不挡你干活）。
白饭、小鱼用皮肤里的菜单图标（menu_feed / menu_fish）缩一半，辣椒用皮肤里的 prop_chili.png，没有就用代码画。
越往后掉得越快、越密。开始前先倒数（chase_ready）。
配置（play 段）：rice_seconds 一局多久（默认 40）
"""

import os
import random
import time

import tkinter as tk

from deskpet import sprite
from deskpet.play import MOVE_MS, Countdown, move_pet

NAME = "rice"
TITLE = "接白饭"
INVITE = "天上要掉白饭啦！挪鼠标指挥我去接好不好？"
DESC = "接白饭"
ICON = "rice"
NEED = ("walk", "eat")

KEY = "#ff00fe"            # 透明层的抠色（和她窗口的不一样也没关系）
RUN = 16                   # 她跑的速度（每 MOVE_MS 几像素，约 400 像素/秒）
FALL = (4.0, 8.0)          # 掉落速度：开始 ~ 结束（每 MOVE_MS 几像素）
GAP = (1.3, 0.7)           # 多久掉一个：开始 ~ 结束（秒）
SPREAD = 600               # 只掉在她左右这么远以内（满屏乱掉的话一大半根本赶不到）
KINDS = (("rice", 7), ("fish", 1), ("chili", 1.6))
SCORE = {"rice": 1, "fish": 3, "chili": -1}
SIZE = 30                  # 掉落物大概多大


class Play:
    def __init__(self, pet, cfg):
        self.pet = pet
        self.duration = float(cfg.get("rice_seconds", 40))
        self.cd = Countdown(pet, cfg.get("chase_ready", 3), first="我数到一就开始掉白饭～", go="开饭啦！")
        self.phase = "ready"           # ready / play / end / done
        self.phase_until = 0.0
        self.score = 0
        self.got = {"rice": 0, "fish": 0, "chili": 0}
        self.items = []                # [{"kind", "x", "y", "vy", "id"}]
        self.n = 0                     # 掉落物编号（画布上的 tag）
        self.alive = False
        self.layer = None
        self.dir = 1
        self.moving = False
        self.eat_until = 0.0
        self.dizzy_until = 0.0
        self.next_drop = 0.0

    @property
    def catches(self):
        return min(self.score // 5, 3)

    # ------------------------------------------------------------------ 生命周期
    def start(self):
        p = self.pet
        self.x, self.y = float(p.root.winfo_x()), float(p.root.winfo_y())
        layer = tk.Toplevel(p.root)
        layer.overrideredirect(True)
        layer.attributes("-topmost", True)
        layer.configure(bg=KEY)
        layer.wm_attributes("-transparentcolor", KEY)
        layer.geometry("%dx%d+0+0" % (p.sw, p.sh))
        self.canvas = tk.Canvas(layer, width=p.sw, height=p.sh, bg=KEY, highlightthickness=0)
        self.canvas.pack()
        self.layer = layer
        p.root.lift()                                       # 她在掉落层上面
        icons = getattr(p.menu, "icons", {}) or {}
        self.img = {k: icons[k][0].subsample(2, 2) for k in ("feed", "fish") if k in icons}
        chili = os.path.join(sprite.SKIN_DIR, "prop_chili.png")     # 皮肤里有辣椒图就用
        if os.path.exists(chili):
            try:
                self.img["chili"] = tk.PhotoImage(file=chili)
            except tk.TclError:
                pass
        self.alive = True
        p.root.after(MOVE_MS, self._move)

    def stop(self):
        self.alive = False
        if self.layer is not None:
            self.layer.destroy()
            self.layer = None

    # ------------------------------------------------------------------ 每帧
    def step(self, now, t):
        p = self.pet
        if self.phase == "ready":
            if self.cd.step(now):
                return ("stretch" if "stretch" in p.skin else "idle", False, 6)
            self.phase, self.end_at = "play", now + self.duration
            self.next_drop = now
        if self.phase == "play" and now >= self.end_at and not self.items:
            self._finish(now)
        if self.phase == "play":
            if now < self.dizzy_until:
                return ("dizzy" if "dizzy" in p.skin else "oops", False, 4)
            if now < self.eat_until:
                return ("eat", self.dir < 0, 3)
            if self.moving:
                return ("walk", self.dir < 0, 2)
            return ("look", False, 7)
        if self.phase == "end":
            if now < self.phase_until:
                return ("happy" if self.score >= 10 else "sit" if "sit" in p.skin else "idle", False, 5)
            self.phase = "done"
        return None

    # ------------------------------------------------------------------ 内部
    def _finish(self, now):
        g = self.got
        text = "吃饱啦！一共 %d 分～" % self.score if self.score >= 10 else "一共 %d 分…还没吃饱呢" % self.score
        if g["fish"]:
            text += "\n（白饭 %d 碗、小鱼 %d 条）" % (g["rice"], g["fish"])
        self.pet.say(text, 3.5, fun=True)
        self.pet.log("接白饭：%d 分（白饭 %d、小鱼 %d、辣椒 %d）" % (self.score, g["rice"], g["fish"], g["chili"]))
        self.alive = False
        self.stop()
        self.phase, self.phase_until = "end", now + 3.5

    def _move(self):
        if not self.alive:
            return
        now = time.time()
        if self.phase == "play":
            self._run(now)
            self._fall(now)
        self.pet.root.after(MOVE_MS, self._move)

    def _run(self, now):
        """她跟着鼠标的左右位置跑（晕着的时候不动）。"""
        p = self.pet
        if now < self.dizzy_until:
            self.moving = False
            return
        px, _ = p.root.winfo_pointerxy()
        dx = px - (self.x + p.cw / 2)
        if abs(dx) < 4:
            self.moving = False
            return
        step = max(-RUN, min(RUN, dx))
        self.dir = 1 if step > 0 else -1
        self.x, self.y = move_pet(p, self.x + step, self.y)
        self.moving = True

    def _fall(self, now):
        p, c = self.pet, self.canvas
        k = min(max(1 - (self.end_at - now) / self.duration, 0), 1)     # 进行到几成了
        if now >= self.next_drop and now < self.end_at:
            self.next_drop = now + GAP[0] + (GAP[1] - GAP[0]) * k
            self._drop(FALL[0] + (FALL[1] - FALL[0]) * k)
        # 她头顶那一截：接得住的范围
        head_top = self.y + p.head_top
        left, right = self.x + p.cw * 0.2, self.x + p.cw * 0.8
        for it in list(self.items):
            it["y"] += it["vy"]
            c.move(it["id"], 0, it["vy"])
            bottom = it["y"] + SIZE / 2
            if head_top <= bottom <= head_top + 40 and left <= it["x"] <= right:
                self._catch(it, now)
            elif it["y"] > p.sh + SIZE:
                c.delete(it["id"])
                self.items.remove(it)

    def _drop(self, vy):
        p, c = self.pet, self.canvas
        kind = random.choices([k for k, _ in KINDS], [w for _, w in KINDS])[0]
        mid = self.x + p.cw / 2
        x = random.uniform(max(SIZE, mid - SPREAD), min(p.sw - SIZE, mid + SPREAD))
        y = -SIZE
        self.n += 1
        tag = "it%d" % self.n
        img = self.img.get("feed" if kind == "rice" else kind)
        if img is not None:
            c.create_image(x, y, image=img, tags=tag)
        elif kind == "rice":                            # 一碗白饭：白色的饭 + 蓝碗
            c.create_oval(x - 13, y - 12, x + 13, y + 4, fill="#ffffff", outline="#d0d8e0", tags=tag)
            c.create_arc(x - 15, y - 10, x + 15, y + 14, start=180, extent=180, fill="#2f7fd6",
                         outline="#1d4f8a", tags=tag)
        elif kind == "fish":
            c.create_oval(x - 13, y - 6, x + 7, y + 6, fill="#7fc4ff", outline="#2f5f8a", tags=tag)
            c.create_polygon(x + 5, y, x + 14, y - 7, x + 14, y + 7, fill="#7fc4ff", outline="#2f5f8a", tags=tag)
        elif kind == "chili":                           # 没有辣椒图：红色弯弯的一根 + 绿把
            c.create_polygon(x - 4, y - 10, x + 5, y - 9, x + 7, y + 2, x + 2, y + 13, x - 1, y + 4,
                             fill="#e53935", outline="#8e1b18", smooth=True, tags=tag)
            c.create_line(x, y - 10, x + 3, y - 16, fill="#43a047", width=3, tags=tag)
        self.items.append({"kind": kind, "x": x, "y": y, "vy": vy * random.uniform(0.85, 1.15), "id": tag})

    def _catch(self, it, now):
        p = self.pet
        self.canvas.delete(it["id"])
        self.items.remove(it)
        kind = it["kind"]
        self.got[kind] += 1
        self.score = max(self.score + SCORE[kind], 0)
        if kind == "chili":
            self.dizzy_until = now + 1.2
            p.say(random.choice(["辣辣辣！", "呜哇好辣！", "谁放的辣椒！"]), 1.3, fun=True)
        else:
            self.eat_until = now + 0.5
            if kind == "fish":
                p.say("小鱼！+3", 1.2, fun=True)
            elif self.got["rice"] in (5, 15, 30):
                p.say({5: "好吃～", 15: "还要还要！", 30: "吃不下啦…才怪！"}[self.got["rice"]], 1.5, fun=True)
