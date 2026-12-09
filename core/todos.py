"""待办事项：保存在 ~/.aipet/todos.json（只在本机）。"""
import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from PySide6.QtCore import QObject, Signal

PATH = Path.home() / ".aipet" / "todos.json"
FMT = "%Y-%m-%dT%H:%M"


def _dt(s):
    return datetime.strptime(s, FMT) if s else None


def _s(dt):
    return dt.strftime(FMT) if dt else None


class Todo:
    def __init__(self, text, due=None, id=None, done=False, done_at=None, created=None,
                 notified=None, renotified=False):
        self.id = id or uuid.uuid4().hex[:10]
        self.text = text
        self.due = due                      # datetime 或 None（不提醒）
        self.done = done
        self.done_at = done_at
        self.created = created or datetime.now().replace(second=0, microsecond=0)
        self.notified = notified            # 到点提醒过的时间
        self.renotified = renotified        # 是否已经再提醒过一次

    def to_dict(self):
        return {"id": self.id, "text": self.text, "due": _s(self.due), "done": self.done,
                "done_at": _s(self.done_at), "created": _s(self.created),
                "notified": _s(self.notified), "renotified": self.renotified}

    @classmethod
    def from_dict(cls, d):
        return cls(d["text"], _dt(d.get("due")), d.get("id"), d.get("done", False), _dt(d.get("done_at")),
                   _dt(d.get("created")), _dt(d.get("notified")), d.get("renotified", False))


class TodoStore(QObject):
    changed = Signal()

    def __init__(self, path=PATH):
        super().__init__()
        self.path = Path(path)
        self.items = []
        try:
            self.items = [Todo.from_dict(d) for d in json.loads(self.path.read_text(encoding="utf-8"))]
        except Exception:
            pass

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps([t.to_dict() for t in self.items], ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        except Exception:
            pass
        self.changed.emit()

    # ---------- 增删改 ----------
    def add(self, text, due=None):
        t = Todo(text.strip(), due)
        self.items.append(t)
        self.save()
        return t

    def get(self, tid):
        return next((t for t in self.items if t.id == tid), None)

    def update(self, tid, text=None, due=..., ):
        t = self.get(tid)
        if not t:
            return
        if text is not None:
            t.text = text.strip()
        if due is not ...:
            t.due = due
            t.notified, t.renotified = None, False
        self.save()

    def complete(self, tid, done=True):
        t = self.get(tid)
        if t:
            t.done = done
            t.done_at = datetime.now().replace(second=0, microsecond=0) if done else None
            self.save()
        return t

    def delete(self, tid):
        self.items = [t for t in self.items if t.id != tid]
        self.save()

    def snooze(self, tid, minutes=10):
        t = self.get(tid)
        if t:
            t.due = (datetime.now() + timedelta(minutes=minutes)).replace(second=0, microsecond=0)
            t.notified, t.renotified = None, False
            self.save()

    def move_to_tomorrow(self, tids, now=None):
        now = now or datetime.now()
        for tid in tids:
            t = self.get(tid)
            if t:
                base = t.due or now.replace(hour=9, minute=0)
                t.due = (now + timedelta(days=1)).replace(hour=base.hour, minute=base.minute, second=0, microsecond=0)
                t.notified, t.renotified = None, False
        self.save()

    def clear_done(self):
        self.items = [t for t in self.items if not t.done]
        self.save()

    # ---------- 查询 ----------
    def open_items(self):
        return [t for t in self.items if not t.done]

    def today(self, now=None):
        """今天要做的：今天到期 + 已经过期没做完的 + 没设时间的。"""
        now = now or datetime.now()
        return [t for t in self.open_items() if t.due is None or t.due.date() <= now.date()]

    def due_soon(self, now=None, minutes=15):
        """快到时间（还没到）或已经到点没处理的。"""
        now = now or datetime.now()
        return [t for t in self.open_items() if t.due and t.due <= now + timedelta(minutes=minutes)]

    def done_today(self, now=None):
        now = now or datetime.now()
        return [t for t in self.items if t.done and t.done_at and t.done_at.date() == now.date()]

    def sorted_open(self):
        far = datetime(9999, 1, 1)
        return sorted(self.open_items(), key=lambda t: (t.due or far, t.created))
