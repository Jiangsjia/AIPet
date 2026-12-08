from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTextBrowser,
    QLineEdit, QPushButton
)
from services.ai_service import ask_cat

class ChatWindow(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("和猫咪聊天 · MyAICat")
        self.resize(410, 520)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet("""
            QDialog { background:#f7f3ff; border:1px solid #ddd2f7; border-radius:16px; }
            QLabel { color:#39334b; font-size:16px; font-weight:600; }
            QTextBrowser { background:#fff; border:1px solid #e8e0f5; border-radius:12px;
                           padding:10px; color:#39334b; font-size:14px; }
            QLineEdit { background:#fff; border:1px solid #d9cef2; border-radius:12px;
                        padding:11px; font-size:14px; }
            QPushButton { background:#8c78d8; color:white; border:0; border-radius:11px;
                          padding:10px 16px; font-weight:600; }
            QPushButton:hover { background:#7762c5; }
        """)
        layout = QVBoxLayout(self)
        title = QLabel("🐾  Mochi · 你的 AI 猫咪")
        layout.addWidget(title)
        self.history = QTextBrowser()
        self.history.append("<b>Mochi：</b> 喵～我来陪你啦！有什么想聊的？")
        layout.addWidget(self.history, 1)
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("和我说点什么……")
        self.entry.returnPressed.connect(self.send)
        send_btn = QPushButton("发送")
        send_btn.clicked.connect(self.send)
        row.addWidget(self.entry, 1)
        row.addWidget(send_btn)
        layout.addLayout(row)

    def send(self):
        message = self.entry.text().strip()
        if not message:
            return
        self.entry.clear()
        self.history.append(f"<p style='color:#7665c5'><b>你：</b>{message}</p>")
        self.history.append("<i>Mochi 正在想……</i>")
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        answer = ask_cat(message)
        cursor = self.history.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.select(cursor.SelectionType.BlockUnderCursor)
        cursor.removeSelectedText()
        self.history.setTextCursor(cursor)
        self.history.append(f"<p><b>Mochi：</b>{answer}</p>")
