# -*- coding: utf-8 -*-
"""界面配色和字体。"""

BG = "#1f2430"
BORDER = "#3d4757"
TITLE_FG = "#ffd166"
MSG_FG = "#e8eaed"
DETAIL_FG = "#b9c0cc"
BTN_BG = "#3b82f6"
BTN_FG = "#ffffff"
BTN2_BG = "#39415a"
TRACK = "#2a3040"          # 进度条底槽、输入框底色
FONT = "Microsoft YaHei UI"

# 云朵气泡和右键泡泡：和她头发同一个色系
BUBBLE = "#2f7fd6"
BUBBLE_EDGE = "#d4ebff"
BUBBLE_TEXT = "#ffffff"
BUBBLE_HINT = "#dcecff"

KEY = "#ff00ff"            # 抠透明用的颜色：窗口里这个颜色的地方是透明的


def apply_skin(colors):
    """皮肤 skin.json 的 colors：{"BUBBLE": "#..", "BUBBLE_HOVER": "#..", ...}。
    把 deskpet 各模块里同名的颜色常量都换掉（各模块是 from theme import 进去的，只改这里不够）。启动时、建窗口之前调。"""
    import sys
    for name, value in (colors or {}).items():
        for mod in list(sys.modules.values()):
            if getattr(mod, "__name__", "").startswith("deskpet") and isinstance(getattr(mod, name, None), str):
                setattr(mod, name, value)
