"""参考动作表 → 团子形象（第三版）：以参考动作表的姿势为底，
1) 整体校色到团子原图；
2) 把团子原图的脸（蓝眼睛、额头分叉白纹、粉鼻子、白嘴套）按每个姿势的眼睛、鼻子位置仿射贴上去；
3) 把身体相对放大一点，让头身比例接近原图（参考表的头偏大）；
4) 再做成动画（呼吸、眨眼、摆动、像素小表情）。"""
import json, math, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
import numpy as np, cv2
from PIL import Image

sys.path.insert(0, str(HERE.parent))
import parts as PT, gen, props

U = 4                                   # 处理时放大倍数
TAU = 2 * math.pi
REF = np.array(Image.open(HERE.parents[2] / 'assets/cat/sprite_sheet_reference.png').convert('RGBA'))
SRC = np.array(PT.SRC)
ORIG_L, ORIG_R, ORIG_N = (441, 311), (628, 311), (542, 395)

FACES = {'open': SRC, 'closed': np.array(PT.eyes_closed()), 'happy': np.array(PT.eyes_happy()),
         'tired': np.array(PT.eyes_tired())}

BOX = json.load(open(HERE / 'boxes.json'))
BOX.update({'walk_a': (618, 62, 310, 217), 'walk_b': (954, 67, 307, 215), 'back': (1311, 21, 216, 276),
            'belly': (1216, 820, 280, 176)})

# 姿势：眼左、眼右、鼻子（参考表裁剪框内坐标）、表情、是否贴嘴套、身体放大倍数
POSE = {
    'sit':       ((69, 81), (115, 81), (95, 98), 'open', True, 1.22),
    'alert':     ((52, 73), (87, 84), (63, 95), 'open', True, 1.22),
    'loaf':      ((77, 90), (117, 93), (95, 108), 'open', True, 1.12),
    'wave':      ((57, 89), (97, 74), (82, 97), 'open', True, 1.22),
    'curl':      ((70, 128), (110, 118), (97, 140), 'closed', False, 1.12),
    'flat':      ((70, 82), (108, 70), (97, 87), 'closed', False, 1.12),
    'loaf_love': ((68, 75), (113, 75), (92, 90), 'tired', True, 1.12),
    'mouse':     ((58, 110), (90, 117), (68, 130), 'open', False, 1.12),
    'question':  ((103, 88), (135, 70), (128, 92), 'open', True, 1.22),
    'cheer':     ((93, 62), (135, 62), (119, 71), 'happy', False, 1.22),
    'grumpy':    ((67, 82), (108, 78), (90, 96), 'tired', True, 1.22),
    'crouch':    ((78, 128), (112, 120), (91, 143), 'open', True, 1.12),
    'sad':       ((53, 90), (96, 90), (77, 103), 'open', True, 1.22),
    'surprised': ((63, 72), (100, 72), (82, 86), 'open', True, 1.22),
    'box':       ((95, 128), (135, 112), (118, 137), 'closed', False, 1.0),
    'laptop':    ((173, 88), (212, 88), (196, 105), 'open', False, 1.12),
    'sing':      ((68, 62), (117, 62), (92, 73), 'happy', False, 1.22),
}


# ---------- 1. 校色 ----------
def _lab(rgb):
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)


def color_transfer(a, s):
    a = a.copy()
    Ls, Lo = _lab(a[:, :, :3]), _lab(s[:, :, :3])
    m1, m2 = a[:, :, 3] > 200, s[:, :, 3] > 200
    out = (Ls - Ls[m1].mean(0)) / Ls[m1].std(0) * Lo[m2].std(0) + Lo[m2].mean(0)
    a[:, :, :3] = cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    return a


FIXED = color_transfer(REF, SRC)


def crop(name, extra=0):
    """裁出姿势，只留猫（和贴在身上的道具），返回 (RGBA 放大 U 倍, 左上角偏移)。"""
    x, y, w, h = BOX[name]
    arr = FIXED[y:y + h, x:x + w]
    m = (arr[:, :, 3] > 30).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(m, np.ones((3, 3), np.uint8)))
    order = np.argsort(-st[1:, cv2.CC_STAT_AREA]) + 1
    arr = arr.copy(); arr[~np.isin(lab, order[:1 + extra]), 3] = 0
    up = cv2.resize(arr, (w * U, h * U), interpolation=cv2.INTER_LANCZOS4)
    up[:, :, 3] = np.where(up[:, :, 3] < 16, 0, up[:, :, 3])
    return up


# ---------- 2. 贴脸 ----------
def _face_mask(muzzle=True):
    m = np.zeros(SRC.shape[:2], np.uint8)
    for c in (ORIG_L, ORIG_R):
        cv2.circle(m, c, 64, 255, -1)
    cv2.fillPoly(m, [np.array([(495, 205), (570, 205), (604, 330), (606, 418), (478, 418), (482, 330)], np.int32)], 255)
    if muzzle:
        cv2.ellipse(m, (544, 432), (98, 48), 0, 0, 360, 255, -1)
    return cv2.GaussianBlur(m, (31, 31), 0).astype(np.float32) / 255


MASKS = {True: _face_mask(True), False: _face_mask(False)}


def transplant(img, L, R, N, face='open', muzzle=True):
    src = np.float32([ORIG_L, ORIG_R, ORIG_N])
    dst = np.float32([[p[0] * U, p[1] * U] for p in (L, R, N)])
    M = cv2.getAffineTransform(src, dst)
    h, w = img.shape[:2]
    f = cv2.warpAffine(FACES[face], M, (w, h), flags=cv2.INTER_AREA if np.linalg.det(M[:, :2]) < 1 else cv2.INTER_CUBIC,
                       borderValue=(0, 0, 0, 0))
    mk = cv2.warpAffine(MASKS[muzzle], M, (w, h), flags=cv2.INTER_LINEAR) * (img[:, :, 3] / 255.0)
    out = img.astype(np.float32)
    for c in range(3):
        out[:, :, c] = out[:, :, c] * (1 - mk) + f[:, :, c] * mk
    return out.astype(np.uint8)


# ---------- 3. 调头身比例 ----------
def proportion(img, L, R, N, k):
    """调头身比例：沿“头 → 身体”方向，把脖子以下的部分拉长 k 倍，头保持原样。
    只在一个方向上做平滑的线性拉伸，轮廓不会断开或出现拖影。"""
    if k == 1.0:
        return img
    L, R, N = [np.array(p, np.float32) * U for p in (L, R, N)]
    mid = (L + R) / 2
    d = np.linalg.norm(R - L)
    down = (N - mid) / (np.linalg.norm(N - mid) + 1e-6)
    ys, xs = np.where(img[:, :, 3] > 40)
    cen = np.array([xs.mean(), ys.mean()], np.float32)
    u = cen - mid
    u = u / (np.linalg.norm(u) + 1e-6)
    if np.dot(u, down) < 0.2:                       # 身体在头的侧面（趴着）时，以身体方向为准
        u = u
    s0 = 1.15 * d                                    # 从脖子开始拉伸
    h, w = img.shape[:2]
    ext = int(max(h, w) * (k - 1)) + 8
    H2, W2 = h + 2 * ext, w + 2 * ext
    yy, xx = np.mgrid[0:H2, 0:W2].astype(np.float32)
    px, py = xx - ext - mid[0], yy - ext - mid[1]
    sp = px * u[0] + py * u[1]                       # 沿身体方向的坐标
    band = 0.35 * d                                  # 平滑过渡带
    t = np.clip((sp - s0) / band, 0, 1)
    t = t * t * (3 - 2 * t)
    beyond = np.maximum(sp - s0, 0)
    src_sp = np.where(sp <= s0, sp, s0 + beyond / (1 + (k - 1) * t))
    delta = src_sp - sp
    fx = xx - ext + delta * u[0]
    fy = yy - ext + delta * u[1]
    return cv2.remap(img, fx, fy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))


def _over(top, bottom):
    ta = top[:, :, 3:4].astype(np.float32) / 255
    ba = bottom[:, :, 3:4].astype(np.float32) / 255
    oa = ta + ba * (1 - ta)
    rgb = (top[:, :, :3] * ta + bottom[:, :, :3] * ba * (1 - ta)) / np.maximum(oa, 1e-6)
    return np.dstack([rgb, oa * 255]).clip(0, 255).astype(np.uint8)


def build_pose(name, face=None, extra=0):
    img = crop(name, extra)
    if name in POSE:
        L, R, N, f0, mz, k = POSE[name]
        img = transplant(img, L, R, N, face or f0, mz)
        img = proportion(img, L, R, N, k)
    ys, xs = np.where(img[:, :, 3] > 10)
    return Image.fromarray(img[ys.min():ys.max() + 1, xs.min():xs.max() + 1])


if __name__ == '__main__':
    names = list(POSE) + ['walk_a', 'back', 'belly']
    cell = 320
    tiles = []
    for nm in names:
        im = build_pose(nm)
        s = 262 / 4 / 290                    # 粗略统一大小，只用于检查
        im = im.resize((int(im.width * s * 4 * 0.27), int(im.height * s * 4 * 0.27)), Image.LANCZOS)
        tiles.append(im)
    W = 6
    out = Image.new('RGBA', (W * 300, ((len(tiles) + W - 1) // W) * 300), (235, 240, 232, 255))
    for i, t in enumerate(tiles):
        out.alpha_composite(t, ((i % W) * 300 + (300 - t.width) // 2, (i // W) * 300 + 290 - t.height))
    out.convert('RGB').save(HERE / 'check.png')
    print('ok')
