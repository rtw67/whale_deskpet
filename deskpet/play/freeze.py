# -*- coding: utf-8 -*-
"""一二三木头人：她先跑到离你鼠标远远的地方，背过身去数「一、二、三……」，
这时候你把鼠标往她那边挪；她喊「木头人！」回头盯着的时候，鼠标一动就输。
在时间到之前点到她 = 你赢。

她有时候会假装回头吓你一下（那一下不算）。回头后给你一小会儿反应（GRACE 秒）停住手。
她背过身时鼠标挪得太快（甩过去）会被她「听到」，马上回头 —— 得慢慢挪，一般要两三轮才摸得到。
配置（play 段）：freeze_seconds 一局最多多久（默认 60）
"""

import math
import random
import time

from deskpet.play import MOVE_MS, move_pet

NAME = "freeze"
TITLE = "木头人"
INVITE = "来玩一二三木头人吧！我数数的时候你偷偷靠近，我回头的时候不许动哦～"
DESC = "木头人"
ICON = "freeze"
NEED = ("look",)

STILL = 8                  # 她盯着的时候，鼠标挪动超过这么多像素就算动了
GRACE = 0.35               # 回头后给你多久停手（秒）
COUNT = (1.3, 3.5)         # 背过身数数多久
WATCH = (1.4, 2.6)         # 回头盯着多久
FAKE = 0.25                # 数到一半假装回头的概率
LOUD = 1100                # 她背过身时，鼠标快过这个速度（像素/秒）= 动静太大，被她听到马上回头
HEARD = ["嗯？什么声音！", "谁在那！", "我听到了哦——"]
RUN_SPEED = 14             # 开局跑开时每 MOVE_MS 几像素
COUNTING = ["一、二、三……", "一——二——三——", "一二三……", "一、二……"]


class Play:
    def __init__(self, pet, cfg):
        self.pet = pet
        self.duration = float(cfg.get("freeze_seconds", 60))
        self.phase = "run"             # run / rules / count / fake / watch / win / lose / done
        self.phase_until = 0.0
        self.catches = 0
        self.ref = None                # 盯着时：鼠标停在哪
        self.trail = []                # 数数时：最近半秒的鼠标位置 [(时间, (x, y))]，算它挪得多快
        self.faked = False
        self.pose = "back"             # 数数时的姿势：back（背影）/ cover（捂眼）
        self.alive = False

    # ------------------------------------------------------------------ 生命周期
    def start(self):
        p = self.pet
        px, _ = p.root.winfo_pointerxy()
        # 跑到屏幕另一头，离你的鼠标远远的
        self.x, self.y = float(p.root.winfo_x()), float(p.root.winfo_y())
        self.tx = 40 if px > p.sw / 2 else p.sw - p.cw - 40
        self.alive = True
        p.say("先让我跑远一点！", 2, fun=True)
        p.root.after(MOVE_MS, self._run)

    def stop(self):
        self.alive = False

    def on_click(self):
        if self.phase in ("count", "fake", "watch"):
            self.catches = 2
            self.pet.say("呀！被你摸到了……你赢啦！", 3, fun=True)
            self._end("win")

    # ------------------------------------------------------------------ 每帧
    def step(self, now, t):
        p = self.pet
        if self.phase == "run":
            return ("walk", self.tx < self.x, 2)
        if self.phase in ("count", "fake", "watch") and now >= self.end_at:
            p.say("时间到～你没摸到我！", 3, fun=True)
            self._end("lose")
        if self.phase == "rules":
            if now < self.phase_until:
                return ("wave" if "wave" in p.skin else "idle", False, 4)
            self.end_at = now + self.duration
            self._count(now)
        if self.phase == "count":
            # 按最近一小段（≥ 0.3 秒）的平均速度算，单看两帧之间会因为帧间隔抖动冤枉人
            pos = p.root.winfo_pointerxy()
            self.trail = [(at, xy) for at, xy in self.trail if now - at <= 0.5] + [(now, pos)]
            at0, xy0 = self.trail[0]
            if now - at0 >= 0.3:
                speed = math.hypot(pos[0] - xy0[0], pos[1] - xy0[1]) / (now - at0)
                if speed > LOUD:                          # 动静太大：被她听到了，马上回头
                    self.trail = []
                    p.say(random.choice(HEARD), 1.0, fun=True)
                    self._watch(now, heard=True)
                    return ("alarm" if "alarm" in p.skin else "look", self._toward(), 4)
            if now >= self.phase_until:
                if not self.faked and random.random() < FAKE:
                    self.faked = True
                    self.phase, self.phase_until = "fake", now + 0.45
                else:
                    self._watch(now)
            if self.pose in p.skin:                          # 背过身 / 捂着眼睛数
                return (self.pose, False, 8)
            return ("look", not self._toward(), 7)          # 没有背影图：脸朝另一边凑合
        if self.phase == "fake":
            if now >= self.phase_until:
                self.phase, self.phase_until = "count", now + random.uniform(0.6, 1.4)
            return ("look", self._toward(), 7)              # 假装回头，不算
        if self.phase == "watch":
            if now >= self.phase_until:
                self._count(now)
                return (self.pose, False, 8) if self.pose in p.skin else ("look", not self._toward(), 7)
            if now >= self.watch_from:
                pos = p.root.winfo_pointerxy()
                if self.ref is None:
                    self.ref = pos
                elif math.hypot(pos[0] - self.ref[0], pos[1] - self.ref[1]) > STILL:
                    p.say("动了动了！看到你啦～我赢了！", 3, fun=True)
                    self._end("lose")
                    return ("happy", False, 4)
            return ("alarm" if "alarm" in p.skin else "look", self._toward(), 4)
        if self.phase in ("win", "lose"):
            if now < self.phase_until:
                if self.phase == "win":
                    return ("oops" if "oops" in p.skin else "idle", False, 4)
                return ("happy", False, 4)
            self.phase = "done"
            p.log("木头人：%s" % ("你赢了" if self.catches else "她赢了"))
        return None

    # ------------------------------------------------------------------ 内部
    def _toward(self):
        """脸朝向鼠标要不要镜像（图默认朝右）。"""
        px, _ = self.pet.root.winfo_pointerxy()
        return px < self.pet.root.winfo_x() + self.pet.cw / 2

    def _count(self, now):
        self.faked = False
        self.ref = None
        self.trail = []
        self.pose = random.choice(("back", "back", "cover"))    # 多数时候背对你，偶尔捂眼睛
        self.phase, self.phase_until = "count", now + random.uniform(*COUNT)
        self.pet.say(random.choice(COUNTING), self.phase_until - now, fun=True)

    def _watch(self, now, heard=False):
        self.phase, self.phase_until = "watch", now + random.uniform(*WATCH)
        self.watch_from = now + GRACE
        self.ref = None
        if not heard:
            self.pet.say("木头人！", self.phase_until - now, fun=True)

    def _end(self, how):
        self.alive = False
        self.phase, self.phase_until = how, time.time() + 2.5

    def _run(self):
        """开局：跑到屏幕另一头。"""
        if not self.alive or self.phase != "run":
            return
        dx = self.tx - self.x
        if abs(dx) <= RUN_SPEED:
            self.x, self.y = move_pet(self.pet, self.tx, self.y)
            self.pet.say("我数到「木头人」回头的时候，鼠标不许动！\n过来摸我一下就算你赢～", 3.5, fun=True)
            self.phase, self.phase_until = "rules", time.time() + 3.5
            return
        self.x += RUN_SPEED if dx > 0 else -RUN_SPEED
        self.x, self.y = move_pet(self.pet, self.x, self.y)
        self.pet.root.after(MOVE_MS, self._run)
