"""精修红框里的 6 个动作，并输出成可以追加到桌宠精灵图里的行。
- 贴脸只用相似变换（旋转 + 等比缩放 + 平移），脸不会被拉斜、变形；
- 侧身走：两帧统一用同一个 3/4 侧脸的头，走起来头不会来回扭；
- 每个动作加细节动画：走路颠步、背影甩尾巴、蜷睡呼吸、歪头眨眼、打字爪子上下敲。"""
import json, math, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
import numpy as np, cv2
from PIL import Image

sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import ref_face as v3, gen

U = v3.U
CELL = 320
GROUND = CELL - int(80 * CELL / 1500)
CX = 160
TAU = 2 * math.pi
K = CELL / 1500

POSE = dict(v3.POSE)
POSE['walk_b'] = ((243, 78), (277, 78), (265, 93), 'open', False, 1.0)


def transplant(img, L, R, face='open', muzzle=True, nose=None):
    """相似变换贴脸：由两只眼睛决定旋转和大小，脸型保持原样。"""
    src = np.float32([v3.ORIG_L, v3.ORIG_R])
    dst = np.float32([[p[0] * U, p[1] * U] for p in (L, R)])
    vs, vd = src[1] - src[0], dst[1] - dst[0]
    s = np.linalg.norm(vd) / np.linalg.norm(vs)
    a = math.atan2(vd[1], vd[0]) - math.atan2(vs[1], vs[0])
    ca, sa = s * math.cos(a), s * math.sin(a)
    M = np.float32([[ca, -sa, 0], [sa, ca, 0]])
    M[:, 2] = dst[0] - M[:, :2] @ src[0]
    h, w = img.shape[:2]
    f = cv2.warpAffine(v3.FACES[face], M, (w, h), flags=cv2.INTER_AREA, borderValue=(0, 0, 0, 0))
    mk = cv2.warpAffine(v3.MASKS[muzzle], M, (w, h), flags=cv2.INTER_LINEAR) * (img[:, :, 3] / 255.0)
    out = img.astype(np.float32)
    for c in range(3):
        out[:, :, c] = out[:, :, c] * (1 - mk) + f[:, :, c] * mk
    return out.astype(np.uint8)


def prep(name, face=None):
    img = v3.crop(name)
    if name in POSE:
        L, R, N, f0, mz, k = POSE[name]
        img = transplant(img, L, R, face or f0, mz)
        img = v3.proportion(img, L, R, N, k)
    return img


def trim(img):
    ys, xs = np.where(img[:, :, 3] > 10)
    return img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


# ---------- 侧身走：把 walk_b 的 3/4 侧脸头换到 walk_a 身上 ----------
def head_swap(face='open'):
    a = v3.crop('walk_a')
    b = transplant(v3.crop('walk_b'), (243, 78), (277, 78), face, False)
    h, w = a.shape[:2]
    m = np.zeros((h, w), np.uint8)
    cv2.ellipse(m, (int(258 * U), int(80 * U)), (int(50 * U), int(46 * U)), 0, 0, 360, 255, -1)
    m = cv2.GaussianBlur(m, (0, 0), 3 * U).astype(np.float32) / 255
    # walk_b 的头中心约 (256, 80)，walk_a 的头中心约 (262, 86)：平移对齐
    T = np.float32([[1, 0, 6 * U], [0, 1, 6 * U]])
    hb = cv2.warpAffine(b, T, (w, h), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    mk = cv2.warpAffine(m, T, (w, h))
    head = hb.copy(); head[:, :, 3] = (hb[:, :, 3] * mk).astype(np.uint8)
    # 先把 walk_a 自己的头擦掉一圈，再盖上新头，避免露出两个耳朵
    a2 = a.copy()
    erase = cv2.warpAffine(cv2.erode((m > .5).astype(np.uint8) * 255, np.ones((9, 9), np.uint8)), T, (w, h))
    a2[:, :, 3] = np.where(erase > 0, 0, a2[:, :, 3])
    return v3._over(head, a2)


# ---------- 放进 320 格子 ----------
G = None


def to_pil(img):
    return Image.fromarray(trim(img))


def place(im, dx=0, dy=0, rot=0.0, sx=1.0, sy=1.0, mirror=False, cx=CX, pivot=None):
    if mirror:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    nw, nh = max(1, int(im.width * G * sx)), max(1, int(im.height * G * sy))
    small = im.resize((nw, nh), Image.LANCZOS)
    big = Image.new('RGBA', (CELL * 2, CELL * 2), (0, 0, 0, 0))
    x, y = CELL // 2 + cx - nw // 2 + dx, CELL // 2 + GROUND - nh + dy
    big.alpha_composite(small, (x, y))
    if rot:
        big = big.rotate(rot, resample=Image.BICUBIC, center=pivot or (x + nw / 2, CELL // 2 + GROUND))
    return big.crop((CELL // 2, CELL // 2, CELL // 2 + CELL, CELL // 2 + CELL))


def icon(cell, name, x, y, s=1.0, a=1.0):
    ic = gen.icon(name, s, a)
    ic = ic.resize((max(1, int(ic.width * K)), max(1, int(ic.height * K))), Image.LANCZOS)
    cell.alpha_composite(ic, (int(x - ic.width / 2), int(y - ic.height / 2)))
    return cell


def top(im):
    return GROUND - int(im.height * G)


# ---------- 局部小动画 ----------
def split_region(img, poly, blur=2.5, band=16):
    """切出一块（软边）。剩下的部分在“切口”（这块和身体相连的那条边）附近保留一条原图像素，
    这块转动时切口不会露出缝；而这块伸到身体外面的轮廓照常去掉，不会留下重影。"""
    h, w = img.shape[:2]
    m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [(np.array(poly, np.float32) * U).astype(np.int32)], 255)
    soft = cv2.GaussianBlur(m, (0, 0), 0.6 * U).astype(np.float32) / 255
    ring = cv2.dilate(m, np.ones((5, 5), np.uint8)) - m
    cut = ((ring > 0) & (img[:, :, 3] > 200)).astype(np.uint8) * 255
    keep = cv2.dilate(cut, np.ones((int(band * U), int(band * U)), np.uint8))
    inner = ((m > 0) & (keep == 0)).astype(np.uint8) * 255
    inner = cv2.GaussianBlur(inner, (0, 0), U).astype(np.float32) / 255
    part = img.copy(); part[:, :, 3] = (img[:, :, 3] * soft).astype(np.uint8)
    rest = img.copy(); rest[:, :, 3] = (img[:, :, 3] * (1 - inner)).astype(np.uint8)
    return part, rest


def rotate_part(part, pivot, ang):
    h, w = part.shape[:2]
    M = cv2.getRotationMatrix2D((pivot[0] * U, pivot[1] * U), ang, 1.0)
    return cv2.warpAffine(part, M, (w, h), flags=cv2.INTER_CUBIC, borderValue=(0, 0, 0, 0))


def shift_part(part, dx, dy):
    h, w = part.shape[:2]
    return cv2.warpAffine(part, np.float32([[1, 0, dx * U], [0, 1, dy * U]]), (w, h), flags=cv2.INTER_CUBIC, borderValue=(0, 0, 0, 0))


def build():
    global G
    sit = prep('sit')
    G = 262 / trim(sit).shape[0]
    S = {}

    # 1-2 侧身走路：只用一个姿势（同一个头和身体），四条腿分别绕肩、髋前后摆动，
    #     对角线两条腿同相（猫的真实步态），身体随步伐轻微上下、尾巴跟着晃
    base = prep('walk_b')
    legs = {  # 区域、旋转中心、相位（+1 / -1）
        'rear_near':  ([(64, 168), (106, 168), (106, 208), (64, 208)], (85, 170), 1),
        'rear_far':   ([(106, 174), (140, 174), (140, 192), (106, 192)], (122, 175), -1),
        'front_near': ([(168, 170), (216, 170), (216, 208), (168, 208)], (190, 172), -1),
        'front_far':  ([(224, 160), (292, 160), (292, 206), (238, 206), (224, 182)], (238, 164), 1),
    }
    tail_poly = [(0, 0), (70, 0), (70, 146), (36, 156), (0, 156)]
    parts, rest = {}, base
    for k_, (poly, piv, ph) in legs.items():
        p, rest = split_region(rest, poly, blur=1.2)
        parts[k_] = (p, piv, ph)
    tail, rest = split_region(rest, tail_poly, blur=2)
    fr = []
    n = 8
    for i in range(n):
        t = i / n
        sw = math.sin(TAU * t)
        img = rotate_part(tail, (72, 128), 5 * math.sin(TAU * t + 1.2))
        img = v3._over(rest, img)
        for k_, (p, piv, ph) in parts.items():
            img = v3._over(rotate_part(p, piv, 18 * ph * sw), img)
        bob = -int(round(3 * abs(math.cos(TAU * t))))
        fr.append(img)
    # 统一裁剪框，保证每帧位置一致
    al = np.max(np.stack([f[:, :, 3] for f in fr]), axis=0)
    ys, xs = np.where(al > 10)
    frames = []
    for i, f in enumerate(fr):
        im = Image.fromarray(f[ys.min():ys.max() + 1, xs.min():xs.max() + 1])
        frames.append(place(im, dy=-int(round(3 * abs(math.cos(TAU * i / n))))))
    S['walk_right'] = ('侧身走路（向右）', frames, 10, True)
    S['walk_left'] = ('侧身走路（向左）', [f.transpose(Image.FLIP_LEFT_RIGHT) for f in frames], 10, True)

    # 3 背过身闹别扭：尾巴不耐烦地甩，身体随呼吸起伏
    back = v3.crop('back')
    tail, body = split_region(back, [(163, 180), (214, 180), (214, 266), (158, 266), (152, 244), (160, 214)], blur=1.5)
    frames = []
    for i in range(8):
        ang = 10 * math.sin(TAU * i / 8)
        im = to_pil(v3._over(rotate_part(tail, (158, 244), ang), body))
        c = place(im, sy=1 + .01 * math.sin(TAU * i / 8))
        if i % 4 < 2:
            icon(c, 'scribble', CX + 70, top(im) + 18, .8)
        frames.append(c)
    S['sulk'] = ('背过身闹别扭', frames, 7, True)

    # 4 蜷成一团睡：慢呼吸 + Zzz
    cu = to_pil(prep('curl'))
    frames = []
    for i in range(10):
        t = i / 10
        c = place(cu, sy=1 + .03 * math.sin(TAU * t), sx=1 - .008 * math.sin(TAU * t))
        for k in range(3):
            p = (t + k / 3) % 1
            icon(c, 'z', CX + 55 + 45 * p, top(cu) + 15 - 55 * p, .6 + .4 * p, min(1, 3 * (1 - p)))
        frames.append(c)
    S['curl_sleep'] = ('蜷成一团睡', frames, 5, True)

    # 5 歪头疑惑：身体轻轻左右晃，问号一跳一跳，中间眨一次眼
    q, qc = to_pil(prep('question')), to_pil(prep('question', 'closed'))
    frames = []
    for i in range(8):
        im = qc if i == 5 else q
        c = place(im, rot=2.2 * math.sin(TAU * i / 8))
        icon(c, 'question', CX + 80, top(q) + 22 - 8 * abs(math.sin(TAU * i / 8)), 1.0)
        frames.append(c)
    S['puzzled'] = ('歪头疑惑', frames, 6, True)

    # 6 认真打字：前爪上下敲键盘，头跟着节奏轻点，偶尔眨眼
    lp = prep('laptop'); lpc = prep('laptop', 'closed')
    frames = []
    pattern = [0, -5, 0, -4, 0, -5, -2, 0, -5, 0]
    for i, dy in enumerate(pattern):
        base = lpc if i == 6 else lp
        paw, rest = split_region(base, [(146, 148), (190, 148), (190, 180), (146, 180)], blur=1.5)
        img = v3._over(shift_part(paw, 0, dy), rest)
        c = place(to_pil(img), dy=-1 if i % 2 else 0)
        frames.append(c)
    S['typing'] = ('认真打字', frames, 10, True)
    return S


if __name__ == '__main__':
    # 生成 6 个动作，并追加到 assets/cat/sprites 的精灵图后面（已存在同名动作则覆盖那一行）
    S = build()
    sprites = HERE.parents[2] / 'assets' / 'cat' / 'sprites'
    meta = json.load(open(sprites / 'pet.json', encoding='utf-8'))
    sheet = Image.open(sprites / 'spritesheet.webp').convert('RGBA')
    cols = meta['columns']
    rows = sheet.height // CELL
    for k, (label, fr, fps, loop) in S.items():
        if k in meta['states']:
            row = meta['states'][k]['row']
        else:
            row = rows; rows += 1
            grown = Image.new('RGBA', (cols * CELL, rows * CELL), (0, 0, 0, 0)); grown.alpha_composite(sheet); sheet = grown
        clear = Image.new('RGBA', (cols * CELL, CELL), (0, 0, 0, 0))
        sheet.paste(clear, (0, row * CELL))
        for c, f in enumerate(fr):
            sheet.alpha_composite(f, (c * CELL, row * CELL))
        meta['states'][k] = {'label': label, 'row': row, 'frames': len(fr), 'fps': fps, 'loop': loop}
    sheet.save(sprites / 'spritesheet.webp', quality=92, method=6)
    json.dump(meta, open(sprites / 'pet.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('updated', list(S))
