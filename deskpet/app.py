# -*- coding: utf-8 -*-
"""桌宠本体：一个透明、置顶、可拖动的小窗口，蹲在屏幕右下角。

她会：
    冒气泡     别的程序通过本地端口发来的提醒（见 link.py），点开看详情（bubble.py）
    举牌       扩展让她举的（见 extensions/__init__.py 的 set_sign），点她 = 处理
    做小动作、溜达、邀请你玩、有好感度 / 心情 / 体力（behavior.py / play/ / stats.py / social.py）

状态优先级（从高到低）：举牌 > 要你点的气泡 > 临时气泡 > 闲着（发呆、小动作、溜达）。
左键拖动；单击 = 处理当前这条（没事时 = 摸摸她）；长按 = 状态卡片；右键 = 泡泡菜单（pet_menu.py）。
免打扰（手动开、或者有程序全屏）时不说话不乱动，提醒攒到结束再冒（见 quiet.py）。
"""

import math
import os
import queue
import random
import subprocess
import threading
import time
import traceback
from datetime import datetime

import tkinter as tk

from deskpet import autostart, config, lines, pet_menu, sprite, theme
from deskpet.behavior import Behavior
from deskpet.bubble import SpeechBubble
from deskpet.card import show_detail
from deskpet.extensions import Extensions, load_all
from deskpet.link import Server
from deskpet.menu import BubbleMenu, TintedIcons, load_icons
from deskpet.play import PlayManager
from deskpet.quiet import Quiet
from deskpet.social import Social
from deskpet.stats import Stats
from deskpet.theme import KEY
from deskpet.util import ROOT, data_path, load_json, log, save_json

try:
    import winsound
except ImportError:                       # 非 Windows
    winsound = None

POS_PATH = data_path("pet_state.json")
PERSIST, TRANSIENT = "persist", "transient"
TICK_MS = 120
# 每个动作多少个 tick（120ms）换一帧：呼吸、睡觉慢一点，举牌晃得快一点
FRAME_TICKS = {"idle": 7, "sleep": 9, "alarm": 4, "eat": 5}


def beep():
    if winsound is None:
        return
    try:
        winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
    except Exception:                                              # noqa: BLE001
        pass


class Pet:
    def __init__(self, server, ext_dirs=()):
        self.server = server
        self.log = log
        self.lines = lines
        self.cfg = config.load()
        self.root = root = tk.Tk()
        root.title("桌宠")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=KEY)
        root.wm_attributes("-transparentcolor", KEY)
        sprite.SKIN_DIR = os.path.join(ROOT, self.cfg["skin"])
        self.skin = sprite.load_skin()
        if not self.skin:
            log("皮肤目录里没有 idle_*.png：%s" % sprite.SKIN_DIR)
        # 画布大小跟着角色走
        sw_, sh_ = sprite.size(self.skin)
        self.cw = max(sw_, 64) + 16
        self.ch = self.base_h = sh_ + 6
        self.head_y = self.ch - 4 - sh_          # 角色头顶的 y
        self.head_top = 4                        # 头顶在窗口里的 y（顶上留白 4px）
        self.canvas = tk.Canvas(root, width=self.cw, height=self.ch, bg=KEY, highlightthickness=0)
        self.canvas.pack()

        pos = load_json(POS_PATH, {}) or {}
        self.sw, self.sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x, y = pos.get("x"), pos.get("y")
        if not (isinstance(x, int) and isinstance(y, int)
                and 0 <= x < self.sw - 20 and 0 <= y < self.sh - 20):
            x, y = self.default_pos()
        root.geometry("%dx%d+%d+%d" % (self.cw, self.ch, x, y))
        # 「家」：你最后一次把她拖到的位置。溜达只在家附近，不会越走越远去挡东西
        self.home_x = pos["home_x"] if isinstance(pos.get("home_x"), int) else x
        self.home_y = pos["home_y"] if isinstance(pos.get("home_y"), int) else y

        self.items = []            # 要说的话：[{kind, text, msg, at, expires, ...}]
        self.signs = {}            # 扩展让她举的牌子：{名字: {expr, text, on_click, priority, at}}
        self.recent = []           # 最近收到的提醒，右键「消息」里能重新打开
        self._bg_done = queue.Queue()   # run_bg 跑完的结果，poll_messages 里取
        self.happy_until = 0.0
        self.t = 0
        self.drag = None
        self._hold = None
        # 菜单图标：先读默认皮肤的，再用当前皮肤的覆盖（新皮肤不用自带全套图标）；
        # 皮肤的 skin.json 写了 icon_fill / icon_line 就把所有蓝色泡泡（包括扩展加的）换成那个配色
        skin_cfg = load_json(os.path.join(sprite.SKIN_DIR, "skin.json"), {})
        self.skin_cfg = skin_cfg                          # skin.json：名字、配色、走法（behavior.py 读）
        icons = (TintedIcons(skin_cfg["icon_fill"], skin_cfg["icon_line"], data_path("icon_tint"))
                 if skin_cfg.get("icon_fill") and skin_cfg.get("icon_line") else {})
        theme.apply_skin(skin_cfg.get("colors"))        # 气泡、文字泡泡、悬停色等（见 skins/koishi/README.md）
        if skin_cfg.get("menu_radius") or skin_cfg.get("menu_span"):
            from deskpet import menu as menu_mod
            r, span = int(skin_cfg.get("menu_radius") or menu_mod.R), float(skin_cfg.get("menu_span") or menu_mod.SPAN)
            # 半径小了角度就得张大，不然相邻泡泡会叠在一起：间距 = 半径 * 弧度（一圈 8 个的间隔）
            need = math.degrees((menu_mod.D + 6) / r) * (menu_mod.MAX_ITEMS - 1)
            menu_mod.R, menu_mod.SPAN = r, max(span, need)
            if span < need:
                log("皮肤 menu_span 太小（泡泡会叠）：按 %.0f° 用" % need)
        load_icons(os.path.join(ROOT, config.DEFAULTS["skin"]), into=icons)
        self.menu = BubbleMenu(root, KEY, owner=root, log=log, icons=load_icons(sprite.SKIN_DIR, into=icons))
        self.bubble = SpeechBubble(self)
        self.dnd = Quiet(self)
        self.behavior = Behavior(self)
        self.play = PlayManager(self)
        self.stats = Stats(log)
        self.social = Social(self)

        self.ext_dirs = list(ext_dirs)            # 开机自启、重启要照原样带上
        dirs = list(self.cfg.get("extension_dirs") or []) + list(ext_dirs)
        self.ext = Extensions(load_all([d if os.path.isabs(d) else os.path.join(ROOT, d)
                                        for d in dirs], log), log)
        self.ext.call("setup", self)

        # 只绑在顶层窗口上：画布上的事件会顺着冒泡到顶层，两边都绑的话一次点击触发两次
        # （右键 = 打开菜单 + 立刻收起，看起来就是没反应）
        root.bind("<ButtonPress-1>", self.on_press)
        root.bind("<B1-Motion>", self.on_motion)
        root.bind("<ButtonRelease-1>", self.on_release)
        root.bind("<Button-3>", lambda e: pet_menu.open_menu(self))

        root.after(TICK_MS, self.tick)
        root.after(200, self.poll_messages)
        root.after(500, self.poll)
        log("桌宠启动")

    # ------------------------------------------------------------------ 位置、拖动
    def default_pos(self):
        return self.sw - self.cw - 24, self.sh - self.ch - 56   # 右下角，让开任务栏

    def save_pos(self, home=False):
        """记住位置。home=True 是你拖过去的，那里就是新的「家」；她自己溜达到的不算。"""
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if home:
            self.home_x, self.home_y = x, y
        save_json(POS_PATH, {"x": x, "y": y, "home_x": self.home_x, "home_y": self.home_y})

    def reset_pos(self):
        x, y = self.default_pos()
        self.behavior.interrupt()
        self.root.geometry("+%d+%d" % (x, y))
        self.save_pos(home=True)
        self.place_bubble()

    def place_bubble(self):
        """她挪了位置（拖动、溜达、玩）：气泡跟着重摆一次。"""
        self.bubble.layout()

    def on_press(self, e):
        self.menu.close()
        if self.play.game is not None:                 # 玩的时候点她 = 抓到她，不拖
            self.play.on_click()
            return
        self.behavior.interrupt()
        self.drag = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y(), False)
        # 按住不动 0.6 秒 = 长按：打开状态卡片，松手时不再算点击
        self._hold = self.root.after(600, self.on_hold)

    def on_hold(self):
        self._hold = None
        if self.drag and not self.drag[4]:
            self.drag = None
            self.social.show_status()

    def _cancel_hold(self):
        if self._hold:
            self.root.after_cancel(self._hold)
            self._hold = None

    def on_motion(self, e):
        if not self.drag:
            return
        x0, y0, wx, wy, moved = self.drag
        dx, dy = e.x_root - x0, e.y_root - y0
        if moved or abs(dx) + abs(dy) > 4:
            self._cancel_hold()
            self.drag = (x0, y0, wx, wy, True)
            self.root.geometry("+%d+%d" % (wx + dx, wy + dy))
            self.place_bubble()

    def on_release(self, e):
        self._cancel_hold()
        if not self.drag:
            return
        moved = self.drag[4]
        self.drag = None
        if moved:
            self.save_pos(home=True)
        else:
            self.on_click()

    # ------------------------------------------------------------------ 收消息
    def poll_messages(self):
        for msg in self.server.drain():
            try:
                self.handle(msg)
            except Exception as exc:                               # noqa: BLE001
                log("处理消息出错: %s" % exc)
        self._drain_bg()
        self.root.after(200, self.poll_messages)

    def handle(self, p, quiet=False, replay=False):
        """处理一条消息。replay=True 是免打扰结束后把攒下的再走一遍（已经记过「最近」了）。"""
        now = time.time()
        if p.get("_cmd") == "event":                     # 别的程序通知她发生了什么
            name = p.get("name") or ""
            self.stats.event(name)
            self.ext.call("on_event", self, name)
            return
        if p.get("_cmd") == "play":                      # python pet.py --play [--now]
            if p.get("now"):
                mods = self.play.available()
                mod = next((m for m in mods if m.NAME == p.get("game")), None) \
                    or (random.choice(mods) if mods else None)
                if mod:
                    self.play.start_now(mod)
                return
            if not self.play.invite_now(now, p.get("game")):
                self.say("现在不方便玩～", 3, fun=True)
            return
        if p.get("_cmd"):
            return
        title = p.get("title") or ""
        msg = (p.get("message") or "").strip()
        if not replay:
            self.recent.insert(0, {"at": now, "title": title or msg[:20], "msg": p})
            del self.recent[15:]
            log("收到: %s" % title)
            if self.quiet():
                self.dnd.hold(p)
                return
        if self.ext.first("on_message", self, p):       # 扩展接管了（比如变成举牌）
            return
        if p.get("sound") and not quiet:
            beep()
        text = "%s\n%s" % (title, msg.split("\n")[0][:40]) if msg else title
        seconds = int(p.get("seconds", 30) or 0)
        item = {"kind": PERSIST if seconds == 0 else TRANSIENT, "msg": p, "at": now,
                "text": text, "oops": any(w in title for w in self.cfg.get("oops_words") or [])}
        if seconds:
            # 气泡比一般弹窗多停一会儿：它不挡东西，错过了右键「消息」也能找回来
            item["expires"] = now + max(seconds, 8)
        self.items.append(item)

    def poll(self):
        """每 3 秒：重读配置，问一圈扩展。"""
        self.cfg = config.load()
        self.ext.call("poll", self, time.time())
        self.root.after(3000, self.poll)

    # ------------------------------------------------------------------ 给扩展用的（见 extensions/__init__.py）
    def set_sign(self, name, expr="alarm", text=None, on_click=None, priority=0):
        """让她举牌。同名的会更新（不会重新计时）。text=None 时不冒气泡，只举牌。"""
        old = self.signs.get(name)
        self.signs[name] = {"expr": expr, "text": text, "on_click": on_click,
                            "priority": priority, "at": old["at"] if old else time.time()}

    def clear_sign(self, name):
        self.signs.pop(name, None)

    def top_sign(self):
        if not self.signs:
            return None
        return max(self.signs.values(), key=lambda s: (s["priority"], s["at"]))

    def cheer(self, seconds=2.0):
        """开心一下（举手）。"""
        self.happy_until = time.time() + seconds

    def say(self, text, seconds=6, fun=False):
        """说一句话。fun=True 是闲聊、玩的时候的台词：不算「有事」，不会把游戏、溜达打断。"""
        self.items.append({"kind": TRANSIENT, "msg": None, "at": time.time(), "text": text,
                           "expires": time.time() + seconds, "fun": fun})

    def post(self, text, source, payload=None, persist=True, seconds=None):
        """冒一条点了能打开的气泡。点它时框架调各扩展的 on_open(pet, msg)，
        msg = {"source": source, **payload}，扩展按 source 认领自己的。
        persist=True 一直挂着等你点；False 就 seconds（默认 15）秒后自己消失。"""
        now = time.time()
        it = {"kind": PERSIST if persist else TRANSIENT, "msg": dict(payload or {}, source=source),
              "at": now, "text": text}
        if not persist:
            it["expires"] = now + (seconds or 15)
        self.items.append(it)
        return it

    def clear_posts(self, source):
        """收掉还挂着的、某个来源的气泡（比如已经打开看过了）。"""
        self.items[:] = [it for it in self.items if (it.get("msg") or {}).get("source") != source]

    def add_invite(self, text, seconds, on_yes, on_expire):
        """邀请气泡：seconds 秒内点气泡或点她就是答应，没理就过期。"""
        it = {"kind": PERSIST, "msg": None, "at": time.time(), "text": text,
              "expires": time.time() + seconds, "on_expire": on_expire, "on_yes": on_yes}
        self.items.append(it)
        return it

    def open_message(self, msg):
        """点开一条提醒：扩展要接管就交给扩展，不然用自带的详情卡片。"""
        if not self.ext.first("on_open", self, msg):
            show_detail(self, msg)

    def ext_cfg(self, name):
        """config.json 里这个扩展自己那一段（没有就是空 dict）。"""
        return self.cfg.get(name) or {}

    def add_icons(self, folder):
        """把 folder 下的 menu_<名字>.png（和 _hover.png）加进右键菜单的图标库，菜单项写 "icon": "名字" 就能用。"""
        load_icons(folder, into=self.menu.icons)

    def run_bg(self, fn, done=None):
        """在后台线程跑 fn()（联网之类的慢事），跑完在主线程调 done(结果, 出错)。
        出错时结果是 None、出错是异常；done 自己出错只记日志，不影响别的。"""
        def work():
            try:
                self._bg_done.put((done, fn(), None))
            except Exception as exc:                               # noqa: BLE001
                self._bg_done.put((done, None, exc))
        threading.Thread(target=work, daemon=True).start()

    def _drain_bg(self):
        while True:
            try:
                done, res, err = self._bg_done.get_nowait()
            except queue.Empty:
                return
            if done is None:
                continue
            try:
                done(res, err)
            except Exception:                                      # noqa: BLE001
                log("后台任务回调出错:\n%s" % traceback.format_exc())

    def expr(self, *names):
        """皮肤里有的第一个表情；都没有就是 idle。"""
        return next((n for n in names if n in self.skin), "idle")

    def quiet(self):
        """现在是不是免打扰（手动开的，或者有程序全屏）。扩展要冒不重要的气泡前可以先问一下。"""
        return self.dnd.active()

    def start_dnd(self, seconds):
        self.dnd.start(seconds)

    def end_dnd(self):
        self.dnd.end()

    def off_duty(self):
        """休息时间（work_start ~ work_end 以外）和周末：她在睡觉。"""
        now = datetime.now()
        if now.weekday() >= 5:
            return True
        m = now.hour * 60 + now.minute
        return not (config.minutes(self.cfg, "work_start") <= m < config.minutes(self.cfg, "work_end"))

    # ------------------------------------------------------------------ 当前说什么、点了怎么办
    def current(self):
        """现在气泡上该显示哪条：有字的牌子 > 要你点的 > 临时的，同级里新的优先。"""
        sign = self.top_sign()
        if sign and sign["text"]:
            return {"kind": "sign", "sign": sign, "text": sign["text"]}
        for kind in (PERSIST, TRANSIENT):
            its = [it for it in self.items if it["kind"] == kind]
            if its:
                return its[-1]
        return None

    def on_click(self):
        """点她：先处理举的牌子，再处理当前这条气泡；都没有就是摸摸她（休息时间她在睡觉）。"""
        sign = self.top_sign()
        if sign and sign["on_click"]:
            sign["on_click"]()
            return
        it = self.current()
        if it and it["kind"] != "sign":
            self.activate(it)
        elif self.off_duty():
            self.say("（揉眼睛）现在是休息时间啦…", 4)
        else:
            self.social.pet_her()

    def activate(self, it):
        """点了某条（点气泡，或者点她时的当前这条）：牌子 = 调它的 on_click；邀请 = 答应；
        提醒 = 收起并打开详情；普通的话 = 收起。"""
        if it["kind"] == "sign":
            if it["sign"]["on_click"]:
                it["sign"]["on_click"]()
            return
        if it not in self.items:
            return
        self.items.remove(it)
        if it.get("on_yes"):                            # 邀请：点了 = 答应
            it["on_yes"]()
        elif it.get("msg"):
            self.open_message(it["msg"])

    def dismiss(self, it):
        if it in self.items:
            self.items.remove(it)

    # ------------------------------------------------------------------ 每个 tick
    def tick(self):
        self.t += 1
        now = time.time()
        self._expire(now)
        quiet = self.dnd.update(self.t)
        working = not self.off_duty()
        if self.dnd.full:                               # 藏起来了：什么都不做，只让她歇着
            self.behavior.interrupt()
            self.play.interrupt()
            self.stats.tick(now, resting=True, working_hours=working)
            self.root.after(TICK_MS, self.tick)
            return
        cur, sign = self.current(), self.top_sign()
        busy = self._busy(now, cur, sign, quiet)
        act = self._activity(now, busy, cur)
        self.stats.tick(now, resting=self.behavior.move is None and not self.play.active,
                        working_hours=working)
        self.social.tick(now, busy)
        self._draw(now, act, cur, sign)
        # 菜单开着时把说话气泡收起来，别叠在一起；菜单收了再按原样显示
        self.bubble.update(cur if cur and not self.menu.is_open and not quiet else None)
        self.root.after(TICK_MS, self.tick)

    def _expire(self, now):
        expired = [it for it in self.items
                   if (it["kind"] == TRANSIENT or it.get("on_expire")) and it.get("expires", 0) < now]
        for it in expired:
            self.items.remove(it)
            if it.get("on_expire"):
                it["on_expire"]()

    def _busy(self, now, cur, sign, quiet):
        """「有事」：举牌、提醒、菜单、拖她、免打扰、休息时间…… 闲聊、玩的时候自己说的话（fun）不算；
        玩法自己弹的菜单（猜拳出拳）也不算；休息时间睡觉，但你叫她玩就陪你玩。"""
        menu_busy = self.menu.is_open and not getattr(self.play.game, "uses_menu", False)
        return (sign is not None or self.happy_until > now
                or (cur is not None and not cur.get("fun"))
                or menu_busy or self.drag is not None or quiet
                or (self.off_duty() and not self.play.active))

    def _activity(self, now, busy, cur):
        """闲着就玩 / 做小动作 / 溜达，返回 (表情, 镜像, 帧速度) 或 None；有事就都停下。"""
        if busy:
            self.behavior.interrupt()
            if not (cur is not None and cur.get("on_yes")):   # 等你回邀请时不算打断
                self.play.interrupt()
            self.play.note_busy(now)
            return None
        act = self.play.step(now, self.t)
        if act is None:
            act = self.behavior.step(now, self.t)
            self.play.maybe_invite(now)
        return act

    def _draw(self, now, act, cur, sign):
        dx, flip = 0, False
        if act is not None:
            expr, flip, speed = act[0], act[1], act[2] or FRAME_TICKS.get(act[0], 4)
        else:
            if sign is not None:
                expr = sign["expr"]
                if expr == "alarm" and self.t % 25 < 6:        # 举红牌时隔一会儿抖一下
                    dx = -2 if self.t % 2 else 2
            elif self.happy_until > now:
                expr = "happy"
            elif cur is not None and cur.get("oops"):
                expr = "oops"
            elif cur is not None:
                expr = "talk" if (self.t // 3) % 2 else "idle"
            elif self.off_duty():
                expr = "sleep"
            else:
                expr = "blink" if self.t % 35 in (0, 1) else "idle"
            speed = FRAME_TICKS.get(expr, 4)
        # speed 是「几个 tick 换一帧」；("frame", n) 表示就用第 n 帧（小跳按起跳/腾空选帧）
        frame = speed[1] if isinstance(speed, tuple) else self.t // speed
        sprite.draw(self.canvas, expr, self.cw // 2 + dx, self.ch - 4, self.skin, frame, flip=flip)
        self.canvas.delete("overlay")
        if self.dnd.dnd():
            self.dnd.draw_moon(self.canvas, self.cw - 14, self.head_top + 10)

    # ------------------------------------------------------------------ 退出、重启
    def quit(self):
        log("桌宠退出")
        self.root.destroy()

    def restart(self):
        """拉起一只新的（同样的 Python、同样的 --ext-dir），再放开端口（单实例锁）、自己退出。
        新的那只启动要一会儿，等它检查端口时这边早已放开；拉不起来就留着现在这只。"""
        log("桌宠重启")
        try:
            subprocess.Popen(autostart.launch_args(self.ext_dirs), cwd=ROOT, close_fds=True)
        except OSError as e:
            log("重启失败：%s" % e)
            self.say("没重启成功…（%s）" % e, 6)
            return
        self.server.sock.close()
        self.root.destroy()


def main(ext_dirs=()):
    cfg = config.load()
    server = Server(int(cfg["port"]))
    if not server.start():
        return 0                     # 已经有一只在了
    pet = Pet(server, ext_dirs)
    pet.root.mainloop()
    return 0
