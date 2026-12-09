"""用单张形象图生成桌宠全部动作帧、精灵图和配置文件。
所有帧都由同一张原图的图层（头 / 身体 / 尾巴）变换合成，形象、比例、花纹保持一致。"""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw
import parts as P

from pathlib import Path as _P
OUT = str(_P(__file__).with_name('out'))
CANVAS = 1500                     # 合成画布（原图坐标系）
CELL = 320                        # 输出单帧尺寸
OFF = ((CANVAS - P.W) // 2, CANVAS - 80 - P.H)   # 原图在画布中的位置，脚底离底边 80
FOOT = (OFF[0] + 560, OFF[1] + 1205)             # 缩放 / 旋转的锚点：脚底中心
TAIL_PIVOT = (900, 1150)
HEAD_PIVOT = (530, 520)

# ---------- 图层 ----------
HEAD_M, TAIL_M = P.head_mask(), P.tail_mask()
_tail, _ = P.split(TAIL_M)


def _body_only():
    a = np.array(P.SRC).astype(np.float32)
    k = (1 - np.array(HEAD_M) / 255) * (1 - np.array(TAIL_M) / 255)
    a[:, :, 3] *= k
    return Image.fromarray(a.astype(np.uint8))


BODY = _body_only()
TAIL = _tail
HEADS = {}
for name, fn in [('open', lambda: P.SRC), ('closed', P.eyes_closed),
                 ('happy', P.eyes_happy), ('tired', P.eyes_tired)]:
    HEADS[name], _ = P.split(HEAD_M, fn())

# ---------- 像素风小道具 ----------
ICONS = {
    'heart': ([".XX.XX.", "XXXXXXX", "XXXXXXX", ".XXXXX.", "..XXX..", "...X..."], (232, 96, 108)),
    'excl': (["XX", "XX", "XX", "XX", "XX", "..", "XX"], (246, 190, 40)),
    'question': ([".XXX.", "XX.XX", "...XX", "..XX.", "..X..", ".....", "..X.."], (98, 108, 180)),
    'z': (["XXXXX", "...X.", "..X..", ".X...", "XXXXX"], (98, 108, 180)),
    'sparkle': (["...X...", "...X...", "..XXX..", "XXXXXXX", "..XXX..", "...X...", "...X..."], (250, 200, 60)),
    'sweat': (["..X..", "..X..", ".XXX.", "XXXXX", "XXXXX", "XXXXX", ".XXX."], (120, 180, 235)),
    'broken': ([".XX.XX.", "XXX.XXX", "XX.XXXX", "XXX.XXX", ".XX.XX.", "..X.X..", "...X..."], (214, 70, 84)),
    'note': (["...XXX", "...XXX", "...X.X", "...X..", "...X..", ".XXX..", "XXXX..", ".XX..."], (98, 108, 180)),
    'scribble': ([".XXXXX..", "X.....X.", "X.XXX..X", "X.X..X.X", "X..XX..X", ".X....X.", "..XXXX.."], (92, 96, 140)),
    'doc': (["XXXX..", "XXXXX.", "XAAAXX", "XXXXXX", "XAAAAX", "XXXXXX", "XAAAAX", "XXXXXX"], (250, 250, 246)),
}
OUTLINE = (60, 40, 40, 255)
PX = 18


def icon(name, scale=1.0, alpha=1.0):
    grid, col = ICONS[name]
    px = max(2, int(PX * scale))
    h, w = len(grid), len(grid[0])
    im = Image.new('RGBA', ((w + 2) * px, (h + 2) * px), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cells = [(x, y, c) for y, row in enumerate(grid) for x, c in enumerate(row) if c != '.']
    for x, y, _ in cells:                       # 描边
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                d.rectangle([(x + 1 + dx) * px, (y + 1 + dy) * px, (x + 2 + dx) * px - 1, (y + 2 + dy) * px - 1], fill=OUTLINE)
    for x, y, c in cells:
        fill = (150, 150, 160) if c == 'A' else col
        d.rectangle([(x + 1) * px, (y + 1) * px, (x + 2) * px - 1, (y + 2) * px - 1], fill=fill + (255,))
    if alpha < 1:
        a = np.array(im); a[:, :, 3] = (a[:, :, 3] * alpha).astype(np.uint8); im = Image.fromarray(a)
    return im


# ---------- 合成 ----------
def _rot(layer, deg, pivot):
    if abs(deg) < 1e-3:
        return layer
    return layer.rotate(deg, resample=Image.BICUBIC, center=pivot)


RAW = False


def frame(eyes='open', tail=0.0, head=0.0, head_dy=0, sx=1.0, sy=1.0, dy=0, rot=0.0, icons=(), back=(), front=(), no_tail=False):
    cat = Image.new('RGBA', (P.W, P.H), (0, 0, 0, 0))
    if not no_tail:
        cat.alpha_composite(_rot(TAIL, tail, TAIL_PIVOT))
    cat.alpha_composite(BODY)
    h = _rot(HEADS[eyes], head, HEAD_PIVOT)
    if head_dy:
        hh = Image.new('RGBA', h.size, (0, 0, 0, 0)); hh.alpha_composite(h, (0, head_dy)); h = hh
    cat.alpha_composite(h)

    cv = Image.new('RGBA', (CANVAS, CANVAS), (0, 0, 0, 0))
    cv.alpha_composite(cat, OFF)
    # 以脚底为锚点做缩放（呼吸、伸懒腰、挤压）
    if sx != 1 or sy != 1:
        nw, nh = int(CANVAS * sx), int(CANVAS * sy)
        sc = cv.resize((nw, nh), Image.LANCZOS)
        cv = Image.new('RGBA', (CANVAS, CANVAS), (0, 0, 0, 0))
        cv.alpha_composite(sc, (int(FOOT[0] - FOOT[0] * sx), int(FOOT[1] - FOOT[1] * sy))) if nh <= CANVAS else \
            cv.paste(sc.crop((0, nh - CANVAS, nw, nh)), (int(FOOT[0] - FOOT[0] * sx), 0))
    if rot:
        cv = cv.rotate(rot, resample=Image.BICUBIC, center=FOOT)
    if dy:
        sh = Image.new('RGBA', (CANVAS, CANVAS), (0, 0, 0, 0)); sh.alpha_composite(cv, (0, 0) if dy == 0 else (0, 0));
        sh = Image.new('RGBA', (CANVAS, CANVAS), (0, 0, 0, 0))
        src = cv.crop((0, max(0, -dy), CANVAS, CANVAS - max(0, dy)))
        sh.paste(src, (0, max(0, dy)))
        cv = sh
    if back or front:
        fin = Image.new('RGBA', (CANVAS, CANVAS), (0, 0, 0, 0))
        for im, pos in back: fin.alpha_composite(im, pos)
        fin.alpha_composite(cv)
        for im, pos in front: fin.alpha_composite(im, pos)
        cv = fin
    for name, x, y, s, a in icons:
        ic = icon(name, s, a)
        cv.alpha_composite(ic, (int(x - ic.width / 2), int(y - ic.height / 2)))
    return cv if RAW else cv.resize((CELL, CELL), Image.LANCZOS)


# ---------- 动作定义 ----------
TAU = 2 * math.pi
HEAD_TOP = OFF[1] + 150           # 头顶在画布中的 y
RIGHT = OFF[0] + 930             # 头部右上方放道具的 x


def s_idle(n=12):
    return [frame(tail=3 * math.sin(TAU * i / n), sy=1 + 0.012 * math.sin(TAU * i / n)) for i in range(n)]


def s_blink():
    return [frame('open'), frame('closed'), frame('closed'), frame('open')]


def s_happy(n=8):
    out = []
    for i in range(n):
        t = i / n; b = abs(math.sin(TAU * t))
        hearts = [('heart', RIGHT + 30 * math.sin(TAU * (t + k / 2)), HEAD_TOP + 60 - 260 * ((t + k / 2) % 1), 0.9, min(1, 2.5 * (1 - (t + k / 2) % 1))) for k in range(2)]
        out.append(frame('happy', tail=6 * math.sin(2 * TAU * t), dy=-int(40 * b), sy=1 - 0.03 * (1 - b), icons=hearts))
    return out


def s_curious(n=8):
    out = []
    for i in range(n):
        t = i / n; ang = 5 * min(1, math.sin(math.pi * t) * 1.6)
        q = [('question', RIGHT + 30, HEAD_TOP - 20 * math.sin(math.pi * t), 1.2, min(1, 3 * math.sin(math.pi * t)))]
        out.append(frame(head=ang, tail=2 * math.sin(TAU * t), icons=q))
    return out


def s_remind(n=8):
    """久坐提醒：跳起来 + 感叹号。"""
    seq = [(0, 0.94, 1.05), (-60, 1.04, 0.97), (-110, 1.05, 0.96), (-120, 1.0, 1.0),
           (-80, 1.0, 1.0), (0, 0.92, 1.06), (0, 1.0, 1.0), (0, 1.0, 1.0)]
    out = []
    for i, (dy, sy, sx) in enumerate(seq[:n]):
        ex = [('excl', RIGHT + 10, HEAD_TOP - 10 + dy + (8 if i % 2 else 0), 1.3, 1.0),
              ('excl', RIGHT + 95, HEAD_TOP + 25 + dy + (0 if i % 2 else 8), 1.0, 1.0)]
        out.append(frame(tail=4 * math.sin(TAU * i / n), dy=dy, sy=sy, sx=sx, icons=ex))
    return out


def s_stretch(n=8):
    out = []
    for i in range(n):
        k = math.sin(math.pi * i / (n - 1))
        out.append(frame('closed' if 0.2 < k else 'open', sy=1 + 0.12 * k, sx=1 - 0.05 * k, tail=6 * k))
    return out


def s_sleep(n=12):
    out = []
    for i in range(n):
        t = i / n
        zs = [('z', RIGHT - 40 + 150 * ((t + k / 3) % 1), HEAD_TOP + 60 - 170 * ((t + k / 3) % 1),
               0.7 + 0.5 * ((t + k / 3) % 1), min(1, 3 * (1 - (t + k / 3) % 1))) for k in range(3)]
        out.append(frame('closed', head=-3, head_dy=12, sy=0.94 + 0.012 * math.sin(TAU * t), tail=1.5 * math.sin(TAU * t), icons=zs))
    return out


def s_eat(n=8):
    """拖文件喂食：文件靠近嘴巴变小，头一点一点地嚼。"""
    out = []
    mouth = (OFF[0] + 545, OFF[1] + 470)
    for i in range(n):
        t = i / (n - 1)
        doc = [('doc', mouth[0] + 330 * (1 - t) + 40, mouth[1] - 60 * (1 - t), 0.9 * (1 - t) + 0.25, 1 - t * 0.8)] if t < 0.9 else []
        chew = 12 if i % 2 else 0
        out.append(frame('happy' if i >= n // 2 else 'open', head_dy=chew, tail=3 * math.sin(TAU * t), icons=doc))
    return out


def s_tired(n=8):
    out = []
    for i in range(n):
        t = i / n
        sw = [('sweat', RIGHT - 110, HEAD_TOP + 70 + 70 * t, 1.0, 1 - t * 0.6)]
        out.append(frame('tired', head=-2, head_dy=8, sy=0.97 + 0.01 * math.sin(TAU * t), icons=sw))
    return out


def s_walk(n=8):
    out = []
    for i in range(n):
        t = i / n
        out.append(frame(rot=4 * math.sin(TAU * t), dy=-int(18 * abs(math.sin(TAU * t))), tail=8 * math.sin(TAU * t + 1)))
    return out


def s_hide(n=8):
    """躲起来：慢慢沉到屏幕底下（开会 / 投屏时用，倒放即为冒出来）。"""
    return [frame('open' if i < 3 else 'closed', dy=int(1500 * (i / (n - 1)) ** 1.6 * 0.95)) for i in range(n)]


import props
BOX_BACK, BOX_FRONT = props.box(k=7)
LAPTOP = props.laptop()
YARNS = [props.yarn(k=10, spin=i) for i in range(4)]


def s_surprised(n=8):
    seq = [(0, 1, 1, 0), (-70, 1.06, .95, 0), (-50, 1.03, .98, 0), (0, .95, 1.04, 0), (0, 1, 1, 2), (0, 1, 1, -2), (0, 1, 1, 1), (0, 1, 1, 0)]
    out = []
    for i, (dy, sy, sx, r) in enumerate(seq[:n]):
        pop = 1.2 if i in (1, 2) else 1.0
        ic = [('excl', RIGHT + 0, HEAD_TOP - 20 + dy, pop, 1), ('excl', RIGHT + 80, HEAD_TOP + dy, pop * .85, 1)] if i else []
        out.append(frame(dy=dy, sy=sy, sx=sx, rot=r, icons=ic))
    return out


def s_sad(n=8):
    out = []
    for i in range(n):
        t = i / n; p = 1 + .12 * math.sin(TAU * t)
        out.append(frame('tired', head=-2, head_dy=14, sy=.96, tail=-2 + math.sin(TAU * t),
                         icons=[('broken', RIGHT, HEAD_TOP + 10 + 6 * math.sin(TAU * t), .9 * p, 1)]))
    return out


def s_grumpy(n=8):
    out = []
    for i in range(n):
        t = i / n
        out.append(frame('tired', rot=1.5 * (1 if i % 2 else -1), tail=10 * math.sin(2 * TAU * t),
                         icons=[('scribble', RIGHT + 10 + 8 * math.sin(2 * TAU * t), HEAD_TOP, .9 + .1 * math.sin(2 * TAU * t), 1)]))
    return out


def s_sing(n=8):
    out = []
    for i in range(n):
        t = i / n
        notes = [('note', RIGHT - 20 + 60 * ((t + k / 2) % 1), HEAD_TOP + 80 - 220 * ((t + k / 2) % 1), .85,
                  min(1, 3 * (1 - (t + k / 2) % 1))) for k in range(2)]
        out.append(frame('happy', rot=4 * math.sin(TAU * t), head=3 * math.sin(TAU * t), tail=6 * math.sin(TAU * t), icons=notes))
    return out


def s_celebrate(n=8):
    out = []
    spots = [(OFF[0] + 150, HEAD_TOP + 40), (RIGHT + 40, HEAD_TOP - 20), (OFF[0] + 120, HEAD_TOP + 380), (RIGHT + 90, HEAD_TOP + 330)]
    for i in range(n):
        t = i / n; b = abs(math.sin(TAU * t))
        sp = [('sparkle', x, y, .7 + .5 * abs(math.sin(TAU * t + j)), 1) for j, (x, y) in enumerate(spots) if (i + j) % 2 == 0]
        out.append(frame('happy', dy=-int(90 * b), sy=1 - .05 * (1 - b) + .03 * b, sx=1 + .03 * (1 - b), tail=10 * math.sin(TAU * t), icons=sp))
    return out


def s_box(n=12):
    bx = (FOOT[0] - BOX_FRONT.width // 2 + 20, CANVAS - BOX_FRONT.height)
    out = []
    for i in range(n):
        t = i / n
        zs = [('z', RIGHT - 20 + 120 * ((t + k / 3) % 1), HEAD_TOP + 330 - 170 * ((t + k / 3) % 1),
               .6 + .4 * ((t + k / 3) % 1), min(1, 3 * (1 - (t + k / 3) % 1))) for k in range(3)]
        out.append(frame('closed', head=-3, head_dy=10, sy=.9 + .012 * math.sin(TAU * t), dy=300, icons=zs, no_tail=True,
                         back=[(BOX_BACK, bx)], front=[(BOX_FRONT, bx)]))
    return out


def s_work(n=8):
    pos = (FOOT[0] - LAPTOP.width // 2 + 20, CANVAS - 60 - LAPTOP.height)
    out = []
    for i in range(n):
        t = i / n
        ic = [('sparkle', RIGHT + 30, HEAD_TOP + 60, .6, 1)] if i in (6, 7) else []
        out.append(frame(head_dy=10 if i % 2 else 0, head=1.5 * math.sin(TAU * t), tail=3 * math.sin(TAU * t), dy=40,
                         icons=ic, front=[(LAPTOP, pos)]))
    return out


def s_play(n=12):
    out = []
    for i in range(n):
        t = i / n; x = math.sin(TAU * t)
        y = YARNS[i % 4]
        pos = (int(FOOT[0] - y.width // 2 - 380 * x - 40), CANVAS - 70 - y.height)
        out.append(frame(head=5 * x, tail=12 * math.sin(TAU * t + 1), rot=1.5 * x, eyes='open', front=[(y, pos)]))
    return out


STATES = [
    ('idle', '待机', s_idle, 8, True),
    ('blink', '眨眼', s_blink, 10, False),
    ('happy', '开心 / 被摸头', s_happy, 10, True),
    ('curious', '好奇 / 思考', s_curious, 8, True),
    ('remind', '久坐提醒', s_remind, 10, True),
    ('stretch', '伸懒腰', s_stretch, 8, False),
    ('sleep', '睡觉 / 专注陪伴', s_sleep, 6, True),
    ('eat', '吃文件', s_eat, 8, False),
    ('tired', '累了 / 加班', s_tired, 6, True),
    ('walk', '走动', s_walk, 10, True),
    ('hide', '躲起来', s_hide, 12, False),
    ('surprised', '吓一跳', s_surprised, 12, False),
    ('sad', '伤心', s_sad, 6, True),
    ('grumpy', '烦躁', s_grumpy, 10, True),
    ('sing', '哼歌', s_sing, 8, True),
    ('celebrate', '撒花庆祝', s_celebrate, 10, True),
    ('box', '纸箱里睡觉', s_box, 6, True),
    ('work', '认真工作', s_work, 8, True),
    ('play', '玩毛线球', s_play, 10, True),
]

if __name__ == '__main__':
    os.makedirs(f'{OUT}/frames', exist_ok=True)
    rows = []
    for key, label, fn, fps, loop in STATES:
        fr = fn(); rows.append((key, label, fr, fps, loop))
        os.makedirs(f'{OUT}/frames/{key}', exist_ok=True)
        for i, f in enumerate(fr):
            f.save(f'{OUT}/frames/{key}/{i:02d}.png')
        print(key, len(fr))
    cols = max(len(r[2]) for r in rows)
    sheet = Image.new('RGBA', (cols * CELL, len(rows) * CELL), (0, 0, 0, 0))
    meta = {'name': 'tuanzi', 'displayName': '团子', 'cell': [CELL, CELL], 'columns': cols, 'states': {}}
    for r, (key, label, fr, fps, loop) in enumerate(rows):
        for c, f in enumerate(fr):
            sheet.alpha_composite(f, (c * CELL, r * CELL))
        meta['states'][key] = {'label': label, 'row': r, 'frames': len(fr), 'fps': fps, 'loop': loop}
    sheet.save(f'{OUT}/spritesheet.png', optimize=True)
    sheet.save(f'{OUT}/spritesheet.webp', quality=92, method=6)
    json.dump(meta, open(f'{OUT}/pet.json', 'w'), ensure_ascii=False, indent=2)
    # 校验用的总览图
    prev = Image.new('RGBA', sheet.size, (235, 240, 232, 255)); prev.alpha_composite(sheet)
    prev.convert('RGB').resize((sheet.width // 2, sheet.height // 2)).save(f'{OUT}/contact.png')
