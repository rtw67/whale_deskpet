# -*- coding: utf-8 -*-
"""猜拳：她身边冒出「石头 / 剪刀 / 布」三个泡泡，你点一个，她同时出拳。三局两胜，平局重来。
没点就收起来的话再弹一次，还不点就当你不玩了。她输了偶尔会耍赖嘟囔两句。
"""

import random
import time

NAME = "rps"
TITLE = "猜拳"
INVITE = "石头剪刀布！三局两胜，敢不敢跟我比？"
DESC = "猜拳"
ICON = "scissors"
NEED = ()

HANDS = ("石头", "剪刀", "布")
BEATS = {"石头": "剪刀", "剪刀": "布", "布": "石头"}       # 左边赢右边
ART = {"石头": "rock", "剪刀": "scissors", "布": "paper"}  # 出拳的图 rps_<>、菜单图标 menu_<>（都可选）
SHOW_HAND = 1.0            # 揭晓时先亮出手势这么久，再换成输赢的表情
WIN = 2                    # 先赢几局


class Play:
    uses_menu = True               # 出拳要弹泡泡菜单：菜单开着不算「有事」

    def __init__(self, pet, cfg):
        self.pet = pet
        self.phase = "intro"           # intro / choose / reveal / end / done
        self.phase_until = 0.0
        self.you = self.me = 0
        self.round = 0
        self.mood = "idle"             # 揭晓时的表情
        self.picked = None
        self.her_hand = HANDS[0]       # 这一轮她出了什么（揭晓时先亮手势）
        self.revealed_at = 0.0
        self.asked = 0                 # 这一轮弹了几次菜单
        self.alive = False

    @property
    def catches(self):
        return self.you

    # ------------------------------------------------------------------ 生命周期
    def start(self):
        self.alive = True
        self.pet.say("石头剪刀布，三局两胜！\n点泡泡出拳～", 2.5, fun=True)
        self.phase, self.phase_until = "intro", time.time() + 2.5

    def stop(self):
        self.alive = False
        if self.phase == "choose":
            self.pet.menu.close()

    def on_click(self):
        if self.phase == "choose" and not self.pet.menu.is_open:
            self._ask(time.time())                       # 点她 = 再弹一次

    # ------------------------------------------------------------------ 每帧
    def step(self, now, t):
        p = self.pet
        if self.phase == "intro":
            if now < self.phase_until:
                return ("wave" if "wave" in p.skin else "idle", False, 4)
            self.asked = 0
            self._ask(now)
        if self.phase == "choose":
            if self.picked:
                self._reveal(now)
            elif not p.menu.is_open and now > self.phase_until:
                # 菜单收起来了还没出拳：再弹一次；两次都不理就算了
                if self.asked >= 2:
                    p.say("不玩了吗…那下次再比！", 3, fun=True)
                    self.phase, self.phase_until = "end", now + 3
                    self.mood = "sit" if "sit" in p.skin else "idle"
                else:
                    p.say("快出拳呀～", 1.5, fun=True)
                    self._ask(now)
            if self.phase == "choose":
                return ("look", False, 7)
        if self.phase == "reveal":
            if now < self.phase_until:
                hand = "rps_" + ART[self.her_hand]
                if now < self.revealed_at + SHOW_HAND and hand in p.skin:
                    return (hand, False, 4)
                return (self.mood, False, 4)
            if WIN in (self.you, self.me):
                self._end(now)
            else:
                self.asked = 0
                self._ask(now)
                return ("look", False, 7)
        if self.phase == "end":
            if now < self.phase_until:
                return (self.mood, False, 4)
            self.phase = "done"
            p.log("猜拳：你 %d : %d 她" % (self.you, self.me))
        return None

    # ------------------------------------------------------------------ 内部
    def _ask(self, now):
        """在她身边弹出三个出拳泡泡（和右键菜单同一套）。"""
        p = self.pet
        self.picked = None
        self.asked += 1
        self.phase, self.phase_until = "choose", now + 0.8
        items = [{"label": h, "tip": "出%s" % h, "icon": ART[h], "cb": lambda h=h: self._pick(h)}
                 for h in HANDS]
        p.root.update_idletasks()
        x, y = p.root.winfo_rootx(), p.root.winfo_rooty()
        p.menu.open(x + p.cw // 2, y + p.ch // 2, items, "right" if x > p.sw // 2 else "left")

    def _pick(self, hand):
        if self.alive and self.phase == "choose":
            self.picked = hand

    def _reveal(self, now):
        p = self.pet
        you, me = self.picked, random.choice(HANDS)
        self.her_hand, self.revealed_at = me, now
        self.round += 1
        if you == me:
            line, self.mood = "平局！再来～", "talk" if "talk" in p.skin else "idle"
        elif BEATS[you] == me:
            self.you += 1
            line = random.choice(["呜，这局你赢了…", "可恶！", "你怎么知道我要出这个！"])
            self.mood = "oops" if "oops" in p.skin else "idle"
        else:
            self.me += 1
            line = random.choice(["我赢啦～", "嘿嘿，猜中了吧！", "这局归我！"])
            self.mood = "happy"
        p.say("我出%s！你出%s——%s\n（你 %d : %d 我）" % (me, you, line, self.you, self.me), 2.6 + SHOW_HAND, fun=True)
        self.phase, self.phase_until = "reveal", now + 2.6 + SHOW_HAND

    def _end(self, now):
        p = self.pet
        if self.you > self.me:
            text = random.choice(["呜…你赢了！下次我一定赢回来", "不算不算！刚才我没准备好……好吧你赢了"])
            self.mood = "oops" if "oops" in p.skin else "idle"
        else:
            text = "三局两胜，我赢啦～！"
            self.mood = "dance" if "dance" in p.skin else "happy"
        p.say(text, 3.5, fun=True)
        self.phase, self.phase_until = "end", now + 3.5
