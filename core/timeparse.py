"""把一句中文待办拆成（事项, 时间）。纯本地规则，不需要联网。

支持的说法（可以混用）：
- 相对时间：30分钟后、半小时后、两个半小时后、1小时后
- 日期：今天 / 今晚 / 明天 / 后天 / 大后天、周五 / 星期五 / 礼拜五 / 下周一、12月20日 / 12-20 / 12/20
- 时刻：下午3点、上午10点半、晚上8点15、15:30、3点、中午、晚上、下班前
- “前”表示截止：周五前交报告 → 周五 18:00
没写时间：返回 None，作为普通待办（不提醒）。
"""
import re
from datetime import datetime, timedelta

CN = {"零": 0, "〇": 0, "一": 1, "两": 2, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
WEEK = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6, "1": 0, "2": 1, "3": 2, "4": 3, "5": 4, "6": 5, "7": 6}
NUM = r"[0-9零〇一二两三四五六七八九十]+"
END_OF_DAY = 18          # “前 / 下班前”的默认时刻
DEFAULT_HOUR = 9         # 只说了哪天、没说几点


def cn_num(s):
    """中文或阿拉伯数字 → int（支持到九十九）。"""
    if s is None:
        return None
    if s.isdigit():
        return int(s)
    if "十" in s:
        a, _, b = s.partition("十")
        return (CN.get(a, 1) if a else 1) * 10 + (CN.get(b, 0) if b else 0)
    v = 0
    for ch in s:
        v = v * 10 + CN.get(ch, 0)
    return v


def parse(text, now=None):
    """返回 (标题, datetime 或 None)。"""
    now = now or datetime.now()
    t = text.strip()
    used = []                      # 被识别成时间的片段，最后从标题里去掉

    def take(m):
        used.append(m.group(0))
        return m

    # ---------- 相对时间：N分钟后 / N小时后 / 半小时后 ----------
    m = re.search(rf"({NUM})?(个)?(半)?(小时|钟头|分钟|分)(以)?后", t)
    if m and (m.group(1) or m.group(3)):
        take(m)
        n = cn_num(m.group(1)) or 0
        unit = m.group(4)
        if unit in ("小时", "钟头"):
            delta = timedelta(hours=n + (0.5 if m.group(3) else 0))
        else:
            delta = timedelta(minutes=n)
        return _title(t, used), (now + delta).replace(second=0, microsecond=0)

    day = None
    deadline = False

    # ---------- 日期 ----------
    m = re.search(r"(大后天|后天|明天|明早|明晚|今天|今早|今晚|今儿|明儿)", t)
    if m:
        take(m)
        w = m.group(1)
        offset = {"大后天": 3, "后天": 2, "明天": 1, "明早": 1, "明晚": 1, "明儿": 1}.get(w, 0)
        day = (now + timedelta(days=offset)).date()
        if w in ("今晚", "明晚"):
            t = t.replace(w, w + "晚上", 1); used.append(w)
        if w in ("今早", "明早"):
            t = t.replace(w, w + "早上", 1); used.append(w)
    m = re.search(r"(下下|下个?|这个?|本)?(周|星期|礼拜)([一二三四五六日天1-7])", t)
    if m and day is None:
        take(m)
        target = WEEK[m.group(3)]
        prefix = m.group(1) or ""
        cur = now.weekday()
        if prefix.startswith("下下"):
            delta = 7 - cur + target + 7
        elif prefix.startswith("下"):
            delta = 7 - cur + target
        else:
            delta = target - cur
            if delta < 0 and not prefix:          # “周一”已经过了 → 下周一
                delta += 7
        day = (now + timedelta(days=delta)).date()
    m = re.search(r"(\d{1,2})\s*(?:月|/|-|\.)\s*(\d{1,2})\s*[日号]?", t)
    if m and day is None and not re.match(r"\d{1,2}:\d", m.group(0)):
        mo, d = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            take(m)
            y = now.year
            try:
                cand = datetime(y, mo, d).date()
                if cand < now.date() - timedelta(days=1):
                    cand = datetime(y + 1, mo, d).date()
                day = cand
            except ValueError:
                pass

    # ---------- 时刻 ----------
    period = None
    m = re.search(r"(凌晨|早上|早晨|上午|中午|下午|傍晚|晚上|夜里|今早早上|明早早上|今晚晚上|明晚晚上)", t)
    if m:
        take(m)
        period = m.group(1)[-2:]
    hour = minute = None
    m = re.search(r"(\d{1,2})[:：](\d{2})", t)
    if m:
        take(m)
        hour, minute = int(m.group(1)), int(m.group(2))
    else:
        m = re.search(rf"({NUM})\s*[点时](?:\s*(半|一刻|三刻|({NUM})\s*分?))?", t)
        if m:
            take(m)
            hour = cn_num(m.group(1))
            if m.group(2) == "半":
                minute = 30
            elif m.group(2) == "一刻":
                minute = 15
            elif m.group(2) == "三刻":
                minute = 45
            elif m.group(3):
                minute = cn_num(m.group(3))
            else:
                minute = 0
    m = re.search(r"(下班前|下班之前|今天之?内|之前|以前|前)", t)
    if m and (day is not None or "下班" in m.group(1) or "今天" in m.group(1)):
        take(m)
        deadline = True
    m = re.search(r"下班(的时候|后)?", t)
    if m and hour is None and not deadline:
        take(m)
        hour, minute = END_OF_DAY, 0

    if hour is None and period is None and day is None and not deadline:
        return text.strip(), None              # 没有时间：普通待办

    # 时段修正
    if hour is not None:
        if period in ("下午", "傍晚", "晚上", "夜里") and hour < 12:
            hour += 12
        elif period == "中午" and hour < 6:
            hour += 12
        elif period is None and day is None and 1 <= hour <= 6:
            hour += 12                          # “3点开会”在工作语境下通常指下午
    else:
        hour, minute = {"凌晨": (6, 0), "早上": (8, 0), "早晨": (8, 0), "上午": (10, 0), "中午": (12, 0),
                        "下午": (15, 0), "傍晚": (18, 0), "晚上": (20, 0), "夜里": (22, 0)}.get(period, (None, None))
        if hour is None:
            hour, minute = (END_OF_DAY, 0) if deadline else (DEFAULT_HOUR, 0)
    hour = min(hour, 23); minute = min(minute or 0, 59)

    if day is None:
        cand = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if cand <= now - timedelta(minutes=1):
            cand += timedelta(days=1)           # 今天这个点已经过了 → 明天
        return _title(t, used), cand
    return _title(t, used), datetime(day.year, day.month, day.day, hour, minute)


FILLERS = r"^(请|麻烦)?(帮我|给我)?(提醒我|提醒一下|记得|记一下|记住|别忘了|不要忘了|待办[:：]?|todo[:：]?)?"


def _title(t, used):
    s = t
    for u in sorted(set(used), key=len, reverse=True):
        s = s.replace(u, " ", 1)
    s = re.sub(FILLERS, "", s.strip(), flags=re.I)
    s = re.sub(r"^(在|于|到|要|得|去|把|，|,|。|\s)+", "", s)
    s = re.sub(r"[，,。\s]+$", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"(的时候|时候)?(提醒我|叫我|喊我)$", "", s).strip()
    return s or t.strip()


def describe(dt, now=None):
    """给人看的时间：今天 15:00 / 明天 10:30 / 周五 18:00 / 12月20日 09:00。"""
    if dt is None:
        return "不提醒"
    now = now or datetime.now()
    d = (dt.date() - now.date()).days
    hm = dt.strftime("%H:%M")
    if d == 0:
        return f"今天 {hm}"
    if d == 1:
        return f"明天 {hm}"
    if d == 2:
        return f"后天 {hm}"
    if d == -1:
        return f"昨天 {hm}"
    if 0 < d < 7:
        return "周" + "一二三四五六日"[dt.weekday()] + f" {hm}"
    return f"{dt.month}月{dt.day}日 {hm}"
