"""感知用户状态（基础版，不需要戒指）：
- 读取系统的“键鼠空闲时间”，判断你是在用电脑还是离开了；
- 连续使用超过设定时长 → 久坐提醒；离开超过休息时长 → 计时清零，回来时欢迎你；
- 超过下班时间还在用电脑 → 每天提醒一次。
接入 AI 戒指后，可以用戒指的活动、HRV 数据替换这里的估算。
"""
import ctypes
import platform
import re
import shutil
import subprocess
import time
from datetime import datetime
from PySide6.QtCore import QObject, QTimer, Signal

SYSTEM = platform.system()


def system_idle_seconds():
    """返回键鼠空闲秒数；拿不到时返回 None。"""
    try:
        if SYSTEM == "Darwin":
            out = subprocess.run(["ioreg", "-c", "IOHIDSystem"], capture_output=True, text=True, timeout=3).stdout
            m = re.search(r'"HIDIdleTime" = (\d+)', out)
            return int(m.group(1)) / 1e9 if m else None
        if SYSTEM == "Windows":
            class LASTINPUTINFO(ctypes.Structure):
                _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
            info = LASTINPUTINFO(); info.cbSize = ctypes.sizeof(info)
            if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
                return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) / 1000
            return None
        if shutil.which("xprintidle"):
            out = subprocess.run(["xprintidle"], capture_output=True, text=True, timeout=3).stdout
            return int(out.strip()) / 1000
    except Exception:
        return None
    return None


class ActivityMonitor(QObject):
    sit_too_long = Signal(int)     # 已连续使用的分钟数
    went_away = Signal()           # 用户离开电脑
    came_back = Signal(int)        # 离开了多少分钟后回来
    overtime = Signal()            # 到了下班时间还在用电脑

    def __init__(self, settings, interval_ms=20_000, idle_fn=system_idle_seconds):
        super().__init__()
        self.s = settings
        self.idle_fn = idle_fn
        self.session_start = time.time()   # 本次连续使用的开始时间
        self.last_remind = 0.0
        self.away = False
        self.away_since = 0.0
        self.overtime_day = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(interval_ms)

    def reset_session(self, now=None):
        """用户响应了提醒（或刚休息过），重新计时。"""
        self.session_start = now or time.time()
        self.last_remind = 0.0

    def check(self, now=None):
        now = now or time.time()
        idle = self.idle_fn()
        brk = self.s["break_minutes"] * 60

        if idle is not None and idle >= brk:
            if not self.away:
                self.away, self.away_since = True, now - idle
                self.went_away.emit()
            return
        if self.away:
            self.away = False
            self.came_back.emit(int((now - self.away_since) / 60))
            self.reset_session(now)

        limit = self.s["sit_minutes"] * 60
        used = now - self.session_start
        # 首次超时提醒一次，之后如果还没起身，每 10 分钟再提醒
        if limit and used >= limit and now - self.last_remind >= (600 if self.last_remind else 0):
            self.last_remind = now
            self.sit_too_long.emit(int(used / 60))

        d = datetime.fromtimestamp(now)
        if d.hour >= self.s["overtime_hour"] and self.overtime_day != d.date():
            self.overtime_day = d.date()
            self.overtime.emit()
