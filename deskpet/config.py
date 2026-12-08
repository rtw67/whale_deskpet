# -*- coding: utf-8 -*-
"""配置：项目根目录的 config.json（不进 git，照着 config.example.json 写），缺的项用默认值。

每次 load() 都重读文件，改完存盘几秒内生效。
"""

import copy
import os

from deskpet.util import ROOT, load_json

CONFIG_PATH = os.path.join(ROOT, "config.json")

DEFAULTS = {
    "name": "鲸鱼娘",              # 她叫什么（状态卡片上显示）
    "port": 47823,                 # 本地端口：单实例锁 + 别的程序给她发提醒
    "skin": "skins/whale",         # 形象目录（相对项目根目录）
    "extension_dirs": [],          # 额外的扩展目录，见 deskpet/extensions/__init__.py
    "work_start": "09:00",         # 这个时间段以外、以及周末，她在睡觉
    "work_end": "20:00",
    "wander": True,                # 闲着时溜达
    "home_range": 260,             # 溜达范围：离家左右各多少像素
    "home_rise": 110,              # 最多比家高多少像素
    "wander_gap": [40, 120],       # 多少秒溜达一次
    "action_gap": [8, 20],         # 多少秒做一个小动作
    "cross_chance": None,          # 溜达时「路过」横穿屏幕的概率；None = 溜达范围够大（≥500px）时 0.08
    "oops_words": ["失败", "出错", "错误", "过期"],    # 提醒标题带这些字，她会滑跪
    "fullscreen_quiet": True,      # 有程序全屏（看视频、投屏、打游戏）时藏起来，提醒攒着
    "menu_priority": {},           # 右键第一层泡泡的优先级，按名字配，大的在前：{"工作": 100, "专注": -10}
    "play": {
        "enabled": True,
        "idle_minutes": 30,
        "chance": 0.35,
        "cooldown_minutes": 60,
        "invite_seconds": 25,
        "chase_seconds": 45,
        "chase_ready": 3,          # 追鼠标开始前倒数几秒
        "freeze_seconds": 60,      # 木头人一局最多多久
        "ball_seconds": 90,        # 颠球最长多久
        "hide_rounds": 6,          # 捉迷藏一共探几次头
    },
}


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load():
    return _merge(DEFAULTS, load_json(CONFIG_PATH, {}) or {})


def minutes(cfg, key):
    """配置里的「HH:MM」（work_start / work_end）-> 一天里的第几分钟。「9:00」也认；写错了用默认值。"""
    for text in (cfg.get(key), DEFAULTS[key]):
        try:
            h, m = (int(v) for v in str(text).split(":"))
            return h * 60 + m
        except ValueError:
            continue
    return 0
