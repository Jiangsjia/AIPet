"""精灵图：从 spritesheet.webp + pet.json 切出每个动作的帧。

所有动作都由同一张形象图 (assets/cat/cat_idle.png) 拆层合成，生成脚本在 tools/sprite_gen/。
"""
import json
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

ROOT = Path(__file__).resolve().parents[1]
SPRITE_DIR = ROOT / "assets" / "cat" / "sprites"


class SpriteSheet:
    def __init__(self, size: int):
        self.meta = json.loads((SPRITE_DIR / "pet.json").read_text(encoding="utf-8"))
        self.sheet = QPixmap(str(SPRITE_DIR / "spritesheet.webp"))
        if self.sheet.isNull():
            raise RuntimeError("精灵图加载失败：请确认 assets/cat/sprites/spritesheet.webp 存在")
        self.cell = self.meta["cell"][0]
        self._cache = {}
        self.size = size

    @property
    def states(self) -> dict:
        return self.meta["states"]

    def resize(self, size: int):
        self.size = size
        self._cache.clear()

    def frames(self, state: str) -> list:
        if state not in self._cache:
            info = self.states[state]
            row = info["row"]
            self._cache[state] = [
                self.sheet.copy(c * self.cell, row * self.cell, self.cell, self.cell).scaled(
                    self.size, self.size, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation)
                for c in range(info["frames"])
            ]
        return self._cache[state]
