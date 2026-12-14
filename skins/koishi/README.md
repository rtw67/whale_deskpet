# 恋恋皮肤 / Koishi skin

## 授权 / License

本目录下的所有图片（`*.png` 以及 `source/` 里的原图）按
**[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)** 授权：
可以转载、修改，但必须**署名**、**不能商用**、衍生作品要用**相同的授权**。
这和仓库代码的 MIT 授权是分开的。

All images in this directory (`*.png` and the original sheets in `source/`) are licensed under
**[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)**:
attribution required, non-commercial only, share-alike. This is separate from the MIT license of the code.

## 署名 / Credits

**东方 Project 二次创作（同人）**：形象是《东方 Project》的角色**古明地恋（古明地こいし / Koishi Komeiji）**，
原作 © 上海爱丽丝幻乐团（ZUN）。按[东方 Project 同人创作指引](https://touhou-project.news/guideline/)做的非商业同人，
**不是官方作品**，没有使用任何游戏原始素材。

This is a non-commercial **Touhou Project fan work** of Koishi Komeiji (© Team Shanghai Alice / ZUN),
made under the [Touhou Project fan-work guidelines](https://touhou-project.news/guidelines_en/).
It is not official and uses no assets from the games.

- Q 版造型参考 / Chibi design reference：moriforest1040 的插画（[pixiv 129030581](https://www.pixiv.net/artworks/129030581)）
- 精灵表由 AI 绘图工具参照上面的造型生成，再用 `tools/slice_sheet.py` 切成各个动作。
  参考插画本身没有放进本仓库。

The sprite sheets were generated with an AI image tool using the illustration above as a design reference,
then sliced with `tools/slice_sheet.py`. The reference illustration itself is not included in this repository.

## skin.json

```json
{"name": "恋恋", "icon_fill": "#3FB8A8", "icon_line": "#165048", "menu_radius": 132, "menu_span": 170,
 "colors": {"BUBBLE": "#23857A", "BUBBLE_EDGE": "#d2f4ee", "BUBBLE_HINT": "#d6f5ef",
            "BUBBLE_HOVER": "#35A595", "SHINE": "#c4f0e8"},
 "moves": {"roll": null,
           "spin": {"speed": 1.2, "frames": ["spin"], "mode": "walk", "rate": 1, "after": "dizzy"}}}
```

- `name`：她叫什么（`config.json` 里没写 `name` 时用它，设置 →「皮肤」列表里也显示它）
- `icon_fill` / `icon_line`：右键菜单的图标泡泡换成这个配色（填充 / 描边）。皮肤自己不用带图标：
  缺的图标用默认皮肤（鲸鱼娘）的，扩展加的图标也一起换色；换好的图缓存在 `data/icon_tint/`
- `menu_radius` / `menu_span`：右键泡泡围成的弧离她多远、张开多少度（默认 160 / 140，是按鲸鱼娘调的）。
  半径改小时角度得跟着张大，否则一圈几个泡泡会叠在一起：间距 ≈ 半径 × 弧度的每格角度，
  要略大于泡泡直径（50）。这里是 132 像素 + 170°（间距 56，和默认一样）。写小了程序会按需要的角度放大并记日志
- `colors`：按名字换界面颜色（`deskpet/theme.py` 和 `deskpet/menu.py` 里的常量）：
  `BUBBLE` 说话气泡和文字泡泡的底色（上面是白字，别太浅）、`BUBBLE_EDGE` 描边、`BUBBLE_HINT` 气泡上的 ×、
  `BUBBLE_HOVER` 泡泡悬停、`SHINE` 泡泡高光
- `moves`：改这套皮肤的走法（走路 / 踱步 / 跳 / 转圈…），一趟溜达里每段随机挑一种。
  写 `null` 去掉内置的，写参数加新的；参数说明见 `deskpet/behavior.py` 的 `MOVES`。
  这里去掉「抱成球滚」（戴大帽子转图片很怪），加了个「原地转圈」`spin`（用 `spin_1..8` 的图，转完晕一下）。
  想让哪种走法多出现，在 `config.json` 的 `move_weights` 里调，比如 `{"walk": 3, "spin": 1}`。

`persona.md` 是聊天的人设（`{name}` 会换成名字），`config.json` 的 `chat.persona` / `persona_file` 优先。

## 文件 / Files

| 原图 `source/` | 切出来的 |
|---|---|
| `sheet_source.png` | 基础表情：idle blink talk alarm qr happy sleep eat oops |
| `walk_source.png` | 走路 / 踱步各 4 帧（原图朝左，镜像过）。第一版这些帧其实是同一个姿势平移，重新画成了真正迈步的 |
| `move_source.png` | 移动：hop（跳）roll（抱成球）dizzy（晕）；走路、踱步已改从 walk_source 切 |
| `actions_source.png` | 小动作：stretch yawn look wave fish sit dance dust |
| `peek_source.png` | 捉迷藏探头：peek_side（左边探头）、peek_top（顶上倒挂），各带一张 _oops |
| `spin_source.png` | 原地转圈：同一姿势 5 个角度，用 `source/spin_frames.py` 对齐、镜像成 `spin_1..spin_8`（在 skin.json 的 `moves` 里用它替掉了 roll） |
| `extra_source.png` | back（背影）、cover（捂眼数数）、rps_rock / rps_scissors / rps_paper（猜拳）、shy（害羞） |

原图都是透明底（AI 出的是品红底 #FF00FF，抠掉了：白底的话细绳圈住的白色抠不干净）。
`prop_ball.png` 是从鲸鱼娘皮肤复制的。重新切（`--align`：按下半身中线对齐各帧，不然连续动作会一帧跳回；探头图靠边，不加）：

```
python tools/slice_sheet.py skins/koishi/source/sheet_source.png --scale 3.2 --align
python tools/slice_sheet.py skins/koishi/source/walk_source.png --cols 4 --rows 2 --scale 3.95 --align --names walk_4,walk_3,walk_2,walk_1,stroll_4,stroll_3,stroll_2,stroll_1
python tools/slice_sheet.py skins/koishi/source/move_source.png --cols 4 --rows 3 --scale 3.0 --align --names=-,-,-,-,-,-,-,-,dizzy_1,roll_1,hop_2,hop_1
python tools/slice_sheet.py skins/koishi/source/actions_source.png --cols 4 --rows 3 --scale 3.2 --align --names stretch_1,yawn_1,look_1,wave_1,wave_2,fish_1,fish_2,sit_1,dance_1,dance_2,dust_1,dust_2
python tools/slice_sheet.py skins/koishi/source/peek_source.png --cols 3 --rows 2 --per-row --scale 4.4 --names peek_side_1,peek_side_2,peek_side_oops_1,peek_top_1,peek_top_2,peek_top_oops_1
python skins/koishi/source/spin_frames.py skins/koishi/source/spin_source.png skins/koishi
python tools/slice_sheet.py skins/koishi/source/extra_source.png --cols 3 --rows 2 --each --scale 3.8 --align --names back_1,cover_1,rps_rock_1,rps_scissors_1,rps_paper_1,shy_1
```
