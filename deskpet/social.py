# -*- coding: utf-8 -*-
"""和数值挂钩的互动：摸摸、投喂、状态卡片、升级、打招呼和偶尔的自言自语。"""

import random
import time

from deskpet import lines
from deskpet.card import show_card
from deskpet.winapi import idle_seconds


class Social:
    def __init__(self, pet):
        self.pet = pet
        self.greeted = False
        self.next_chatter = time.time() + random.uniform(10, 20) * 60
        self.status_card = None
        pet.stats.on_level_up = self.level_up

    def pet_her(self):
        """没事时点她 = 摸摸。"""
        p, s = self.pet, self.pet.stats
        s.event("pet")
        if s.today("pet") > 10:
            p.say(lines.one(lines.PET_CAPPED), 3, fun=True)
        else:
            p.say(lines.pick(lines.PET, s.level()[0]), 3, fun=True)
            p.cheer(1.5)

    def feed(self):
        p = self.pet
        p.stats.event("feed")
        full = p.stats.today("feed") > 3
        p.say(lines.one(lines.FEED_FULL if full else lines.FEED), 3, fun=True)
        p.behavior.interrupt()
        p.behavior.start_action("eat", 3.5)

    def show_status(self):
        """打开状态卡片；已经开着就收起（长按两次 = 开、关）。"""
        old = self.status_card
        if old is not None and old.winfo_exists():
            old.destroy()
            self.status_card = None
            return
        self.status_card = show_card(self.pet)

    def level_up(self, lv, title):
        p = self.pet
        p.log("好感升级：Lv.%d %s" % (lv, title))
        p.say(lines.LEVEL_UP.format(title=title), 6, fun=True)
        p.cheer(3)

    def tick(self, now, busy):
        """第一次见面打招呼；闲着时偶尔自言自语（很低频，不打扰工作）。"""
        p = self.pet
        if busy or p.off_duty() or p.current() is not None:
            return
        if not self.greeted:
            if idle_seconds() < 60:
                self.greeted = True
                p.stats.event("greet")
                if p.stats.today("greet") == 1:              # 今天第一次（重启不重复打招呼）
                    morning = time.localtime().tm_hour < 11
                    p.say(lines.one(lines.GREET_MORNING if morning else lines.GREET), 5, fun=True)
                    p.cheer(2)
            return
        if now >= self.next_chatter:
            self.next_chatter = now + random.uniform(15, 30) * 60
            if idle_seconds() > 120:                        # 你不在就别自言自语了
                return
            s = p.stats
            if s.energy < 20:
                text = lines.one(lines.TIRED)
            elif s.mood < 35:
                text = lines.one(lines.LOW_MOOD)
            else:
                text = lines.pick(lines.CHATTER, s.level()[0])
            p.say(text, 5, fun=True)
