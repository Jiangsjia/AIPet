import html
import re
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTextBrowser,
    QLineEdit, QPushButton
)
from services.ai_service import ask_cat
from core.worker import run_async
from core.timeparse import parse, describe

TODO_RE = re.compile(r"^\s*(请|麻烦)?(帮我|给我)?(提醒我|提醒一下|记一下|记得|记住|别忘了|不要忘了|待办|todo)", re.I)


def _fmt(text: str) -> str:
    return html.escape(text).replace("\n", "<br>")


class ChatWindow(QDialog):
    thinking = Signal()      # 开始等 AI 回复（猫咪做“思考”动作）
    answered = Signal()      # 回复到了（猫咪开心一下）

    def __init__(self, name="Mochi", on_todo=None):
        super().__init__()
        self.name = name
        self.on_todo = on_todo
        self.messages = []   # 发给 AI 的对话历史
        self.lines = []      # 显示在窗口里的消息（HTML）
        self.setWindowTitle(f"和{name}聊天")
        self.resize(420, 540)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet("""
            QDialog { background:#fbf6ef; }
            QLabel { color:#2a1c18; font-size:16px; font-weight:600; }
            QTextBrowser { background:#fff; border:1px solid #eadfd2; border-radius:12px;
                           padding:10px; color:#2a1c18; font-size:14px; }
            QLineEdit { background:#fff; border:1px solid #e0d2c3; border-radius:12px;
                        padding:11px; font-size:14px; color:#2a1c18; }
            QPushButton { background:#4a2f27; color:white; border:0; border-radius:11px;
                          padding:10px 16px; font-weight:600; }
            QPushButton:hover { background:#5d3c32; }
            QPushButton:disabled { background:#b9a79c; }
        """)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"🐾  {name} · 你的工位搭子"))
        self.history = QTextBrowser()
        self.history.setOpenExternalLinks(True)
        layout.addWidget(self.history, 1)
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("和我说点什么……")
        self.entry.returnPressed.connect(self.send)
        self.send_btn = QPushButton("发送")
        self.send_btn.clicked.connect(self.send)
        row.addWidget(self.entry, 1)
        row.addWidget(self.send_btn)
        layout.addLayout(row)
        self.add_cat("喵～我来陪你啦！有什么想聊的？也可以把文件拖到我身上，我帮你总结；说“提醒我下午3点交周报”，我就帮你记成待办。")

    def _render(self, thinking=False):
        tail = [f"<p><i>{html.escape(self.name)} 正在想……</i></p>"] if thinking else []
        self.history.setHtml("".join(self.lines + tail))
        self.history.verticalScrollBar().setValue(self.history.verticalScrollBar().maximum())

    def add_cat(self, text: str, remember=True):
        self.lines.append(f"<p><b>{html.escape(self.name)}：</b>{_fmt(text)}</p>")
        if remember:
            self.messages.append({"role": "assistant", "content": text})
        self._render()

    def add_user(self, text: str):
        self.lines.append(f"<p style='color:#7a4b3a'><b>你：</b>{_fmt(text)}</p>")
        self._render()

    def send(self):
        message = self.entry.text().strip()
        if not message or not self.send_btn.isEnabled():
            return
        self.entry.clear()
        self.add_user(message)
        if self.on_todo and TODO_RE.match(message):      # “提醒我……”直接记成待办，不用等 AI
            title, due = parse(message)
            self.on_todo(title, due)
            self.add_cat(f"记下啦：{describe(due)} · {title}" if due else f"记下啦：{title}（放进待办清单了）", remember=False)
            return
        self._render(thinking=True)
        self.send_btn.setEnabled(False)
        self.thinking.emit()
        history = list(self.messages)
        self.messages.append({"role": "user", "content": message})
        run_async(ask_cat, message, history, self.name, on_done=self._reply, on_fail=self._reply)

    def _reply(self, answer):
        self.add_cat(str(answer))
        self.send_btn.setEnabled(True)
        self.entry.setFocus()
        self.answered.emit()

    def show_up(self):
        self.show(); self.raise_(); self.activateWindow()
