"""用户设置：保存在 ~/.aipet/settings.json，重启后保留。"""
import json
from pathlib import Path

PATH = Path.home() / ".aipet" / "settings.json"

DEFAULTS = {
    "name": "Mochi",          # 宠物名字
    "size": 200,              # 显示大小（像素）
    "presence": "normal",     # 存在感：quiet 安静陪伴 / normal 适度互动 / lively 活泼粘人
    "bubbles": True,          # 是否用气泡说话
    "sit_minutes": 45,        # 连续使用多久提醒起身，0 表示关闭
    "break_minutes": 5,       # 离开电脑多久算“休息过了”
    "overtime_hour": 19,      # 几点以后算加班
    "pos": None,              # 上次的位置 [x, y]
}

PRESENCE_LABELS = {"quiet": "安静陪伴", "normal": "适度互动", "lively": "活泼粘人"}


class Settings(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        try:
            self.update(json.loads(PATH.read_text(encoding="utf-8")))
        except Exception:
            pass

    def set(self, key, value):
        self[key] = value
        self.save()

    def save(self):
        try:
            PATH.parent.mkdir(parents=True, exist_ok=True)
            PATH.write_text(json.dumps(self, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
