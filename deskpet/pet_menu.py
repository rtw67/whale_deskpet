# -*- coding: utf-8 -*-
"""右键菜单里框架自己的那些泡泡：消息、互动、免打扰、设置、复位、重启、退出，以及第一层的排序。"""

import os
import shutil
import time
from datetime import datetime

from deskpet import autostart, config
from deskpet.util import DATA_DIR, ROOT


def open_menu(pet):
    """右键：身边冒一圈蓝泡泡。再右键一次收起。"""
    if pet.menu.is_open:
        pet.menu.close("再右键一次")
        return
    pet.log("右键：打开菜单")
    open_at_pet(pet, top_items(pet))


def top_items(pet):
    """第一层的泡泡（框架自己的 + 各扩展的），排好序。右键菜单和聊天里的「菜单」工具都用它。"""
    items = [
        {"label": "消息", "tip": "提醒记录", "cb": lambda: recent_entries(pet), "sub": True},
        {"label": "互动", "cb": lambda: interact_entries(pet), "sub": True},
    ]
    for more in pet.ext.call("menu_items", pet):
        items += list(more or [])
    if pet.dnd.dnd():
        items.append({"label": "免打扰", "icon": "dnd", "tip": "勿扰中", "cb": pet.end_dnd})
    else:
        items.append({"label": "免打扰", "icon": "dnd", "tip": "勿扰模式",
                      "cb": lambda: dnd_entries(pet), "sub": True})
    items += [
        {"label": "设置", "icon": "gear", "cb": lambda: settings_entries(pet), "sub": True},
        {"label": "复位", "tip": "默认位置", "cb": pet.reset_pos, "priority": -90},
        {"label": "重启", "icon": "refresh", "tip": "重新启动", "cb": pet.restart, "priority": -95},
        {"label": "退出", "cb": pet.quit, "priority": -100},
    ]
    return order(pet.cfg, items)


# ---------------------------------------------------------------------- 给聊天用：整棵菜单树、按路径点
NO_CHAT = ("退出", "重启")               # 聊天里不让她点的（让用户自己来）
SKIP_TREE = ("消息",)                    # 列树时不展开的（里面是一条条历史提醒，没必要）


def menu_tree(pet, depth=3, per_level=10):
    """整棵菜单（子菜单只调 cb 取列表，不弹界面）-> ["股票/盘面（大盘板块）", ...]，给聊天的系统提示词。"""
    out = []

    def walk(items, prefix, d):
        for it in items[:per_level]:
            label, cb = it.get("label"), it.get("cb")
            if not label or not cb or label in NO_CHAT:
                continue
            path = prefix + label
            tip = it.get("tip")
            out.append(path + ("（%s）" % tip if tip and tip != label else "") + ("/…" if it.get("sub") else ""))
            if it.get("sub") and d > 1 and label not in SKIP_TREE:
                try:
                    walk(list(cb() or []), path + "/", d - 1)
                except Exception:                                  # noqa: BLE001 - 某个子菜单出错不影响别的
                    continue
    walk(top_items(pet), "", depth)
    return out


def run_path(pet, path):
    """按「股票/盘面」这样的路径（名字或悬停说明都认）找到菜单项点它。-> 说明文字；找不到 raise ValueError。"""
    parts = [p.strip() for p in str(path).replace("／", "/").replace(">", "/").split("/") if p.strip()]
    items, trail = top_items(pet), []
    for i, want in enumerate(parts):
        hit = next((it for it in items if it.get("cb") and want in (it.get("label"), it.get("tip"))), None)
        if hit is None:
            names = "、".join(it["label"] for it in items if it.get("label") and it.get("cb"))
            raise ValueError("「%s」下面没有「%s」，有：%s" % ("/".join(trail) or "第一层", want, names))
        if hit["label"] in NO_CHAT:
            raise ValueError("「%s」要用户自己在右键菜单里点" % hit["label"])
        trail.append(hit["label"])
        if hit.get("sub"):
            items = list(hit["cb"]() or [])
            if i == len(parts) - 1:
                return "「%s」是个子菜单，里面有：%s" % (
                    "/".join(trail), "、".join(it["label"] for it in items if it.get("label")))
            continue
        pet.root.after(10, hit["cb"])
        return "点了「%s」" % "/".join(trail)
    raise ValueError("路径是空的")


def open_at_pet(pet, items):
    """在她身边打开一圈泡泡（她在屏幕右半边就往左上展开）。玩法自己弹菜单也用这个。"""
    pet.root.update_idletasks()             # 窗口刚建好还没摆到位时，读到的坐标会是 0
    x, y = pet.root.winfo_rootx(), pet.root.winfo_rooty()
    pet.menu.open(x + pet.cw // 2, y + pet.ch // 2, items, "right" if x > pet.sw // 2 else "left")


def order(cfg, items):
    """第一层泡泡按优先级排：大的在前，一样大的保持原来的顺序；一页放不下菜单自己翻页。

    优先级 = config.json 的 menu_priority 里按名字（或菜单项的 key）配的数，
    没配就用菜单项自己带的 priority，都没有就是 0。「复位」「重启」「退出」默认 -90 / -95 / -100，排最后。
        "menu_priority": {"工作": 100, "专注": -10}
    """
    conf = cfg.get("menu_priority") or {}

    def prio(it):
        for k in (it.get("key"), it.get("label")):
            if k in conf:
                try:
                    return float(conf[k])
                except (TypeError, ValueError):
                    break
        return float(it.get("priority", 0))

    return sorted(items, key=prio, reverse=True)       # sorted 是稳定的：同优先级不打乱


def recent_entries(pet):
    """「消息」子菜单：最近收到的提醒，泡泡上写时间，悬停看标题，点了重新打开。"""
    out = []
    for r in pet.recent:                    # 最多 15 条，一圈放不下菜单会自己分页
        hm = time.strftime("%H:%M", time.localtime(r["at"]))
        out.append({"label": hm, "tip": (r["title"] or hm)[:4],
                    "cb": lambda m=r["msg"]: pet.open_message(m)})
    return out


def interact_entries(pet):
    """「互动」子菜单：游戏、投喂、状态。"""
    return [
        {"label": "游戏", "tip": "小游戏", "cb": lambda: game_entries(pet), "sub": True},
        {"label": "投喂", "tip": "白饭", "cb": pet.social.feed},
        {"label": "状态", "tip": "属性数值", "cb": pet.social.show_status},
    ]


def game_entries(pet):
    """「游戏」子菜单：能玩的游戏，点了直接开始（你主动叫的，不用再发邀请）。"""
    return [{"label": m.TITLE, "tip": getattr(m, "DESC", m.TITLE), "icon": getattr(m, "ICON", None),
             "cb": lambda m=m: pet.play.start_now(m)} for m in pet.play.available()]


def dnd_entries(pet):
    """「免打扰」子菜单：多久。下班前才有「至下班」。"""
    out = [{"label": "半小时", "icon": "dnd30", "cb": lambda: pet.start_dnd(30 * 60)},
           {"label": "1小时", "icon": "dnd60", "cb": lambda: pet.start_dnd(3600)},
           {"label": "2小时", "icon": "dnd120", "cb": lambda: pet.start_dnd(7200)}]
    now = datetime.now()
    left = config.minutes(pet.cfg, "work_end") * 60 - (now.hour * 3600 + now.minute * 60 + now.second)
    if not pet.off_duty() and left > 60:
        out.append({"label": "至下班", "tip": "至下班", "icon": "offwork", "cb": lambda: pet.start_dnd(left)})
    return out


def settings_entries(pet):
    on = autostart.enabled()
    return [
        {"label": "自启", "icon": "power", "tip": "已开启" if on else "已关闭",
         "cb": lambda: toggle_autostart(pet)},
        {"label": "皮肤", "icon": "outfit", "tip": "切换形象", "sub": True, "cb": lambda: skin_entries(pet)},
        {"label": "配置", "icon": "config", "tip": "配置文件", "cb": open_config},
        {"label": "数据", "icon": "folder", "tip": "数据目录", "cb": lambda: os.startfile(DATA_DIR)},
    ]


def list_skins():
    """skins/ 下能用的皮肤（有 idle_*.png 的目录）：[(相对路径, 显示名)]。显示名取 skin.json 的 name，没有就用目录名。"""
    import glob
    from deskpet.util import load_json
    out = []
    for d in sorted(glob.glob(os.path.join(ROOT, "skins", "*"))):
        if glob.glob(os.path.join(d, "idle_*.png")):
            name = (load_json(os.path.join(d, "skin.json"), {}) or {}).get("name") or os.path.basename(d)
            out.append(("skins/" + os.path.basename(d), name))
    return out


def skin_entries(pet):
    cur = os.path.normcase(os.path.abspath(os.path.join(ROOT, pet.cfg["skin"])))
    out = []
    for rel, name in list_skins():
        if os.path.normcase(os.path.abspath(os.path.join(ROOT, rel))) == cur:
            out.append({"label": name, "tip": "使用中", "cb": None})
        else:
            out.append({"label": name, "tip": "切换", "cb": lambda rel=rel, name=name: switch_skin(pet, rel, name)})
    return out


def switch_skin(pet, rel, name):
    """存进 config.json，再重启（皮肤、菜单图标都是启动时读的）。"""
    try:
        config.set_top("skin", rel)
    except (OSError, ValueError) as e:
        pet.log("切换皮肤失败：%s" % e)
        pet.say("没换成…（%s）" % e, 6)
        return
    pet.log("切换皮肤：%s（%s）" % (name, rel))
    pet.say("换成%s啦，马上回来～" % name, 3, fun=True)
    pet.root.after(1500, pet.restart)


def toggle_autostart(pet):
    try:
        if autostart.enabled():
            autostart.disable()
            pet.say("好，开机就不自己跑出来了", 4, fun=True)
        else:
            autostart.enable(pet.ext_dirs)
            pet.say("好～以后开机我就自己出来！", 4, fun=True)
        pet.log("开机自启：%s" % ("开" if autostart.enabled() else "关"))
    except OSError as e:
        pet.log("开机自启设置失败：%s" % e)
        pet.say("没设置成功…（%s）" % e, 6)


def open_config():
    """打开 config.json；还没有就先照着 config.example.json 复制一份。"""
    path = config.CONFIG_PATH
    if not os.path.exists(path):
        shutil.copyfile(os.path.join(ROOT, "config.example.json"), path)
    os.startfile(path)
