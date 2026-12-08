# AIPet 桌宠 · AI+搭子

一只住在电脑桌面上的布偶猫工位搭子。基础版不需要任何硬件，装上就能用；之后接入 AI 戒指、天翼看家可以解锁更多能力。

## 功能（基础版）

- **19 个动作**：待机、眨眼、开心、好奇、久坐提醒、伸懒腰、睡觉、吃文件、累了、走动、躲起来、吓一跳、伤心、烦躁、哼歌、撒花、纸箱里睡觉、认真工作、玩毛线球。所有动作都由 `assets/cat/cat_idle.png` 这一张形象图拆层合成，比例和花纹每一帧都一致。
- **摸摸头**：单击猫咪，它会开心地蹦。
- **聊天**：双击猫咪打开聊天窗口（接 OpenRouter，没有 Key 时用本地演示回复）。
- **拖文件喂食**：把 txt、md、docx、pptx、csv 或代码文件拖到猫咪身上，它会“吃掉”文件，在聊天窗口里给出三条要点和一条下一步建议。
- **久坐提醒**：根据系统的键鼠空闲时间判断你是否一直在用电脑，连续使用超过设定时长（默认 45 分钟）就跳起来提醒你。单击它表示“知道啦”；你离开电脑超过 5 分钟会自动重新计时。
- **离开 / 回来**：你离开电脑时它会睡觉，回来时欢迎你。
- **加班提醒**：每天过了 19 点还在用电脑，会提醒你下班（只提醒一次）。
- **开会躲起来**：右键 → 开会躲起来，它会沉下去消失；可以设 30 分钟 / 1 小时后自己回来，或者点菜单栏图标叫它出来。
- **存在感三档**：安静陪伴（只眨眼，只说提醒类的话）/ 适度互动（默认，偶尔做小动作）/ 活泼粘人（经常玩耍、溜达、搭话）。右键还有“安静一小时”。
- **拖动**：拎着它走时，身体会绕你抓住的位置像钟摆一样晃，松手落地会压扁再弹回来；位置会被记住。
- **悬停**：鼠标在它身上停一会儿，它会好奇地看看你（安静档不会）。

设置保存在 `~/.aipet/settings.json`。

## 运行

建议 Python 3.11 或 3.12。

```bash
cd AIPet
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### 配置 AI（可选）

```bash
cp .env.example .env
```

在 `.env` 里填入 OpenRouter API Key：

```env
OPENROUTER_API_KEY=你的_API_Key
OPENROUTER_MODEL=openai/gpt-4o-mini
```

`.env` 已经在 `.gitignore` 里，不会被提交。

## 操作

| 操作 | 效果 |
|---|---|
| 单击 | 摸摸头；在它提醒你起身时单击 = 知道啦 |
| 双击 | 打开聊天窗口 |
| 按住拖动 | 移动位置 |
| 把文件拖到它身上 | 吃文件、生成总结 |
| 右键 | 做个动作、开会躲起来、安静一小时、设置（存在感、气泡、久坐提醒间隔、大小）、退出 |

## 目录

```
main.py
core/
  sprite.py      精灵图加载与切帧
  activity.py    键鼠空闲检测、久坐 / 离开 / 加班判断
  files.py       读取拖进来的文件文字
  settings.py    用户设置
  worker.py      后台线程，调 AI 时界面不卡
  reactions.py   语义事件 → 动作（working / success / failed / thinking / sleeping），以后接 Codex、TeleAgent、戒指都从这里调
services/ai_service.py   聊天和文件总结（OpenRouter）
ui/
  pet_window.py  桌宠窗口、动作状态机、菜单、托盘
  bubble.py      说话气泡
  chat_window.py 聊天窗口
assets/cat/
  cat_idle.png             形象原图
  sprites/spritesheet.webp 19 个动作的精灵图（每格 320x320）
  sprites/pet.json         每个动作的行号、帧数、帧率、是否循环
tools/sprite_gen/          精灵图生成脚本
```

## 换形象 / 调动作

```bash
cd tools/sprite_gen
pip install pillow numpy opencv-python
python gen.py            # 生成 out/spritesheet.webp 和 out/pet.json，复制到 assets/cat/sprites/
python export_codex.py   # 可选：导出 Codex 桌宠格式
```

换成另一只猫：把透明背景、正面坐姿的形象图替换为 `src.png`，再在 `parts.py` 里改眼睛坐标 `EYES`、尾巴区域和头部分界线。

## macOS 说明

- 久坐检测读取的是系统的键鼠空闲时间（`ioreg`），不需要额外权限。
- 首次启动如果弹出安全提示，允许你使用的终端 / Python 即可。
- 退出：右键猫咪 → 退出，或在菜单栏图标里退出。

## 下一步

- 接入 AI 戒指：用真实的活动和 HRV 数据替换 `core/activity.py` 里的估算，压力高时触发安抚动作。
- 首次见面 3 个问题（存在感、提醒语气、要不要说话）完成初始化。
- 自适应打扰度：用户经常忽略某类提醒时，自动降低频率。
- 补充侧身、趴着、蜷睡等姿势图，扩展走路、趴睡、翻肚皮等动作。
