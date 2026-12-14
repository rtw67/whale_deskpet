# -*- coding: utf-8 -*-
"""小窗口：右键「状态」的状态卡片、提醒的详情卡片、给扩展用的小面板，以及画云朵气泡。

点卡片收起；状态卡片 10 秒后自己收起。
"""

from datetime import date

import tkinter as tk

from deskpet.theme import (BG, BORDER, BTN2_BG, BTN_BG, BTN_FG, BUBBLE, BUBBLE_EDGE, BUBBLE_HINT,
                           BUBBLE_TEXT, DETAIL_FG, FONT, MSG_FG, TITLE_FG, TRACK)
from deskpet.util import data_path, load_json, save_json

# 每根条一个颜色；条旁边都写着名字和数值，颜色不是唯一的区分方式
AFFECTION = "#e87ba4"
MOOD = "#eda100"
ENERGY = "#1baf7a"
BAR_W = 150

# 云朵气泡的颜色（老名字，扩展可能在用）
CLOUD, CLOUD_EDGE, CLOUD_TEXT, CLOUD_HINT = BUBBLE, BUBBLE_EDGE, BUBBLE_TEXT, BUBBLE_HINT


def overlay_window(parent, key=None, border=None):
    """无边框、置顶的小窗口。key：抠透明的颜色（窗口里这个颜色的地方透明）；border：描边色（窗口底色）。"""
    w = tk.Toplevel(parent)
    w.overrideredirect(True)
    w.attributes("-topmost", True)
    if key:
        w.configure(bg=key)
        w.wm_attributes("-transparentcolor", key)
    elif border:
        w.configure(bg=border)
    return w


def place_near(pet, win):
    """把一个窗口摆在她旁边：她在右半边就放左边，底边和她的脚齐平。"""
    win.update_idletasks()
    cw, ch = win.winfo_reqwidth(), win.winfo_reqheight()
    x, y = pet.root.winfo_x(), pet.root.winfo_y()
    cx = x - cw - 8 if x > pet.sw // 2 else x + pet.cw + 8
    cy = max(min(y + pet.ch - ch, pet.sh - ch - 50), 4)
    win.geometry("+%d+%d" % (max(cx, 4), cy))


def _card(pet):
    """带描边的卡片窗口，返回 (窗口, 内容区)；点 / 调 close 收起。"""
    win = overlay_window(pet.root, border=BORDER)
    card = tk.Frame(win, bg=BG)
    card.pack(padx=2, pady=2)
    return win, card


def _closer(win):
    def close(e=None):
        if win.winfo_exists():
            win.destroy()
    return close


# ---------------------------------------------------------------------- 状态卡片
def show_card(pet):
    s = pet.stats
    lv, title, start, nxt = s.level()
    win, card = _card(pet)

    days = (date.today() - date.fromisoformat(s.first_seen)).days + 1
    tk.Label(card, text="状态", bg=BG, fg=TITLE_FG,
             font=(FONT, 11, "bold")).pack(anchor="w", padx=14, pady=(12, 0))
    tk.Label(card, text="%s · Lv.%d %s · 认识第 %d 天"
             % (pet.cfg.get("name", "鲸鱼娘"), lv, title, days),
             bg=BG, fg=DETAIL_FG, font=(FONT, 8)).pack(anchor="w", padx=14, pady=(0, 8))

    if nxt:
        frac = (s.affection - start) / float(nxt - start)
        aff_text = "%d / %d" % (s.affection, nxt)
    else:
        frac, aff_text = 1.0, "%d（满级）" % s.affection
    _bar(card, "好感", frac, aff_text, AFFECTION)
    _bar(card, "心情", s.mood / 100, "%d %s" % (s.mood, s.mood_word()), MOOD)
    _bar(card, "体力", s.energy / 100, "%d %s" % (s.energy, s.energy_word()), ENERGY)

    today = "今天：摸摸 %d 次 · 陪玩 %d 局 · 喂饭 %d 次" % (
        s.today("pet"), s.today("play_done"), s.today("feed"))
    tk.Label(card, text=today, bg=BG, fg=DETAIL_FG, font=(FONT, 8)
             ).pack(anchor="w", padx=14, pady=(8, 2))
    if nxt:
        hint = "再涨 %d 点好感升到「%s」" % (nxt - s.affection, _next_title(lv))
    else:
        hint = "已经是最高等级啦"
    tk.Label(card, text=hint, bg=BG, fg=DETAIL_FG, font=(FONT, 8)
             ).pack(anchor="w", padx=14, pady=(0, 12))
    place_near(pet, win)

    close = _closer(win)
    for w in [win, card] + list(card.winfo_children()):
        w.bind("<Button-1>", close)
    win.after(10000, close)
    return win


def _next_title(lv):
    from deskpet.stats import LEVELS
    return LEVELS[lv][1] if lv < len(LEVELS) else ""


def _bar(parent, name, frac, text, color):
    row = tk.Frame(parent, bg=BG)
    row.pack(fill="x", padx=14, pady=3)
    tk.Label(row, text=name, bg=BG, fg=MSG_FG, font=(FONT, 9), width=4,
             anchor="w").pack(side="left")
    c = tk.Canvas(row, width=BAR_W, height=10, bg=BG, highlightthickness=0)
    c.pack(side="left", padx=(2, 8))
    c.create_rectangle(0, 2, BAR_W, 9, fill=TRACK, width=0)
    fill = max(0, min(1, frac)) * BAR_W
    if fill > 0:
        c.create_rectangle(0, 2, fill, 9, fill=color, width=0)
    tk.Label(row, text=text, bg=BG, fg=DETAIL_FG, font=(FONT, 8)).pack(side="left")


# ---------------------------------------------------------------------- 详情卡片
def show_detail(pet, msg):
    """点开一条提醒、又没有扩展接管时：一张卡片显示标题和正文，有 url 就给个打开按钮。"""
    import webbrowser
    win, card = _card(pet)
    tk.Label(card, text=msg.get("title") or "", bg=BG, fg=TITLE_FG, font=(FONT, 10, "bold"),
             wraplength=320, justify="left", anchor="w").pack(fill="x", padx=14, pady=(12, 4))
    body = (msg.get("message") or "").strip()
    if body:
        tk.Label(card, text=body, bg=BG, fg=MSG_FG, font=(FONT, 9), wraplength=320,
                 justify="left", anchor="w").pack(fill="x", padx=14)
    row = tk.Frame(card, bg=BG)
    row.pack(fill="x", padx=14, pady=(10, 12))
    close = _closer(win)
    if msg.get("url"):
        tk.Button(row, text="打开链接", bg=BTN_BG, fg=BTN_FG, relief="flat", bd=0,
                  padx=10, pady=2, font=(FONT, 9), cursor="hand2",
                  command=lambda: (webbrowser.open(msg["url"]), close())).pack(side="left")
    tk.Button(row, text="关闭", bg=BTN2_BG, fg=MSG_FG, relief="flat", bd=0, padx=10, pady=2,
              font=(FONT, 9), cursor="hand2", command=close).pack(side="right")
    place_near(pet, win)
    return win


# ---------------------------------------------------------------------- 给扩展用的面板
def panel(pet, title, on_close):
    """无边框的小面板（聊天、跑代码用）：标题栏能拖，右上角 ×。返回 (窗口, 内容区, 标题栏)。

    标题栏右边还能再 pack(side="right") 别的小按钮。
    """
    top = overlay_window(pet.root, border=BORDER)
    body = tk.Frame(top, bg=BG)
    body.pack(padx=2, pady=2, fill="both", expand=True)
    head = tk.Frame(body, bg=BG, cursor="fleur")
    head.pack(fill="x", padx=10, pady=(8, 4))
    lbl = tk.Label(head, text=title, bg=BG, fg=TITLE_FG, font=(FONT, 10, "bold"), cursor="fleur")
    lbl.pack(side="left")
    x = tk.Label(head, text="×", bg=BG, fg=DETAIL_FG, font=(FONT, 12), cursor="hand2")
    x.pack(side="right")
    x.bind("<Button-1>", lambda e: on_close())
    # 整个标题栏都能拖（标题、右边的空白；链接和 × 除外），不用非点在字上
    drag = {}

    def grab(e):
        drag["x"], drag["y"] = e.x_root - top.winfo_x(), e.y_root - top.winfo_y()

    def move(e):
        if "x" in drag:
            top.geometry("+%d+%d" % (e.x_root - drag["x"], e.y_root - drag["y"]))

    for w in (head, lbl):
        w.bind("<ButtonPress-1>", grab)
        w.bind("<B1-Motion>", move)
        w.bind("<ButtonRelease-1>", lambda e: drag.clear())
    return top, body, head


def link(parent, text, cb):
    """标题栏上的小字按钮。"""
    b = tk.Label(parent, text=text, bg=BG, fg=DETAIL_FG, font=(FONT, 8), cursor="hand2")
    b.pack(side="right", padx=8)
    b.bind("<Button-1>", lambda e: cb())
    return b


_panels = {}
_panel_pos = None
PANEL_POS = "panel_pos.json"       # 每个面板最后一次被拖到的位置


def _pos_store():
    """{key: [x, y]}，存在 data/panel_pos.json（扩展的面板和框架的卡片共用）。"""
    global _panel_pos
    if _panel_pos is None:
        _panel_pos = load_json(data_path(PANEL_POS), {}) or {}
    return _panel_pos


def _remember_pos(key, top):
    p = _pos_store()
    p[key] = [top.winfo_x(), top.winfo_y()]
    save_json(data_path(PANEL_POS), p)


def _saved_pos(pet, key):
    """上次的位置；太靠屏幕外（换了分辨率之类）就当没有。"""
    xy = _pos_store().get(key)
    if not isinstance(xy, list) or len(xy) != 2 or not all(isinstance(v, int) for v in xy):
        return None
    x = min(max(xy[0], -60), pet.sw - 80)
    y = min(max(xy[1], 0), pet.sh - 60)
    return x, y


def single_panel(pet, key, title, build, on_close=None):
    """同一个 key 只开一个的面板：已经开着就提到最前面，返回 None；
    没开就建一个（标题栏能拖、× 和 Esc 关）、调 build(top, body, head) 填内容、
    摆到上次拖到的位置（没拖过就摆在她旁边），返回 top。

        def build(top, body, head):
            link(head, "刷新", ...)
            ...
        single_panel(pet, "my-panel", "标题", build)

    on_close：关窗口时调（清理扩展自己记的状态）。
    """
    old = _panels.get(key)
    if old is not None and old.winfo_exists():
        old.deiconify()
        old.lift()
        return None

    saved = _saved_pos(pet, key)
    timer = [None]

    def close():
        if timer[0]:
            top.after_cancel(timer[0])
        _remember_pos(key, top)
        _panels.pop(key, None)
        if on_close:
            on_close()
        if top.winfo_exists():
            top.destroy()

    top, body, head = panel(pet, title, close)
    top.bind("<Escape>", lambda e: close())
    _panels[key] = top
    build(top, body, head)
    if saved:
        top.geometry("+%d+%d" % saved)
    else:
        place_near(pet, top)

    def moved(e=None):
        """拖动 / 改大小之后停一下再存，别每挪一像素就写一次文件。"""
        if timer[0]:
            top.after_cancel(timer[0])
        timer[0] = top.after(400, lambda: _remember_pos(key, top))

    top.bind("<Configure>", moved)
    return top


def panel_alive(key):
    """single_panel 开的这个面板还在不在。"""
    old = _panels.get(key)
    return old is not None and old.winfo_exists()


# ---------------------------------------------------------------------- 云朵气泡
def cloud(canvas, x0, y0, x1, y1, tail=None, fill=None, outline=None, width=2):
    """在画布上画一朵云：用一圈鼓包当遮罩，拼出一整朵（描边在下面一层，先画大的深色再画小的）。

    tail: 尾巴尖的位置 (x, y)；None 就不画尾巴。fill / outline 默认用主题色（调用时才取，皮肤能改）。
    """
    fill, outline = fill or BUBBLE, outline or BUBBLE_EDGE
    w, h = x1 - x0, y1 - y0
    r = max(min(h / 2.0, 26), 14)                 # 鼓包别太大，不然云朵变成几个大圆
    bumps = []
    n = max(4, int(w / (r * 1.15)))
    for i in range(n + 1):                       # 上下两排鼓包交错，边缘看起来是瓣状的
        cx = x0 + r + (w - 2 * r) * (i / float(n))
        bumps.append((cx, y0 + r * 0.62, r * 0.78))
        if i < n:
            bumps.append((x0 + r + (w - 2 * r) * ((i + 0.5) / n), y0 + h - r * 0.62, r * 0.82))
    # 两头各一个圆，把左右封住
    bumps += [(x0 + r * 0.75, y0 + h / 2, h / 2 - 2), (x1 - r * 0.75, y0 + h / 2, h / 2 - 2)]
    if tail:
        bumps.append((tail[0], tail[1], 7))

    def draw(grow, color):
        items = []
        for cx, cy, rr in bumps:
            items.append(canvas.create_oval(cx - rr - grow, cy - rr - grow,
                                            cx + rr + grow, cy + rr + grow,
                                            fill=color, outline=""))
        return items

    draw(width, outline)                         # 先画大一圈的描边色
    return draw(0, fill)                         # 再画本体
