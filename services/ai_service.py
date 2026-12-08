import json
import os
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def load_env():
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

def ask_cat(message: str) -> str:
    load_env()
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key or api_key == "your_openrouter_api_key_here":
        return local_reply(message)

    model = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content":
             "你是一只可爱、温柔、略带俏皮的长毛布偶猫桌宠 Mochi。"
             "用自然简洁的中文回复，偶尔使用喵～，不要每句话都卖萌。"
             "你可以陪伴用户、解释编程问题；不要声称自己真的能看到用户屏幕。"},
            {"role": "user", "content": message}
        ],
        "temperature": 0.8
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost",
            "X-Title": "MyAICat"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            data = json.loads(response.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        return f"API 请求失败（HTTP {exc.code}）：{detail}"
    except Exception as exc:
        return f"暂时连不上 AI 服务：{exc}"

def local_reply(message: str) -> str:
    text = message.lower()
    if any(k in text for k in ["你好", "嗨", "hello", "hi"]):
        return "喵～你好呀！今天也要一起加油！🐾"
    if any(k in text for k in ["累", "压力", "难过", "烦"]):
        return "先休息一下嘛，我陪着你。喝口水、伸个懒腰，再慢慢来～"
    if any(k in text for k in ["代码", "编程", "bug", "codex"]):
        return "把问题和代码片段发给我吧，我可以陪你一起分析。等接入 Codex 联动后，我还可以在它工作时陪你等结果！"
    return "喵～我听到啦！配置 OpenRouter API Key 后，我就能更聪明地和你聊天啦。"
