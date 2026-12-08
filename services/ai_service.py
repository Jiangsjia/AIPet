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


def _api_key():
    load_env()
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    return "" if key == "your_openrouter_api_key_here" else key


def persona(name="Mochi"):
    return (f"你是一只可爱、温柔、略带俏皮的长毛布偶猫桌宠，名字叫{name}，是用户上班时的工位搭子。"
            "用自然简洁的中文回复，偶尔使用喵～，不要每句话都卖萌。"
            "你可以陪伴用户、帮忙处理工作上的问题；不要声称自己真的能看到用户屏幕。")


def _chat(messages, temperature=0.8):
    """调用 OpenRouter；失败时抛出带中文说明的异常。"""
    model = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps({"model": model, "messages": messages, "temperature": temperature}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {_api_key()}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost",
            "X-Title": "MyAICat",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"API 请求失败（HTTP {exc.code}）：{detail}") from exc
    except Exception as exc:
        raise RuntimeError(f"暂时连不上 AI 服务：{exc}") from exc


def ask_cat(message: str, history=None, name="Mochi") -> str:
    """聊天。history 是之前的 [{"role":..., "content":...}]，最多带最近 10 条。"""
    if not _api_key():
        return local_reply(message)
    msgs = [{"role": "system", "content": persona(name)}] + list(history or [])[-10:]
    msgs.append({"role": "user", "content": message})
    try:
        return _chat(msgs)
    except RuntimeError as exc:
        return str(exc)


def summarize_file(filename: str, text: str, name="Mochi") -> str:
    """“吃文件”：总结成三个要点 + 一句待办建议。"""
    if not _api_key():
        return local_summary(filename, text)
    prompt = (f"用户把文件《{filename}》喂给了你。请用中文输出：\n"
              "1. 三条最重要的要点（每条一句话）\n"
              "2. 一条建议的下一步行动\n"
              "开头用一句很短的猫咪口吻（比如“嚼完啦～”），后面保持清楚专业，不要编造文件里没有的内容。\n\n"
              f"文件内容：\n{text}")
    return _chat([{"role": "system", "content": persona(name)}, {"role": "user", "content": prompt}], 0.4)


def local_summary(filename: str, text: str) -> str:
    lines = [l.strip() for l in text.splitlines() if len(l.strip()) > 6][:3]
    body = "\n".join(f"• {l[:60]}" for l in lines) or "• （没读到太多文字）"
    return (f"嚼完《{filename}》啦～现在没有配置 API Key，只能先给你看看开头几句：\n{body}\n"
            f"（共 {len(text)} 字。配置 OpenRouter API Key 后我就能真正帮你总结要点啦）")


def local_reply(message: str) -> str:
    text = message.lower()
    if any(k in text for k in ["你好", "嗨", "hello", "hi"]):
        return "喵～你好呀！今天也要一起加油！🐾"
    if any(k in text for k in ["累", "压力", "难过", "烦"]):
        return "先休息一下嘛，我陪着你。喝口水、伸个懒腰，再慢慢来～"
    if any(k in text for k in ["代码", "编程", "bug", "codex"]):
        return "把问题和代码片段发给我吧，我可以陪你一起分析。"
    return "喵～我听到啦！配置 OpenRouter API Key 后，我就能更聪明地和你聊天啦。"
