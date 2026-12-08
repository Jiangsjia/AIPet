# AIPet 桌宠

这是一个可在本地运行的桌面猫咪原型。当前版本包含：
- 透明背景、置顶显示的猫咪桌宠
- 鼠标拖动
- 左键打开聊天窗口
- 右键菜单、摸摸头提示、隐藏和退出
- OpenRouter AI 对话接口（没有 API Key 时使用本地演示回复）

## 1. 环境要求

建议 Python 3.11 或 3.12

```bash
cd AIPet
python3 --version
```

## 2. 创建虚拟环境并安装依赖

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 3. 配置 AI（可选）

```bash
cp .env.example .env
```

打开 `.env`，填入你自己的 OpenRouter API Key：

```env
OPENROUTER_API_KEY=你的_API_Key
OPENROUTER_MODEL=model-name
```

注意：API Key 只保存在本机 `.env` 文件中，不要把它发给别人，也不要上传到 GitHub。
没有配置 Key 也能启动桌。

## 4. 启动桌宠

```bash
python main.py
```

- 左键点击猫咪：打开聊天窗口
- 按住左键拖动：移动猫咪
- 右键点击：打开菜单
- 菜单中可以摸摸头、隐藏或退出

## 5. macOS 常见问题

### 首次启动提示安全限制
这是本地 Python 脚本，不是签名的 `.app`。请从终端启动。如果 macOS 弹出权限提示，确认允许你使用的终端/Python。

### 退出
右键猫咪，选择“退出”；或在启动它的终端按 `Control + C`。

## 6. 当前版本边界

目前这是可运行的桌宠 MVP，不是完整的 Codex 实时联动版：
- Codex 状态监控尚未连接。
- 目前猫咪只有待机形象和轻微浮动效果；贴图参考表在 `assets/cat/sprite_sheet_reference.png`。
- 聊天记录暂未持久化到数据库。
- 尚未打包成可双击安装的 macOS `.app`。
