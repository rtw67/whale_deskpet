# -*- coding: utf-8 -*-
"""抓住她：和追鼠标反过来 —— 鼠标靠近她就跑，贴得太近会一个翻滚（或者小跳）闪开，
时间到之前点到她 = 你赢。被逼到墙角会沿着墙溜，实在没路了就从你旁边闪过去。

开始前先倒数几秒（chase_ready，和追鼠标共用）。
配置（play 段）：flee_seconds 一局多久（默认 30）
"""

import math
import random
import time

from deskpet.play import MOVE_MS, Countdown, move_pet

NAME = "flee"
TITLE = "抓住她"
INVITE = "这次换我跑，你来抓我！30 秒内点到我就算你赢～"
DESC = "抓她"
ICON = "trick"
NEED = ("walk",)

SPEED = 7.0                # 跑开的速度（每 MOVE_MS 几像素，约 175 像素/秒）
SCARE = 230                # 鼠标离她这么近就开始跑
DODGE = 70                 # 再近就闪开
DODGE_DIST = 150           # 一闪多远
DODGE_TIME = 0.3           # 一闪多久（秒）
DODGE_CD = 1.1             # 两次闪开至少隔多久
TAUNT = ["抓不到～", "嘿嘿，这边！", "太慢啦～", "差一点点！"]


class Play:
    def __init__(self, pet, cfg):
        self.pet = pet
        self.duration = float(cfg.get("flee_seconds", 30))
        self.cd = Countdown(pet, cfg.get("chase_ready", 3), first="我数到一就开跑哦～", go="跑啦——来抓我呀！")
        self.phase = "ready"           # ready / run / dodge / win / lose / done
        self.phase_until = 0.0
        self.catches = 0
        self.alive = False
        self.moving = False
        self.dir = 1
        self.dodge = None              # {"from", "to", "t0"}
        self.next_dodge = 0.0
        self.next_taunt = 0.0

    # ------------------------------------------------------------------ 生命周期
    def start(self):
        self.x, self.y = float(self.pet.root.winfo_x()), float(self.pet.root.winfo_y())
        self.alive = True
        self.pet.root.after(MOVE_MS, self._move)

    def stop(self):
        self.alive = False

    def on_click(self):
        if self.phase in ("run", "dodge"):
            self.catches = 3
            self.pet.say("呜哇！被你抓到了…你好厉害！", 3, fun=True)
            self._end("win")

    # ------------------------------------------------------------------ 每帧
    def step(self, now, t):
        p = self.pet
        if self.phase == "ready":
            if self.cd.step(now):
                return ("stretch" if "stretch" in p.skin else "idle", False, 6)
            self.phase, self.end_at = "run", now + self.duration
        if self.phase in ("run", "dodge") and now >= self.end_at:
            p.say("时间到～你没抓到我，嘿嘿！", 3, fun=True)
            self._end("lose")
        if self.phase == "dodge":
            if "roll" in p.skin:
                return ("roll", self.dir < 0, 1)
            return ("hop" if "hop" in p.skin else "walk", self.dir < 0, ("frame", 1))
        if self.phase == "run":
            if self.moving:
                return ("walk", self.dir < 0, 2)
            return ("look", self._toward(), 7)
        if self.phase in ("win", "lose"):
            if now < self.phase_until:
                if self.phase == "win":
                    return ("dizzy" if "dizzy" in p.skin else "oops" if "oops" in p.skin else "idle", False, 4)
                return ("happy", False, 4)
            self.phase = "done"
            p.log("抓住她：%s" % ("你抓到了" if self.catches else "没抓到"))
        return None

    # ------------------------------------------------------------------ 内部
    def _toward(self):
        px, _ = self.pet.root.winfo_pointerxy()
        return px < self.x + self.pet.cw / 2

    def _end(self, how):
        self.alive = False
        self.dodge = None
        move_pet(self.pet, self.x, self.y)
        self.phase, self.phase_until = how, time.time() + 2.5

    def _move(self):
        if not self.alive:
            return
        if self.phase in ("run", "dodge"):
            self._tick(time.time())
        self.pet.root.after(MOVE_MS, self._move)

    def _tick(self, now):
        p = self.pet
        if self.dodge:                                   # 正在闪：按时间插值
            d = self.dodge
            k = min((now - d["t0"]) / DODGE_TIME, 1.0)
            e = 1 - (1 - k) ** 2
            self.x = d["from"][0] + (d["to"][0] - d["from"][0]) * e
            self.y = d["from"][1] + (d["to"][1] - d["from"][1]) * e
            self.x, self.y = move_pet(p, self.x, self.y)
            if k >= 1:
                self.dodge = None
                self.phase = "run"
            return
        px, py = p.root.winfo_pointerxy()
        cx, cy = self.x + p.cw / 2, self.y + p.ch / 2       # 她的中心
        dx, dy = cx - px, cy - py                           # 从鼠标指向她
        dist = math.hypot(dx, dy) or 1.0
        if dist < DODGE and now >= self.next_dodge:
            self._start_dodge(now, dx / dist, dy / dist)
            return
        if dist >= SCARE:
            self.moving = False
            return
        # 越近跑得越快
        speed = SPEED * (1.5 - 0.6 * dist / SCARE)
        ux, uy = dx / dist, dy / dist
        nx, ny = self.x + ux * speed, self.y + uy * speed
        mx, my = move_pet(p, nx, ny)
        if abs(mx - nx) > 0.5 or abs(my - ny) > 0.5:
            # 撞墙了：沿着墙溜。往原来跑的方向的那个分量溜；分量太小就往屏幕中间那边溜
            if abs(mx - nx) > 0.5:                          # 撞左右墙：上下溜
                sy = math.copysign(1, uy) if abs(uy) > 0.2 else (1 if cy < p.sh / 2 else -1)
                nx, ny = mx, self.y + sy * speed
            if abs(my - ny) > 0.5:                          # 撞上下边：左右溜
                sx = math.copysign(1, ux) if abs(ux) > 0.2 else (1 if cx < p.sw / 2 else -1)
                nx, ny = self.x + sx * speed, my
            mx, my = move_pet(p, nx, ny)
        if abs(mx - self.x) > 1:
            self.dir = 1 if mx > self.x else -1
        self.moving = abs(mx - self.x) + abs(my - self.y) > 0.5
        if not self.moving and dist < DODGE * 1.6 and now >= self.next_dodge:
            # 被堵在角落里动不了：从鼠标旁边闪过去
            self._start_dodge(now, -ux, -uy, past=True)
            return
        self.x, self.y = mx, my
        if now >= self.next_taunt and dist < SCARE * 0.6:
            self.next_taunt = now + random.uniform(4, 7)
            p.say(random.choice(TAUNT), 1.5, fun=True)

    def _start_dodge(self, now, ux, uy, past=False):
        """闪开：往跑的方向偏 45~75°（随机左右）一下子跳开。
        往外的路被墙挡住（能挪的不到六成）或者 past=True：从鼠标旁边斜着冲过去，跳到你身后。"""
        p = self.pet

        def target(a, dist):
            tx = min(max(self.x + math.cos(a) * dist, 0), p.sw - p.cw)
            ty = min(max(self.y + math.sin(a) * dist, 0), p.sh - p.ch)
            return tx, ty

        away = math.atan2(uy, ux)
        tx, ty = target(away + random.choice((-1, 1)) * math.radians(random.uniform(45, 75)), DODGE_DIST)
        if past or math.hypot(tx - self.x, ty - self.y) < DODGE_DIST * 0.6:
            # 冲向鼠标那边、偏一点从旁边过去，冲得远一点
            back = math.atan2(-uy, -ux)
            options = [target(back + s * math.radians(25), DODGE_DIST * 2.2) for s in (-1, 1)]
            tx, ty = max(options, key=lambda o: math.hypot(o[0] - self.x, o[1] - self.y))
        self.dir = 1 if tx > self.x else -1
        self.dodge = {"from": (self.x, self.y), "to": (tx, ty), "t0": now}
        self.next_dodge = now + DODGE_CD
        self.phase = "dodge"
