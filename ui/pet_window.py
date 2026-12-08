import random
import time
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QPoint, QPointF
from PySide6.QtGui import QPainter, QAction, QActionGroup, QIcon
from PySide6.QtWidgets import QWidget, QMenu, QApplication, QSystemTrayIcon

from core.settings import Settings, PRESENCE_LABELS
from core.sprite import SpriteSheet
from core.activity import ActivityMonitor
from core.files import read_text, UnsupportedFile
from core.worker import run_async
from core.reactions import Reactions
from services.ai_service import summarize_file
from ui.bubble import Bubble
from ui.chat_window import ChatWindow

# 存在感档位：待机时多久随机做一次小动作、会不会主动搭话
AMBIENT = {"quiet": 0.0, "normal": 0.05, "lively": 0.14}
AMBIENT_MOVES = ["curious", "sing", "stretch", "play", "walk"]
CHATTER = ["今天也一起加油喵～", "要不要喝口水？", "我在这儿陪着你呢", "偷偷伸个懒腰～", "你认真的样子好帅/好美！"]
SIZES = {"小": 150, "中": 200, "大": 260}


class PetWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.s = Settings()
        self.setWindowTitle("MyAICat")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)

        self.sprites = SpriteSheet(self.s["size"])
        self.resize(self.s["size"], self.s["size"])
        self.bubble = Bubble()
        self.chat = None
        self.busy = False            # 正在做提醒、吃文件等重要动作时，不被随机小动作打断
        self.hidden_for_meeting = False
        self.quiet_until = 0.0

        self.react = Reactions(self)

        # 动画
        self.state, self.frames, self.idx, self.step = "idle", [], 0, 1
        self.loops_left, self.then = None, None
        self.anim = QTimer(self)
        self.anim.timeout.connect(self._tick)

        # 物理手感：被拎着时像钟摆一样晃，落地时压扁再弹回来
        self.tilt, self.tilt_v, self.tilt_target = 0.0, 0.0, 0.0
        self.squash, self.squash_v = 1.0, 0.0
        self.pivot = QPointF(self.width() / 2, self.height() * 0.2)
        self._last_x = 0
        self._drag_started = 0.0
        self.physics = QTimer(self)
        self.physics.timeout.connect(self._physics_step)

        # 鼠标悬停：停一会儿它会注意到你
        self._hover = QTimer(self, singleShot=True)
        self._hover.timeout.connect(self._noticed)

        # 鼠标
        self._press_pos = None
        self._drag_offset = None
        self._dragging = False
        self._click_timer = QTimer(self, singleShot=True)
        self._click_timer.timeout.connect(self.pat)

        # 待机时的眨眼和随机小动作
        self.ambient = QTimer(self)
        self.ambient.timeout.connect(self._ambient)
        self.ambient.start(3500)

        # 久坐、离开、加班
        self.monitor = ActivityMonitor(self.s)
        self.monitor.sit_too_long.connect(self.on_sit_too_long)
        self.monitor.went_away.connect(self.on_went_away)
        self.monitor.came_back.connect(self.on_came_back)
        self.monitor.overtime.connect(self.on_overtime)

        self._place()
        self._setup_tray()
        self.idle()
        QTimer.singleShot(800, self.greet)

    # ---------- 动画 ----------
    def play(self, state, loops=1, then="idle", reverse=False, busy=None):
        """播放动作。loops=None 表示一直循环；then 是播完后接着做的事（动作名或函数，None 表示停在最后一帧）。"""
        info = self.sprites.states[state]
        self.state = state
        self.frames = self.sprites.frames(state)
        self.step = -1 if reverse else 1
        self.idx = len(self.frames) - 1 if reverse else 0
        self.loops_left = None if (loops is None and info["loop"]) else (loops or 1)
        self.then = then
        if busy is not None:
            self.busy = busy
        self.anim.start(int(1000 / info["fps"]))
        self.update()

    def idle(self):
        self.busy = False
        self.play("idle", loops=None)

    def _tick(self):
        nxt = self.idx + self.step
        if 0 <= nxt < len(self.frames):
            self.idx = nxt
        elif self.loops_left is None:
            self.idx = 0 if self.step > 0 else len(self.frames) - 1
        else:
            self.loops_left -= 1
            if self.loops_left > 0:
                self.idx = 0 if self.step > 0 else len(self.frames) - 1
            else:
                self.anim.stop()
                then = self.then
                if callable(then):
                    then()
                elif then == "idle":
                    self.idle()
                elif then:
                    self.play(then, loops=None)
                return
        self.update()

    def paintEvent(self, _):
        if not self.frames:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        if abs(self.tilt) > 0.05:                       # 绕抓住的位置摆动
            p.translate(self.pivot); p.rotate(self.tilt); p.translate(-self.pivot)
        if abs(self.squash - 1) > 0.003:                # 以脚底为锚点压扁 / 拉长
            p.translate(w / 2, h * 0.95)
            p.scale(1 + (1 - self.squash) * 0.7, self.squash)
            p.translate(-w / 2, -h * 0.95)
        p.drawPixmap(0, 0, self.frames[self.idx])

    # ---------- 物理手感 ----------
    def _kick_physics(self):
        if not self.physics.isActive():
            self.physics.start(16)

    def _physics_step(self):
        # 阻尼弹簧：倾斜角追目标角，压扁系数追 1
        self.tilt_v = (self.tilt_v + (self.tilt_target - self.tilt) * 0.18) * 0.78
        self.tilt += self.tilt_v
        self.squash_v = (self.squash_v + (1 - self.squash) * 0.25) * 0.72
        self.squash += self.squash_v
        if self._dragging:
            self.tilt_target *= 0.85                       # 停下不动时慢慢摆回来
        settled = (abs(self.tilt - self.tilt_target) < 0.05 and abs(self.tilt_v) < 0.05
                   and abs(self.squash - 1) < 0.002 and abs(self.squash_v) < 0.002)
        if settled and not self._dragging and self.tilt_target == 0:
            self.tilt = self.tilt_v = 0.0
            self.squash, self.squash_v = 1.0, 0.0
            self.physics.stop()
        self.update()

    def land(self, strength=0.16):
        """落地：先压扁再弹回来。"""
        self.squash = 1 - strength
        self.squash_v = 0
        self._kick_physics()

    # ---------- 悬停 ----------
    def enterEvent(self, e):
        if not self._dragging:
            self._hover.start(700)

    def leaveEvent(self, e):
        self._hover.stop()

    def _noticed(self):
        if self.state == "idle" and not self.busy and self.presence() != "quiet":
            self.play("curious", loops=1)

    # ---------- 说话 ----------
    def presence(self):
        return "quiet" if time.time() < self.quiet_until else self.s["presence"]

    def say(self, text, ms=3200, important=False):
        """important：提醒类消息，安静档也会说。"""
        if not self.s["bubbles"] or not self.isVisible():
            return
        if self.presence() == "quiet" and not important:
            return
        self.bubble.say(text, self.frameGeometry(), ms)

    def greet(self):
        h = datetime.now().hour
        word = "早呀" if h < 11 else "中午好" if h < 14 else "下午好" if h < 18 else "晚上好"
        if not self._dragging and not self.busy:
            self.play("happy", loops=1)
        self.say(f"{word}～今天也一起上班吧！")

    # ---------- 待机小动作 ----------
    def _ambient(self):
        if self.busy or self.state != "idle" or self._dragging or not self.isVisible():
            return
        r = random.random()
        p = AMBIENT[self.presence()]
        if r < p:
            move = random.choice(AMBIENT_MOVES)
            if move == "walk":
                self._stroll()
            else:
                self.play(move, loops=2 if self.sprites.states[move]["loop"] else 1)
            if self.presence() == "lively" and random.random() < 0.3:
                self.say(random.choice(CHATTER))
        elif r < p + 0.35:
            self.play("blink")

    def _stroll(self):
        """活泼档：沿着屏幕底边溜达一小段。"""
        scr = (QApplication.screenAt(self.frameGeometry().center()) or QApplication.primaryScreen()).availableGeometry()
        dx = random.choice([-1, 1]) * random.randint(60, 160)
        target = max(scr.left(), min(self.x() + dx, scr.right() - self.width()))
        steps = 20
        start = self.x()
        self.react.walking()
        self.pivot = QPointF(self.width() / 2, self.height() * 0.9)
        self.tilt_target = 3.0 if dx > 0 else -3.0       # 朝走的方向微微前倾
        self._kick_physics()
        def step(i=1):
            if self._dragging:
                return
            self.move(int(start + (target - start) * i / steps), self.y())
            if i < steps:
                QTimer.singleShot(60, lambda: step(i + 1))
            else:
                self.s.set("pos", [self.x(), self.y()])
                self.tilt_target = 0.0
                self._kick_physics()
                if self.state == "walk":
                    self.idle()
        step()

    # ---------- 鼠标 ----------
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._press_pos = e.globalPosition().toPoint()
            self._drag_offset = self._press_pos - self.frameGeometry().topLeft()
        elif e.button() == Qt.MouseButton.RightButton:
            self.show_menu(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self._drag_offset is None or not (e.buttons() & Qt.MouseButton.LeftButton):
            return
        pos = e.globalPosition().toPoint()
        if not self._dragging and (pos - self._press_pos).manhattanLength() > 6:
            self._dragging = True
            self._hover.stop()
            self._drag_started = time.time()
            self._last_x = pos.x()
            self.pivot = QPointF(self._drag_offset)       # 抓住哪里，就绕哪里晃
            self.react.walking()
            self.bubble.hide()
            self._kick_physics()
        if self._dragging:
            vx = pos.x() - self._last_x
            self._last_x = pos.x()
            # 往右拖，身子往左甩（顺时针）；限制在 ±16°
            self.tilt_target = max(-16.0, min(16.0, self.tilt_target + vx * 0.9))
            self.move(pos - self._drag_offset)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self._dragging:
            self._dragging = False
            self.tilt_target = 0.0
            self.s.set("pos", [self.x(), self.y()])
            self.idle()
            self.land()
            if time.time() - self._drag_started > 2.5:
                self.say(random.choice(["呼～终于落地了", "晕晕的…", "带我去哪儿玩呀？"]), 1800)
        elif self._press_pos is not None:
            self._click_timer.start(260)   # 等一下，看是不是双击
        self._drag_offset = self._press_pos = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._click_timer.stop()
            self._press_pos = None
            self.open_chat()

    def pat(self):
        """单击 = 摸摸头。如果它正在提醒你起身，点它就表示“知道啦”。"""
        if self.state in ("remind", "stretch"):
            self.monitor.reset_session()
            self.play("celebrate", loops=2)
            self.say("好耶～起来走走，等你回来！", important=True)
            return
        if self.busy:
            return
        self.play("happy", loops=2)
        self.say(random.choice(["呼噜呼噜～", "再摸一下嘛", "喜欢你！", "喵～"]), 1800)

    # ---------- 拖文件喂食 ----------
    def _local_file(self, mime):
        if mime.hasUrls():
            for u in mime.urls():
                if u.isLocalFile() and Path(u.toLocalFile()).is_file():
                    return Path(u.toLocalFile())
        return None

    def dragEnterEvent(self, e):
        if self._local_file(e.mimeData()) and not self.busy:
            e.acceptProposedAction()
            self.play("curious", loops=None)
            self.say("要喂我吃吗？", 1500)

    def dragLeaveEvent(self, e):
        if self.state == "curious" and not self.busy:
            self.idle()

    def dropEvent(self, e):
        path = self._local_file(e.mimeData())
        if not path:
            return
        e.acceptProposedAction()
        try:
            text = read_text(path)
        except UnsupportedFile:
            self.play("grumpy", loops=2)
            self.say("这个我还吃不下…目前支持 txt、md、docx、pptx、csv 和代码文件", 3500)
            return
        except Exception as exc:
            self.play("sad", loops=2)
            self.say(f"打不开这个文件：{exc}", 3500)
            return
        self.play("eat", then=self.react.working, busy=True)
        self.say(f"嚼嚼…正在消化《{path.name}》", 4000)
        run_async(summarize_file, path.name, text, self.s["name"],
                  on_done=lambda r: self._digested(path.name, r),
                  on_fail=lambda err: self._indigestion(err))

    def _digested(self, filename, summary):
        chat = self.open_chat()
        chat.add_user(f"（喂了文件：{filename}）")
        chat.add_cat(summary)
        self.react.success("消化完啦！要点放在聊天窗口里了～")

    def _indigestion(self, err):
        self.react.failed(f"消化不良…{err[:60]}")

    # ---------- 用户状态 ----------
    def on_sit_too_long(self, minutes):
        if self.hidden_for_meeting:
            return
        self.play("remind", loops=3, then=lambda: self.play("stretch", then="idle"), busy=True)
        self.say(f"已经连续坐了 {minutes} 分钟啦！起来走走、喝口水吧～（点我表示知道啦）", 6000, important=True)

    def on_went_away(self):
        if self.busy or self.hidden_for_meeting:
            return
        self.react.sleeping()
        # 离开超过 15 分钟，钻进纸箱睡得更香
        QTimer.singleShot(15 * 60_000, lambda: self.monitor.away and self.state == "sleep" and self.react.sleeping(deep=True))

    def on_came_back(self, minutes):
        if self.hidden_for_meeting:
            return
        self.play("happy", loops=2)
        if minutes >= 1:
            self.say(f"欢迎回来！你休息了 {minutes} 分钟～")

    def on_overtime(self):
        if self.hidden_for_meeting:
            return
        self.play("tired", loops=4)
        self.say(f"{datetime.now().hour} 点啦，今天辛苦了…早点下班吧？", 5000, important=True)

    # ---------- 开会躲起来 ----------
    def hide_for_meeting(self, minutes=None):
        if minutes is None and not self.tray:
            minutes = 30          # 没有菜单栏图标可以叫它回来时，默认 30 分钟后自己回来
        self.say("我先躲起来，开完会叫我～", 1500)
        def gone():
            self.hidden_for_meeting = True
            self.hide(); self.bubble.hide()
            if minutes:
                QTimer.singleShot(minutes * 60_000, self.come_back)
        QTimer.singleShot(900, lambda: self.play("hide", then=gone, busy=True))

    def come_back(self):
        if not self.hidden_for_meeting:
            self.show(); self.raise_()
            return
        self.hidden_for_meeting = False
        self.show(); self.raise_()
        self.play("hide", reverse=True, then="idle", busy=True)
        QTimer.singleShot(700, lambda: self.say("我回来啦～"))

    # ---------- 菜单 ----------
    def show_menu(self, global_pos):
        m = QMenu(self)
        m.addAction("和我聊天", self.open_chat)
        m.addAction("摸摸头 ❤️", self.pat)

        acts = m.addMenu("做个动作")
        for key, info in self.sprites.states.items():
            if key == "hide":
                continue
            loop = info["loop"]
            acts.addAction(info["label"], lambda *_, k=key, l=loop: self.play(k, loops=3 if l else 1))

        m.addSeparator()
        hide = m.addMenu("开会躲起来")
        hide.addAction("30 分钟后回来", lambda *_: self.hide_for_meeting(30))
        hide.addAction("1 小时后回来", lambda *_: self.hide_for_meeting(60))
        hide.addAction("等我叫你（点菜单栏图标）", lambda *_: self.hide_for_meeting(None))
        m.addAction("安静一小时", self.quiet_for_an_hour)

        st = m.addMenu("设置")
        pres = st.addMenu("存在感")
        g = QActionGroup(pres)
        for key, label in PRESENCE_LABELS.items():
            a = QAction(label, pres, checkable=True, checked=self.s["presence"] == key)
            a.triggered.connect(lambda _=False, k=key: self.s.set("presence", k))
            g.addAction(a); pres.addAction(a)
        bub = QAction("说话气泡", st, checkable=True, checked=self.s["bubbles"])
        bub.triggered.connect(lambda on: self.s.set("bubbles", on))
        st.addAction(bub)
        sit = st.addMenu("久坐提醒")
        g2 = QActionGroup(sit)
        for mins in (30, 45, 60, 90, 0):
            a = QAction(f"{mins} 分钟" if mins else "关闭", sit, checkable=True, checked=self.s["sit_minutes"] == mins)
            a.triggered.connect(lambda _=False, v=mins: (self.s.set("sit_minutes", v), self.monitor.reset_session()))
            g2.addAction(a); sit.addAction(a)
        size = st.addMenu("大小")
        g3 = QActionGroup(size)
        for label, px in SIZES.items():
            a = QAction(label, size, checkable=True, checked=self.s["size"] == px)
            a.triggered.connect(lambda _=False, v=px: self.set_size(v))
            g3.addAction(a); size.addAction(a)

        m.addSeparator()
        m.addAction("退出", QApplication.quit)
        m.exec(global_pos)

    def quiet_for_an_hour(self):
        self.quiet_until = time.time() + 3600
        self.bubble.hide()
        if not self.busy:
            self.play("box", loops=3)

    def set_size(self, px):
        self.s.set("size", px)
        bottom = self.y() + self.height()
        self.sprites.resize(px)
        self.resize(px, px)
        self.pivot = QPointF(px / 2, px * 0.2)
        self.move(self.x(), bottom - px)
        self.play(self.state, loops=None if self.sprites.states[self.state]["loop"] else 1)

    def open_chat(self):
        if self.chat is None:
            self.chat = ChatWindow(self.s["name"])
            self.chat.thinking.connect(lambda: None if self.busy else self.react.working(busy=False))
            self.chat.answered.connect(lambda: None if self.busy else self.play("happy", loops=1))
        self.chat.show_up()
        return self.chat

    # ---------- 位置和托盘 ----------
    def _place(self):
        pos = self.s.get("pos")
        scr = QApplication.primaryScreen().availableGeometry()
        if pos and any(sc.availableGeometry().contains(QPoint(*pos)) for sc in QApplication.screens()):
            self.move(*pos)
        else:
            self.move(scr.right() - self.width() - 40, scr.bottom() - self.height())

    def _setup_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(QIcon(self.sprites.sheet.copy(0, 0, self.sprites.cell, self.sprites.cell)), self)
        self.tray.setToolTip(self.s["name"])
        menu = QMenu()
        menu.addAction(f"叫{self.s['name']}出来", self.come_back)
        menu.addAction("和我聊天", self.open_chat)
        menu.addAction("开会躲起来", lambda *_: self.hide_for_meeting(None))
        menu.addSeparator()
        menu.addAction("退出", QApplication.quit)
        self.tray.setContextMenu(menu)
        self._tray_menu = menu
        self.tray.show()
