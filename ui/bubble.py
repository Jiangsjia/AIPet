"""猫咪头顶的说话气泡：一个透明的小窗口，几秒后自动消失。"""
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QPainterPath, QFont, QFontMetrics
from PySide6.QtWidgets import QWidget, QApplication

PAD, TAIL, MAXW = 12, 10, 240


class Bubble(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.text = ""
        self.font_ = QFont(); self.font_.setPointSize(13)
        self.hide_timer = QTimer(self, singleShot=True)
        self.hide_timer.timeout.connect(self.hide)

    def say(self, text: str, anchor, ms=3000):
        """anchor：猫咪窗口的屏幕矩形（QRect），气泡出现在它的左上方。"""
        self.text = text
        fm = QFontMetrics(self.font_)
        r = fm.boundingRect(0, 0, MAXW, 1000, Qt.TextFlag.TextWordWrap, text)
        w, h = r.width() + PAD * 2 + 2, r.height() + PAD * 2 + TAIL + 2
        self.resize(w, h)
        x = anchor.x() + anchor.width() * 0.55 - w
        y = anchor.y() + anchor.height() * 0.12 - h
        scr = (QApplication.screenAt(anchor.center()) or QApplication.primaryScreen()).availableGeometry()
        x = max(scr.left() + 4, min(int(x), scr.right() - w - 4))
        y = max(scr.top() + 4, int(y))
        self.move(x, y)
        self.show(); self.raise_(); self.update()
        self.hide_timer.start(ms)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        body = QRectF(1, 1, self.width() - 2, self.height() - TAIL - 2)
        path = QPainterPath(); path.addRoundedRect(body, 14, 14)
        tx = body.right() - 26
        tail = QPainterPath(QPointF(tx, body.bottom() - 1))
        tail.lineTo(tx + 14, body.bottom() + TAIL); tail.lineTo(tx + 12, body.bottom() - 1)
        path = path.united(tail)
        p.setPen(QColor(74, 47, 39, 90)); p.setBrush(QColor(255, 250, 243, 245))
        p.drawPath(path)
        p.setPen(QColor(42, 28, 24)); p.setFont(self.font_)
        p.drawText(body.adjusted(PAD, PAD, -PAD, -PAD), Qt.TextFlag.TextWordWrap, self.text)
