from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QPixmap, QAction
from PySide6.QtWidgets import QWidget, QLabel, QMenu, QApplication
from ui.chat_window import ChatWindow

ROOT = Path(__file__).resolve().parents[1]

class PetWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MyAICat")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.label = QLabel(self)
        pix = QPixmap(str(ROOT / "assets" / "cat" / "cat_idle.png"))
        self.label.setPixmap(pix.scaled(
            250, 250, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        ))
        self.label.resize(self.label.pixmap().size())
        self.resize(self.label.size())
        self.label.setToolTip("左键：和我聊天  |  右键：打开菜单  |  拖动：移动我")
        self._drag_offset = None
        self.chat = None
        self._bob_up = True
        self._base_y = 160
        self.move(120, self._base_y)

        self.bob_timer = QTimer(self)
        self.bob_timer.timeout.connect(self._bob)
        self.bob_timer.start(900)

    def _bob(self):
        # Very subtle idle motion; the transparent character remains crisp.
        p = self.pos()
        dy = -3 if self._bob_up else 3
        self.move(p.x(), p.y() + dy)
        self._bob_up = not self._bob_up

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.show_menu(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = None
            self.open_chat()

    def show_menu(self, global_pos):
        menu = QMenu(self)
        menu.addAction("和猫咪聊天", self.open_chat)
        menu.addAction("摸摸头 ❤️", self.pat)
        menu.addSeparator()
        menu.addAction("隐藏桌宠", self.hide)
        menu.addAction("退出", QApplication.quit)
        menu.exec(global_pos)

    def pat(self):
        self.setToolTip("呼噜呼噜～再摸摸我！🐾")
        QTimer.singleShot(2200, lambda: self.setToolTip("左键：和我聊天  |  右键：打开菜单  |  拖动：移动我"))

    def open_chat(self):
        if self.chat is None:
            self.chat = ChatWindow()
        self.chat.show()
        self.chat.raise_()
        self.chat.activateWindow()
