"""待办相关界面：
- TodoCard：猫咪旁边弹出的便签卡片（到点提醒、早上汇总、下班前收尾）
- QuickAdd：一句话快速记待办的小输入框（实时显示解析出的时间）
- TodoWindow：待办清单（勾选完成、编辑、推迟、删除）
"""
from datetime import datetime, timedelta
from PySide6.QtCore import Qt, QTimer, QRectF, QDateTime, Signal
from PySide6.QtGui import QPainter, QColor, QPainterPath, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (QWidget, QDialog, QLabel, QLineEdit, QPushButton, QHBoxLayout, QVBoxLayout,
                               QListWidget, QListWidgetItem, QCheckBox, QToolButton, QMenu, QApplication,
                               QDateTimeEdit, QFrame)

from core.timeparse import parse, describe

CREAM, COCOA, INK, SOFT, LINE, RED = "#fffaf3", "#4a2f27", "#2a1c18", "#8a7468", "#eadfd2", "#c0473c"

BTN = f"""
QPushButton {{ background:{COCOA}; color:white; border:0; border-radius:9px; padding:7px 12px; font-size:13px; font-weight:600; }}
QPushButton:hover {{ background:#5d3c32; }}
QPushButton[flat="true"] {{ background:transparent; color:{COCOA}; border:1px solid {LINE}; font-weight:500; }}
QPushButton[flat="true"]:hover {{ background:#f3ebe1; }}
"""


def _place_near(widget, anchor, gap=8):
    """把小窗放在猫咪左侧（放不下就放右侧），底边和猫咪头部大致齐平，不超出屏幕。"""
    scr = (QApplication.screenAt(anchor.center()) or QApplication.primaryScreen()).availableGeometry()
    w, h = widget.width(), widget.height()
    x = anchor.left() - w - gap
    if x < scr.left() + 4:
        x = anchor.right() + gap
    y = anchor.top() + int(anchor.height() * 0.15)
    x = max(scr.left() + 4, min(x, scr.right() - w - 4))
    y = max(scr.top() + 4, min(y, scr.bottom() - h - 4))
    widget.move(x, y)


class _Paper(QWidget):
    """奶油色圆角小纸片的底板。"""

    def __init__(self, focusable=False):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        if not focusable:
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(6, 6, -6, -6)
        for i, a in enumerate((14, 9, 5)):                      # 简单的柔和阴影
            sh = QPainterPath(); sh.addRoundedRect(r.adjusted(-i, -i + 2, i, i + 2), 16, 16)
            p.fillPath(sh, QColor(60, 35, 25, a))
        path = QPainterPath(); path.addRoundedRect(r, 14, 14)
        p.fillPath(path, QColor(CREAM))
        p.setPen(QColor(LINE)); p.drawPath(path)
        p.fillRect(QRectF(r.left() + 14, r.top(), 34, 4), QColor("#e6b450"))   # 顶上一小条胶带，像便签


class TodoCard(_Paper):
    """便签卡片：header（小字）+ 正文行 + 按钮。buttons=[(文字, 回调, 是否主按钮)]"""

    def __init__(self):
        super().__init__()
        self.setStyleSheet(BTN)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(22, 20, 22, 18)
        self.box.setSpacing(6)
        self.hide_timer = QTimer(self, singleShot=True)
        self.hide_timer.timeout.connect(self._timeout)
        self.on_timeout = None

    def _clear(self):
        def drop(w):
            w.hide(); w.setParent(None); w.deleteLater()      # 立刻从卡片上拿掉，避免新旧内容叠在一起
        while self.box.count():
            it = self.box.takeAt(0)
            if it.widget():
                drop(it.widget())
            elif it.layout():
                lay = it.layout()
                while lay.count():
                    w = lay.takeAt(0).widget()
                    if w:
                        drop(w)

    def show_card(self, anchor, header, lines, buttons, ms=None, on_timeout=None):
        """lines：[(文字, 样式)]，样式 ∈ title / text / muted / late"""
        self._clear()
        h = QLabel(header); h.setStyleSheet(f"color:{SOFT}; font-size:12px;")
        self.box.addWidget(h)
        for text, kind in lines:
            lb = QLabel(text); lb.setWordWrap(True); lb.setMaximumWidth(260)
            style = {"title": f"color:{INK}; font-size:16px; font-weight:600;",
                     "text": f"color:{INK}; font-size:14px;",
                     "muted": f"color:{SOFT}; font-size:13px;",
                     "late": f"color:{RED}; font-size:13px;"}[kind]
            lb.setStyleSheet(style)
            self.box.addWidget(lb)
        row = QHBoxLayout(); row.setSpacing(8); row.setContentsMargins(0, 8, 0, 0)
        for label, cb, primary in buttons:
            b = QPushButton(label)
            b.setProperty("flat", "false" if primary else "true")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda *_, f=cb: (self.hide(), f and f()))
            row.addWidget(b)
        self.box.addLayout(row)
        self.adjustSize()
        self.resize(max(self.sizeHint().width(), 280), self.sizeHint().height())
        _place_near(self, anchor)
        self.show(); self.raise_()
        self.on_timeout = on_timeout
        if ms:
            self.hide_timer.start(ms)
        else:
            self.hide_timer.stop()

    def _timeout(self):
        self.hide()
        if self.on_timeout:
            self.on_timeout()


class _SmartInput(QWidget):
    """一句话输入 + 实时预览解析结果 + 可手动改时间。"""
    submitted = Signal(str, object)          # 标题, datetime 或 None

    def __init__(self, placeholder="比如：下午3点交周报 / 30分钟后喝水 / 周五前提交报告"):
        super().__init__()
        self.override = None                 # 用户手动选的时间（优先于解析结果）
        self.edit = QLineEdit(); self.edit.setPlaceholderText(placeholder)
        self.edit.setStyleSheet(f"QLineEdit {{ background:white; border:1px solid {LINE}; border-radius:10px; padding:9px 10px; font-size:14px; color:{INK}; }}"
                                f"QLineEdit:focus {{ border-color:{COCOA}; }}")
        self.preview = QLabel(); self.preview.setStyleSheet(f"color:{SOFT}; font-size:12px;")
        self.timebtn = QToolButton(); self.timebtn.setText("改时间")
        self.timebtn.setStyleSheet(f"QToolButton {{ color:{COCOA}; border:0; font-size:12px; }} QToolButton:hover {{ text-decoration: underline; }}")
        self.timebtn.clicked.connect(self._toggle_picker)
        self.picker = QDateTimeEdit(); self.picker.setCalendarPopup(True); self.picker.setDisplayFormat("M月d日 HH:mm")
        self.picker.setStyleSheet(f"QDateTimeEdit {{ border:1px solid {LINE}; border-radius:8px; padding:4px 6px; font-size:13px; }}")
        self.picker.dateTimeChanged.connect(self._picked)
        self.picker.hide()
        self.clear_time = QToolButton(); self.clear_time.setText("不提醒")
        self.clear_time.setStyleSheet(self.timebtn.styleSheet())
        self.clear_time.clicked.connect(self._no_time)
        self.clear_time.hide()
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(5)
        lay.addWidget(self.edit)
        row = QHBoxLayout(); row.setSpacing(8)
        row.addWidget(self.preview, 1); row.addWidget(self.picker); row.addWidget(self.clear_time); row.addWidget(self.timebtn)
        lay.addLayout(row)
        self.edit.textChanged.connect(self._update)
        self.edit.textEdited.connect(self._typed)
        self.edit.returnPressed.connect(self._submit)
        self._update()

    def result(self):
        title, due = parse(self.edit.text())
        if self.override is not None:
            due = None if self.override == "none" else self.override
        return title, due

    def _update(self):
        text = self.edit.text().strip()
        if not text:
            self.preview.setText("按回车保存。写上时间就会到点提醒你")
            return
        title, due = self.result()
        when = describe(due) if due else "不提醒（只放进清单）"
        self.preview.setText(f"→ {when} · {title}")

    def _typed(self, text):
        """用户自己改了文字：如果新文字里写了时间，就以文字为准。"""
        if parse(text)[1] is not None:
            self.override = None

    def _toggle_picker(self):
        if self.picker.isVisible():
            self.picker.hide(); self.clear_time.hide(); self.timebtn.setText("改时间")
            return
        _, due = parse(self.edit.text())
        base = due or (datetime.now() + timedelta(hours=1)).replace(minute=0)
        self.picker.blockSignals(True)
        self.picker.setDateTime(QDateTime(base))
        self.picker.blockSignals(False)
        self.picker.show(); self.clear_time.show(); self.timebtn.setText("收起")

    def _picked(self, qdt):
        self.override = qdt.toPython().replace(second=0, microsecond=0)
        self._update()

    def _no_time(self):
        self.override = "none"
        self._update()

    def set_text(self, text, due=None):
        self.edit.setText(text)
        self.override = due if due is not None else None
        self._update()

    def _submit(self):
        if not self.edit.text().strip():
            return
        title, due = self.result()
        self.submitted.emit(title, due)
        self.edit.clear(); self.override = None
        self.picker.hide(); self.clear_time.hide(); self.timebtn.setText("改时间")
        self._update()


class QuickAdd(_Paper):
    """猫咪旁边弹出的“记一件事”。回车保存，Esc 关闭。"""
    added = Signal(str, object)

    def __init__(self):
        super().__init__(focusable=True)
        lay = QVBoxLayout(self); lay.setContentsMargins(22, 20, 22, 16); lay.setSpacing(8)
        h = QLabel("记一件事"); h.setStyleSheet(f"color:{INK}; font-size:15px; font-weight:600;")
        lay.addWidget(h)
        self.input = _SmartInput()
        self.input.submitted.connect(self._done)
        lay.addWidget(self.input)
        self.resize(380, 140)
        QShortcut(QKeySequence("Esc"), self, activated=self.hide)

    def open_near(self, anchor):
        self.adjustSize(); self.resize(380, self.sizeHint().height())
        _place_near(self, anchor)
        self.show(); self.raise_(); self.activateWindow()
        self.input.edit.setFocus()

    def _done(self, title, due):
        self.added.emit(title, due)
        self.hide()


class _Row(QWidget):
    def __init__(self, todo, win):
        super().__init__()
        self.todo, self.win = todo, win
        lay = QHBoxLayout(self); lay.setContentsMargins(6, 4, 4, 4); lay.setSpacing(8)
        self.cb = QCheckBox(); self.cb.setChecked(todo.done)
        self.cb.toggled.connect(lambda on: win.toggle(todo.id, on))
        text = QLabel(todo.text); text.setWordWrap(True)
        late = todo.due and not todo.done and todo.due < datetime.now()
        text.setStyleSheet(f"font-size:14px; color:{SOFT if todo.done else INK};" + ("text-decoration: line-through;" if todo.done else ""))
        when = QLabel(describe(todo.due) if todo.due else "")
        when.setStyleSheet(f"font-size:12px; color:{RED if late else SOFT};")
        more = QToolButton(); more.setText("⋯"); more.setAutoRaise(True)
        more.setStyleSheet(f"QToolButton {{ color:{SOFT}; font-size:16px; border:0; padding:0 6px; }}")
        more.clicked.connect(lambda: win.row_menu(todo, more))
        lay.addWidget(self.cb); lay.addWidget(text, 1); lay.addWidget(when); lay.addWidget(more)

    def mouseDoubleClickEvent(self, e):
        self.win.edit(self.todo)


class TodoWindow(QDialog):
    """待办清单。"""

    def __init__(self, store, on_completed=None):
        super().__init__()
        self.store, self.on_completed = store, on_completed
        self.editing = None
        self.setWindowTitle("待办清单")
        self.resize(420, 560)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet(f"QDialog {{ background:#fbf6ef; }} QListWidget {{ background:white; border:1px solid {LINE}; border-radius:12px; }}"
                           f"QListWidget::item {{ border-bottom:1px solid #f3ece3; }} QListWidget::item:selected {{ background:#f6efe6; }}"
                           + BTN)
        lay = QVBoxLayout(self); lay.setContentsMargins(16, 16, 16, 14); lay.setSpacing(10)
        self.title = QLabel(); self.title.setStyleSheet(f"color:{INK}; font-size:17px; font-weight:600;")
        lay.addWidget(self.title)
        self.input = _SmartInput()
        self.input.submitted.connect(self._submitted)
        lay.addWidget(self.input)
        self.edit_hint = QLabel(); self.edit_hint.setStyleSheet(f"color:{COCOA}; font-size:12px;"); self.edit_hint.hide()
        lay.addWidget(self.edit_hint)
        self.list = QListWidget(); self.list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        lay.addWidget(self.list, 1)
        bottom = QHBoxLayout()
        self.stat = QLabel(); self.stat.setStyleSheet(f"color:{SOFT}; font-size:12px;")
        clear = QPushButton("清除已完成"); clear.setProperty("flat", "true"); clear.clicked.connect(store.clear_done)
        bottom.addWidget(self.stat, 1); bottom.addWidget(clear)
        lay.addLayout(bottom)
        store.changed.connect(self.refresh)
        QShortcut(QKeySequence("Esc"), self, activated=self._cancel_edit)
        self.refresh()

    def show_up(self):
        self.refresh(); self.show(); self.raise_(); self.activateWindow(); self.input.edit.setFocus()

    # ---------- 列表 ----------
    def _section(self, text):
        it = QListWidgetItem(text); it.setFlags(Qt.ItemFlag.NoItemFlags)
        f = QFont(); f.setPointSize(11); f.setBold(True); it.setFont(f)
        it.setForeground(QColor(SOFT))
        self.list.addItem(it)

    def refresh(self):
        self.list.clear()
        now = datetime.now()
        opened = self.store.sorted_open()
        groups = [("已过期", [t for t in opened if t.due and t.due < now]),
                  ("今天", [t for t in opened if t.due and now <= t.due and t.due.date() == now.date()]),
                  ("以后", [t for t in opened if t.due and t.due.date() > now.date()]),
                  ("随时做", [t for t in opened if not t.due]),
                  ("今天完成", sorted(self.store.done_today(now), key=lambda t: t.done_at, reverse=True))]
        for name, items in groups:
            if not items:
                continue
            self._section(f"{name}  {len(items)}")
            for t in items:
                it = QListWidgetItem(); row = _Row(t, self)
                it.setSizeHint(row.sizeHint())
                self.list.addItem(it); self.list.setItemWidget(it, row)
        if not opened and not self.store.done_today(now):
            it = QListWidgetItem("还没有待办。在上面写一句话就能记下来～"); it.setFlags(Qt.ItemFlag.NoItemFlags)
            it.setForeground(QColor(SOFT)); self.list.addItem(it)
        n_today = len(self.store.today(now))
        self.title.setText(f"今天还有 {n_today} 件事" if n_today else "今天的事都做完啦")
        self.stat.setText(f"今天已完成 {len(self.store.done_today(now))} 件")

    def toggle(self, tid, on):
        self.store.complete(tid, on)
        if on and self.on_completed:
            self.on_completed(self.store.get(tid))

    def row_menu(self, t, btn):
        m = QMenu(self)
        m.addAction("编辑", lambda: self.edit(t))
        m.addAction("10 分钟后提醒", lambda: self.store.snooze(t.id, 10))
        m.addAction("1 小时后提醒", lambda: self.store.snooze(t.id, 60))
        m.addAction("挪到明天", lambda: self.store.move_to_tomorrow([t.id]))
        if t.due:
            m.addAction("不提醒", lambda: self.store.update(t.id, due=None))
        m.addSeparator()
        m.addAction("删除", lambda: self.store.delete(t.id))
        m.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    # ---------- 新建 / 编辑 ----------
    def edit(self, t):
        self.editing = t.id
        self.input.set_text(t.text, t.due if t.due else "none")
        self.edit_hint.setText("正在编辑：改好按回车保存，Esc 取消"); self.edit_hint.show()
        self.input.edit.setFocus(); self.input.edit.selectAll()

    def _cancel_edit(self):
        if self.editing:
            self.editing = None; self.edit_hint.hide(); self.input.set_text("")
        else:
            self.hide()

    def _submitted(self, title, due):
        if self.editing:
            self.store.update(self.editing, text=title, due=due)
            self.editing = None; self.edit_hint.hide()
        else:
            self.store.add(title, due)
