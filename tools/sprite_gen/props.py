"""大件像素道具：纸箱、笔记本电脑、毛线球。先在小画布上画，再用最近邻放大，保持像素风。"""
from PIL import Image, ImageDraw

OL = (70, 44, 34, 255)


def _up(im, k):
    return im.resize((im.width * k, im.height * k), Image.NEAREST)


def _poly(d, pts, fill, outline=OL):
    d.polygon(pts, fill=fill, outline=outline)


def box(k=8):
    """返回 (后沿, 前面) 两层，猫夹在中间。"""
    W, H = 160, 92
    back = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(back)
    _poly(d, [(12, 34), (148, 34), (140, 22), (20, 22)], (122, 82, 52, 255))
    front = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(front)
    _poly(d, [(12, 34), (148, 34), (148, 90), (12, 90)], (200, 150, 98, 255))
    d.rectangle([13, 35, 147, 38], fill=(170, 122, 78, 255))                 # 上沿阴影
    d.rectangle([74, 35, 86, 89], fill=(222, 188, 140, 255))                 # 胶带
    d.line([(74, 35), (74, 89)], fill=(176, 136, 92, 255)); d.line([(86, 35), (86, 89)], fill=(176, 136, 92, 255))
    _poly(d, [(12, 34), (0, 16), (44, 14), (56, 34)], (218, 172, 120, 255))  # 左翻盖
    _poly(d, [(148, 34), (160, 12), (118, 12), (104, 34)], (212, 164, 112, 255))  # 右翻盖
    for x in range(20, 140, 9):                                              # 纸板纹理
        d.point((x, 60 + (x * 7) % 23), fill=(180, 132, 86, 255))
    return _up(back, k), _up(front, k)


def laptop(k=8):
    """从背面看的笔记本：屏幕背板 + 底座，背板上有个小爪印。"""
    W, H = 86, 58
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    _poly(d, [(6, 4), (80, 4), (84, 46), (2, 46)], (150, 156, 168, 255), (52, 54, 62, 255))
    d.line([(8, 6), (78, 6)], fill=(186, 192, 204, 255), width=2)            # 高光
    _poly(d, [(0, 46), (86, 46), (82, 56), (4, 56)], (118, 124, 136, 255), (52, 54, 62, 255))
    cx, cy = 43, 26                                                          # 爪印
    d.ellipse([cx - 6, cy - 2, cx + 6, cy + 8], fill=(214, 220, 230, 255))
    for dx, dy in [(-8, -7), (-3, -10), (3, -10), (8, -7)]:
        d.ellipse([cx + dx - 2, cy + dy - 2, cx + dx + 2, cy + dy + 2], fill=(214, 220, 230, 255))
    return _up(im, k)


def yarn(k=8, spin=0):
    """毛线球，spin 0~3 改变缠线花纹，滚动时轮换。"""
    S = 26
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse([1, 1, S - 2, S - 2], fill=(96, 116, 190, 255), outline=(40, 44, 84, 255))
    import math
    for i in range(4):
        a = spin * math.pi / 8 + i * math.pi / 4
        x0, y0 = 13 + 9 * math.cos(a), 13 + 9 * math.sin(a)
        x1, y1 = 13 - 9 * math.cos(a + 0.6), 13 - 9 * math.sin(a + 0.6)
        d.line([(x0, y0), (x1, y1)], fill=(140, 160, 226, 255))
    d.point((8, 7), fill=(190, 205, 245, 255)); d.point((9, 7), fill=(190, 205, 245, 255))
    return _up(im, k)
