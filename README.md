# desktop-pet 桌宠

一个蹲在 Windows 桌面右下角的小桌宠：会**替你的程序冒气泡提醒**、会**举牌要你处理事情**，
闲着时做小动作、四处溜达、偶尔邀请你一起玩，还有好感度 / 心情 / 体力。
自带一套 DeepSeek 社区同人形象「鲸鱼娘」皮肤。

纯 Python 标准库（tkinter），**不需要 pip install 任何东西**。

[English below](#english)

## 功能

- **提醒**：任何程序往本地端口发一行 JSON，她就冒气泡；点她看详情，右键「消息」能翻看最近 15 条。
- **举牌**：扩展可以让她举红牌 / 二维码牌，直到你处理完（比如"有任务分配给你，点我确认"）。
- **待机**：发呆、眨眼、伸懒腰、打哈欠、挥手、摸鱼、跳舞……隔一阵在「家」附近溜达：随机几个落脚点、走一段歇一下，走法（走、背手踱步、小跳、翻滚）和路线每段都不一样，偶尔横穿屏幕「路过」。
- **一起玩**：闲得久了会邀请你玩一局，也可以右键「游戏」主动开始。玩法是插件，可以自己加。现在有：
  - 追鼠标：她追你的鼠标
  - 捉迷藏：她从屏幕边探头，缩回去之前点到她算捉到
  - 木头人：她数数时偷偷靠近，回头时鼠标不许动，甩太快会被她听到
  - 猜拳：点泡泡出拳，三局两胜
  - 颠球：点球把它颠起来，别让它掉地上
- **好感度 / 心情 / 体力**：摸摸、喂饭、陪玩都会涨好感，好感越高解锁越多台词。只加分、不惩罚、不需要每天照顾。
- **聊天**（默认关）：右键「聊天」和她说话。可以接本机的 Claude Code，也可以在配置里直接填接口地址和 key（Anthropic 格式或 OpenAI 兼容格式，DeepSeek 之类都行）；能配多套（`profiles`），前一套出错自动换下一套，每套可以带自己的环境变量（`env`：代理地址、key、请求头），换接口不用改系统设置。聊天也是所有功能的入口：右键菜单里的功能她都能直接点（「打开盘面」「开半小时免打扰」），扩展登记的工具她会自己调、看了结果再回答（比如查行情、记待办），多步也行；问「这个怎么用」她照各功能的说明答。不会动你的文件。人设跟着皮肤走（鲸鱼娘的在 [`skins/whale/persona.md`](skins/whale/persona.md)），说话时还会参考她当前的好感、心情、体力和时间。她会记住聊过的事（你的称呼、在忙什么、喜欢什么，存在 `data/chat_memory.md`，可以随时改、删），回话时还会配上表情动作。配置写法见 [`deskpet/extensions/chat.py`](deskpet/extensions/chat.py) 开头。
- **右键泡泡菜单**：多层、自动分页、像素风图标。
- **云朵气泡**：蓝色云朵形状、白字，大小随文字自动收放，小尾巴指向她。
- **休息时间**：下班和周末她会睡觉（时间可配）。
- **免打扰**：有程序全屏（看视频、投屏、打游戏）时她自动藏起来；右键「免打扰」可以手动静音半小时到下班。免打扰期间不说话、不乱动，提醒先攒着，结束后再冒出来。
- **设置**：右键「设置」里「自启」开关开机自启（照现在的启动方式，`--ext-dir` 也会带上）、打开配置文件和数据目录。

## 快速开始

需要 Windows + Python 3.8 以上（自带 tkinter）。

```
git clone https://github.com/rtw67/whale_deskpet.git
cd whale_deskpet
pythonw pet.py          # 或者双击 pet.bat
```

- 左键拖动她换位置（会记住，那里就是她的「家」）；单击 = 处理当前这条，没事时 = 摸摸她；长按 = 看状态。
- 右键：消息、互动（玩 / 喂饭 / 状态）、扩展加的（聊天等）、免打扰、设置、归位、退出。顺序可以在 `config.json` 的 `menu_priority` 里按名字配优先级（大的在前，比如 `{"聊天": 10, "专注": -10}`），一页放不下自动翻页。
- 配置：复制 `config.example.json` 为 `config.json` 再改，存盘几秒内生效。运行数据在 `data/`。

## 给她发提醒

往 `127.0.0.1:47823` 发一行 UTF-8 JSON，发完就关：

```python
from deskpet.link import send
send({"title": "构建完成", "message": "主干 #123 通过", "seconds": 8})
```

不想依赖这个包也行，协议就是一行 JSON：

```python
import json, socket
with socket.create_connection(("127.0.0.1", 47823)) as s:
    s.sendall(json.dumps({"title": "下载完成"}, ensure_ascii=False).encode() + b"\n")
```

```powershell
$c = New-Object Net.Sockets.TcpClient("127.0.0.1", 47823)
$w = New-Object IO.StreamWriter($c.GetStream()); $w.WriteLine('{"title":"备份完成","seconds":5}'); $w.Close()
```

| 字段 | 说明 |
|---|---|
| `title` / `message` | 气泡上的字 |
| `seconds` | 几秒后气泡消失，`0` = 一直留着等你点（默认 30） |
| `sound` | `true` = 响一声 |
| `url` | 详情卡片上给一个「打开链接」按钮 |
| 其他字段 | 原样保留，点开时交给扩展处理 |

控制命令：`{"_cmd": "play"}` 让她发游玩邀请；`{"_cmd": "event", "name": "..."}` 记一个好感事件。
命令行测试：`python pet.py --say "你好"`、`python pet.py --play`。只连不发 = 探她在不在。

## 扩展

把你的程序真正"接"进来：写一个 `.py` 放进 `deskpet/extensions/`，或者放到任意目录、
用 `--ext-dir 目录` / `config.json` 的 `extension_dirs` 加载。可以：

- `poll(pet, now)` 每 3 秒看看外面的状态，`pet.set_sign(...)` / `pet.clear_sign(...)` 让她举牌 / 放下
- `on_message(pet, msg)` 收到提醒时接管（比如变成举牌）
- `on_open(pet, msg)` 点开提醒时用你自己的窗口打开
- `menu_items(pet)` 往右键菜单加泡泡（可以带子菜单、用皮肤里的图标）
- `chat_context(pet)` 聊天时告诉她一些情况（比如外面的天气、你今天的待办）
- `chat_actions(pet)` 聊天时她能用的工具：她在回复里写 `[[名字: 内容]]`，你的函数去做（比如记一条待办、查个数），返回的文字发回给她，她看了再接着回答；慢的标 `"bg": True` 放后台线程
- `chat_help(pet)` 这个扩展的功能说明，用户问「怎么用」时她照着答（不写就取模块说明第一段；右键菜单框架会自己列给她）
- 冒不要紧的话之前先看 `pet.quiet()`：免打扰中就先别说
- `setup(pet)` 里注册自己的好感事件、加台词
- 现成的工具：`pet.post` 冒能点开的气泡、`pet.run_bg` 后台联网、`card.single_panel` 开小面板、`deskpet.net` 走代理的 HTTPS

一个最小的扩展（每小时提醒喝水，点她 = 喝过了）：

```python
import time

NAME = "water"
_last = [time.time()]


def poll(pet, now):
    if now - _last[0] > 3600 and not pet.quiet():
        pet.set_sign("water", expr="alarm", text="该喝水啦", on_click=lambda: drank(pet))


def drank(pet):
    _last[0] = time.time()
    pet.clear_sign("water")
    pet.say("咕嘟咕嘟～", 3, fun=True)
```

完整约定见 [`deskpet/extensions/__init__.py`](deskpet/extensions/__init__.py)，内置的聊天扩展
[`chat.py`](deskpet/extensions/chat.py) 是个完整的例子。

**玩法**也是插件：在 `deskpet/play/` 加一个文件，约定见 [`deskpet/play/__init__.py`](deskpet/play/__init__.py)，
[`chase.py`](deskpet/play/chase.py) 是模板。

## 换皮肤

`config.json` 的 `skin` 指向一个目录，里面放 `<表情>_<序号>.png`（idle_1.png、walk_1.png……）
和菜单图标 `menu_<名字>.png`。缺的表情会退回 idle，整个目录没图就用程序画的像素团子。
用 `tools/slice_sheet.py` 可以把一整张精灵表切成这些小图，见 [`skins/whale/README.md`](skins/whale/README.md)。

## 授权

- 代码：[MIT](LICENSE)
- `skins/whale/` 里的鲸鱼娘图片：**CC BY-NC-SA 4.0**（署名、非商业、相同方式共享），
  DeepSeek 社区同人形象，与 DeepSeek 官方无关。署名和来源见 [`skins/whale/README.md`](skins/whale/README.md)。

---

<a id="english"></a>

# desktop-pet (English)

A little desktop pet that sits in the bottom-right corner of your Windows desktop. She **pops up
notifications for your programs**, **holds up a sign until you deal with something**, idles around
with little animations, wanders, occasionally invites you to play, and has affection / mood / energy.
Ships with a "whale girl" skin (DeepSeek community fan art).

Pure Python standard library (tkinter) — **no pip install needed**.

## Features

- **Notifications** — any program sends one line of JSON to a local port and she shows a speech bubble.
  Click her for details; right-click → Messages to browse the last 15.
- **Signs** — extensions can make her hold up a red "!" sign or a QR-code sign until you handle it.
- **Idle life** — blinking, stretching, yawning, waving, dancing…; she wanders near her home spot
  (walk, stroll with hands behind her back, hop, roll).
- **Play** — after a long idle stretch she may invite you to a game, or start one from the menu. Games are plugins:
  *chase the cursor*; *hide-and-seek* (she peeks in from a screen edge — click her before she ducks back);
  *red light, green light* (sneak up while she counts, freeze when she turns — flicking the mouse gets you heard);
  *rock-paper-scissors* (best of three via bubble buttons); *keepy-uppy* (click the ball to keep it in the air).
- **Affection / mood / energy** — petting, feeding and playing raise affection and unlock more lines.
  Positive only: no penalties, no daily chores.
- **Chat** (off by default) — right-click → Chat to talk to her, either through your local Claude Code
  or straight to an API set in the config (Anthropic or OpenAI-compatible format, e.g. DeepSeek).
  Chat only — no file access. The persona lives with the skin ([`skins/whale/persona.md`](skins/whale/persona.md))
  and her current affection / mood / energy / time of day are passed along.
  She remembers what you talked about (how to call you, what you're up to, what you like — kept in
  `data/chat_memory.md`, edit or delete it any time) and acts out her replies with expressions. See the top of [`deskpet/extensions/chat.py`](deskpet/extensions/chat.py).
- **Bubble menu** — multi-level, auto-paginated, pixel-art icons.
- **Cloud speech bubbles** — blue cloud shape with white text, sized to the text, with a little tail pointing at her.
- **Rest hours** — she sleeps outside working hours and on weekends (configurable).
- **Do not disturb** — she hides while another program is fullscreen (video, presenting, games);
  right-click → Do not disturb to mute her for a while. Notifications are held and shown afterwards.
- **Settings** — right-click → Settings: start with Windows (reuses the current launch, `--ext-dir` included),
  open the config file or the data folder.

## Quick start

Windows + Python 3.8+ (with tkinter).

```
git clone https://github.com/rtw67/whale_deskpet.git
cd whale_deskpet
pythonw pet.py          # or double-click pet.bat
```

Drag her to move (that spot becomes her home). Click = handle the current item / pet her. Long-press = status card.
Right-click for the menu (reorder it with `menu_priority` in `config.json`, e.g. `{"Chat": 10}` by label — higher comes first;
overflow goes to the next page). Copy `config.example.json` to `config.json` to configure; runtime data lives in `data/`.

## Sending notifications

Send one line of UTF-8 JSON to `127.0.0.1:47823`, then close the connection:

```python
from deskpet.link import send
send({"title": "Build finished", "message": "main #123 passed", "seconds": 8})
```

Fields: `title`, `message`, `seconds` (0 = stay until clicked, default 30), `sound`, `url`;
extra fields are passed to extensions when the message is opened.
Commands: `{"_cmd": "play"}`, `{"_cmd": "event", "name": "..."}`.
CLI: `python pet.py --say "hello"`, `python pet.py --play`. Connecting without sending = liveness probe.

## Extensions

Drop a `.py` into `deskpet/extensions/`, or load a directory with `--ext-dir DIR` / `extension_dirs`
in `config.json`. Hooks (all optional): `setup`, `poll` (every 3 s; use `pet.set_sign` / `pet.clear_sign`),
`on_message`, `on_open`, `on_event`, `menu_items`, `chat_context` (tell her things while chatting),
`chat_actions` (tools she can call from chat via `[[tag: text]]`; the result goes back to her, so she can chain steps),
`chat_help` (a short feature guide she uses when asked how things work). From chat she can also click any right-click menu item. Check `pet.quiet()` before small talk.
Helpers: `pet.post` (clickable bubbles), `pet.run_bg` (background work), `card.single_panel`, `deskpet.net`
(HTTPS through a proxy). See [`deskpet/extensions/__init__.py`](deskpet/extensions/__init__.py); the built-in
[`chat.py`](deskpet/extensions/chat.py) is a full example. Games live in `deskpet/play/` — see
[`deskpet/play/__init__.py`](deskpet/play/__init__.py).

## Skins

Point `skin` in `config.json` at a directory of `<expression>_<n>.png` frames and `menu_<name>.png` icons.
`tools/slice_sheet.py` slices a whole sprite sheet into frames (stdlib only). See
[`skins/whale/README.md`](skins/whale/README.md).

## License

- Code: [MIT](LICENSE)
- Whale-girl artwork in `skins/whale/`: **CC BY-NC-SA 4.0**. Fan art of a DeepSeek community character;
  not affiliated with or endorsed by DeepSeek. Credits in [`skins/whale/README.md`](skins/whale/README.md).
