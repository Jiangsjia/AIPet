import faulthandler
import sys
import traceback
from datetime import datetime
from pathlib import Path
from PySide6.QtWidgets import QApplication
from ui.pet_window import PetWindow

LOG_DIR = Path.home() / ".aipet"


def _setup_crash_log():
    """意外退出时把原因写到 ~/.aipet/crash.log，方便排查。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = open(LOG_DIR / "crash.log", "a", encoding="utf-8")
    log.write(f"\n===== 启动 {datetime.now():%Y-%m-%d %H:%M:%S} =====\n"); log.flush()
    faulthandler.enable(log)                       # 原生崩溃（段错误、系统终止）时打印各线程调用栈

    def hook(t, v, tb):
        log.write(f"[{datetime.now():%H:%M:%S}] 未捕获的异常：\n" + "".join(traceback.format_exception(t, v, tb)))
        log.flush()
        sys.__excepthook__(t, v, tb)
    sys.excepthook = hook
    return log


def main():
    _log = _setup_crash_log()
    app = QApplication(sys.argv)
    app.setApplicationName("MyAICat")
    app.setQuitOnLastWindowClosed(False)
    pet = PetWindow()
    pet.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
