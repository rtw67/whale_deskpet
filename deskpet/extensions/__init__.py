# -*- coding: utf-8 -*-
"""扩展：让别的程序 / 你自己的脚本接进桌宠，而不用改框架代码。

扩展从两个地方加载：
    deskpet/extensions/*.py          内置（以 _ 开头的文件不加载）
    config.json 的 extension_dirs    以及启动参数 --ext-dir，里面每个 .py 都是一个扩展

每个扩展是一个模块，下面这些都是可选的（用到哪个写哪个）：

    NAME = "water"

    def setup(pet): ...
        启动时调一次。可以在这里：
            pet.stats.register_event("名字", 好感, 心情, 体力, 每天上限或None, "说明")
            pet.lines.add_chatter(最低好感等级, ["台词", ...])

    def poll(pet, now): ...
        每 3 秒调一次。可以看看外面的状态，决定要不要让她举牌：
            pet.set_sign("名字", expr="alarm", text="气泡上的话", on_click=函数, priority=10)
            pet.clear_sign("名字")
        expr 是她举牌时的表情：alarm（红牌「!」）、qr（二维码牌）或皮肤里有的任何表情。
        有牌子时她不溜达、不玩，点她 = 调 on_click。

    def on_message(pet, msg): ...
        收到一条消息（别的程序发来的提醒）时先问扩展，返回 True = 我处理了，框架就不再冒气泡。

    def on_open(pet, msg): ...
        你点开一条提醒时先问扩展，返回 True = 我负责打开了（比如弹自己的详情窗口）。
        都不处理的话，框架用自带的详情卡片显示 title / message。

    def on_event(pet, name): ...
        收到 {"_cmd": "event"} 加完好感之后调，可以让她说句话。

    def menu_items(pet): ...
        返回要加到右键第一层的泡泡（写法见 deskpet/menu.py），默认放在「免打扰」前面。
        泡泡可以带 "priority"（默认 0，大的排前面）和 "key"（名字会变的泡泡给个固定的名，
        config.json 的 menu_priority 按它认）。用户在 menu_priority 里配的优先级盖过这里的。

    def chat_context(pet): ...
        和她聊天时，附在「你现在的状态」里的几行（字符串，每行「- 」开头），没有就返回 None。
        比如天气扩展返回「- 天气：上海，现在 14° 晴」，她聊天时就知道外面什么天。

    def chat_actions(pet): ...
        聊天时她能用的工具，返回 [{"tag": "提醒", "desc": "什么时候用、怎么写", "run": 函数}]。
        她在回复里写 [[提醒: 明天 9点 交周报]]，聊天扩展把这一行拿掉，调 run("明天 9点 交周报")，
        把 run 返回的文字（比如「记下了：明天 09:00 交周报」、查到的数据）发回给她，她再接着回答。
        可选："bg": True —— 在后台线程跑（联网查询这类慢的；不能碰 Tk），默认在主线程跑；
              "feed": False —— 结果不发回给她，只显示给用户。

    def chat_help(pet): ...
        这个扩展的功能说明（几行「- 」开头的字），聊天时放进她的系统提示词，用户问「怎么用」时她照着说。
        不写的话取模块说明的第一段。右键菜单不用写进来——整棵菜单框架会自己列给她，她也能直接点。

pet 上能用的：
    pet.say(文字, 秒数, fun=True)        说一句话（不能点开）
    pet.post(文字, source, payload, persist=True, seconds=None)
                                         冒一条点了能打开的气泡；点它时调 on_open(pet, msg)，
                                         msg = {"source": source, **payload}
    pet.clear_posts(source)              收掉某个来源还挂着的气泡
    pet.cheer(秒数) / pet.log(文字) / pet.stats / pet.lines
    pet.cfg（config.json） / pet.ext_cfg(NAME)（自己那一段，没有就是 {}）
    pet.quiet()（免打扰中：不重要的话先别说） / pet.off_duty()（休息时间）
    pet.add_icons(目录)                  目录下的 menu_<名字>.png 加进菜单图标库
    pet.run_bg(fn, done)                 后台线程跑 fn()，跑完在主线程调 done(结果, 异常)
    pet.expr("表情", ...)                皮肤里有的第一个表情，都没有就是 idle
另外：deskpet.card.single_panel(pet, key, 标题, build) 开同一个只开一个的小面板；
deskpet.net.get_bytes / get_json(url, proxy, headers) 走代理的 HTTPS GET。
任何一个扩展出错只记日志，不会把她搞挂。
"""

import importlib.util
import os
import sys
import traceback

HOOKS = ("setup", "poll", "on_message", "on_open", "on_event", "menu_items", "chat_context", "chat_actions",
         "chat_help")


def _load_file(path):
    name = "deskpet_ext_" + os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_all(extra_dirs, log):
    dirs = [os.path.dirname(os.path.abspath(__file__))] + [d for d in extra_dirs if d]
    seen = set()
    out = []
    for d in dirs:
        key = os.path.normcase(os.path.abspath(d))            # config 和 --ext-dir 写了同一个目录：只加载一次
        if key in seen:
            continue
        seen.add(key)
        if not os.path.isdir(d):
            log("扩展目录不存在：%s" % d)
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".py") or f.startswith("_"):
                continue
            path = os.path.join(d, f)
            try:
                mod = _load_file(path)
            except Exception:                                      # noqa: BLE001
                log("扩展加载失败 %s:\n%s" % (path, traceback.format_exc()))
                continue
            if any(hasattr(mod, h) for h in HOOKS):
                out.append(mod)
                log("加载扩展：%s" % getattr(mod, "NAME", f))
    return out


class Extensions:
    """把所有扩展包一层：挨个调，出错只记日志。"""

    def __init__(self, mods, log):
        self.mods = mods
        self.log = log

    def call(self, hook, *args):
        """调所有扩展的某个钩子，返回结果列表。"""
        out = []
        for m in self.mods:
            fn = getattr(m, hook, None)
            if fn is None:
                continue
            try:
                out.append(fn(*args))
            except Exception:                                      # noqa: BLE001
                self.log("扩展 %s.%s 出错:\n%s" % (getattr(m, "NAME", m.__name__), hook,
                                                 traceback.format_exc()))
        return out

    def first(self, hook, *args):
        """挨个调，有一个返回 True 就停（on_message / on_open 用）。"""
        for m in self.mods:
            fn = getattr(m, hook, None)
            if fn is None:
                continue
            try:
                if fn(*args):
                    return True
            except Exception:                                      # noqa: BLE001
                self.log("扩展 %s.%s 出错:\n%s" % (getattr(m, "NAME", m.__name__), hook,
                                                 traceback.format_exc()))
        return False
