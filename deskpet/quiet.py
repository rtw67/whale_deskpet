# -*- coding: utf-8 -*-
"""免打扰：手动开（右键「免打扰」），或者有程序全屏时自动开（看视频、投屏、打游戏）。

免打扰的时候她：不冒气泡、不溜达、不邀请你玩、不自言自语、提醒不响；
新来的提醒先攒着，结束后再一条条冒出来。全屏时整个人藏起来，退出全屏再出来。
"""

import time

from deskpet.theme import KEY
from deskpet.winapi import fullscreen_at       # noqa: F401  老名字，从这里导入的还能用

MOON = "#ffd166"


class Quiet:
    def __init__(self, pet):
        self.pet = pet
        self.dnd_until = 0.0       # 手动免打扰到什么时候
        self.full = False          # 现在有程序全屏（她藏起来了）
        self.full_at = None        # 按哪个点看全屏（藏起来时用藏之前的位置）
        self.held = []             # 免打扰期间攒下的提醒
        self.was = False

    def dnd(self):
        """手动免打扰中。"""
        return time.time() < self.dnd_until

    def active(self):
        return self.full or self.dnd()

    def start(self, seconds):
        self.dnd_until = time.time() + seconds
        self.pet.log("免打扰到 %s" % time.strftime("%H:%M", time.localtime(self.dnd_until)))

    def end(self):
        self.dnd_until = 0.0
        self.pet.log("取消免打扰")

    def hold(self, msg):
        self.held.append(msg)

    def update(self, t):
        """每个 tick 调：每秒看一次她这块屏幕上有没有程序全屏；安静与否变了就处理。返回现在安不安静。"""
        p = self.pet
        if t % 8 == 0:
            full = False
            if p.cfg.get("fullscreen_quiet", True):
                if not self.full:
                    self.full_at = (p.root.winfo_x() + p.cw // 2, p.root.winfo_y() + p.ch // 2)
                full = fullscreen_at(*self.full_at)
            if full != self.full:
                self._hide(full)
        quiet = self.active()
        if quiet != self.was:
            self._changed(quiet)
        return quiet

    def _changed(self, quiet):
        """免打扰开始 / 结束。结束时把攒下的提醒一条条放出来。"""
        self.was = quiet
        p = self.pet
        if quiet:
            p.menu.close()
            return
        held, self.held = self.held, []
        for msg in held:
            p.handle(msg, quiet=True, replay=True)
        if len(held) > 1:
            p.say("刚才来了 %d 条提醒，右键「消息」能翻～" % len(held), 8)

    def _hide(self, hide):
        """有程序全屏：整个人藏起来（连气泡）；退出全屏再出来。"""
        self.full = hide
        p = self.pet
        if hide:
            p.root.withdraw()
        else:
            p.root.deiconify()
            p.root.attributes("-topmost", True)
        p.bubble.hide(hide)
        p.log("有程序全屏，先藏起来" if hide else "全屏结束，出来了")

    def draw_moon(self, canvas, x, y):
        """手动免打扰时，头边上挂一个小月亮：两个圆错开，后一个用透明色挖掉。"""
        canvas.create_oval(x - 7, y - 7, x + 7, y + 7, fill=MOON, outline="", tags="overlay")
        canvas.create_oval(x - 3, y - 10, x + 10, y + 4, fill=KEY, outline="", tags="overlay")
