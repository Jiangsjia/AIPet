"""把单张形象图拆成图层，并生成眼睛的各种变体。所有状态都由这些图层合成，保证形象一致。"""
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter

from pathlib import Path
SRC = Image.open(Path(__file__).with_name('src.png')).convert('RGBA')
W, H = SRC.size
EYES = [(440, 310), (627, 310)]   # 左右眼中心（原图坐标）
EYE_R = 44
LINE = (28, 16, 14, 255)          # 闭眼线条颜色（接近原图描边）


def _arr(im):
    return np.array(im).astype(np.float32)


def tail_mask():
    """尾巴：右下区域内偏深的棕色像素。"""
    a = np.array(SRC)
    rgb = a[:, :, :3].astype(int); al = a[:, :, 3]
    lum = rgb.mean(axis=2)
    m = np.zeros((H, W), np.uint8)
    region = np.zeros((H, W), bool); region[780:, 800:] = True
    m[region & (lum < 150) & (al > 0)] = 255
    # 只保留最大连通块，再闭运算填洞
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    k = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
    m = np.where(lab == k, 255, 0).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    return Image.fromarray(m).filter(ImageFilter.GaussianBlur(2))


def head_mask():
    """头部：脖子以上，下沿做羽化，方便歪头时与身体融合。"""
    m = np.zeros((H, W), np.float32)
    top, bot = 440, 540
    m[:top] = 1
    for y in range(top, bot):
        m[y] = 1 - (y - top) / (bot - top)
    return Image.fromarray((m * 255).astype(np.uint8))


def split(mask, im=None):
    im = im or SRC
    a = np.array(im).copy()
    mk = np.array(mask).astype(np.float32) / 255
    part = a.copy(); part[:, :, 3] = (a[:, :, 3] * mk).astype(np.uint8)
    rest = a.copy(); rest[:, :, 3] = (a[:, :, 3] * (1 - mk)).astype(np.uint8)
    return Image.fromarray(part), Image.fromarray(rest)


def _inpaint_eyes(im, frac_top=1.0):
    """把眼睛区域用周围的面罩毛色填平。frac_top<1 时只填上半部分（半闭眼）。"""
    a = np.array(im)
    rgb = cv2.cvtColor(a[:, :, :3], cv2.COLOR_RGB2BGR)
    m = np.zeros((H, W), np.uint8)
    for (cx, cy) in EYES:
        cv2.circle(m, (cx, cy), EYE_R + 5, 255, -1)
        if frac_top < 1:
            cut = int(cy - EYE_R + 2 * EYE_R * frac_top)
            m[cut:cy + EYE_R + 4, cx - EYE_R - 4:cx + EYE_R + 4] = 0
    out = cv2.inpaint(rgb, m, 9, cv2.INPAINT_TELEA)
    # 加一点原图纹理噪声，避免填补区域太平滑
    noise = np.random.default_rng(1).normal(0, 4, out.shape)
    out = np.clip(out + noise * (m[..., None] > 0), 0, 255).astype(np.uint8)
    a[:, :, :3] = cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
    return Image.fromarray(a)


def _arc(d, cx, cy, w, h, up, width=12):
    """画一条弧线。up=False 为 ︶（安睡），True 为 ︵（开心眯眼）。"""
    pts = []
    for i in range(31):
        t = -1 + 2 * i / 30
        x = cx + t * w / 2
        y = cy + (-(1 - t * t) * h if up else (1 - t * t) * h)
        pts.append((x, y))
    d.line(pts, fill=LINE, width=width, joint='curve')


def eyes_closed(im=None):
    im = _inpaint_eyes(im or SRC)
    d = ImageDraw.Draw(im)
    for cx, cy in EYES:
        _arc(d, cx, cy + 4, 70, 16, up=False)
    return im


def eyes_happy(im=None):
    im = _inpaint_eyes(im or SRC)
    d = ImageDraw.Draw(im)
    for cx, cy in EYES:
        _arc(d, cx, cy + 12, 66, 22, up=True)
    return im


def eyes_tired(im=None):
    """半闭眼：上眼皮盖住一半。"""
    im = _inpaint_eyes(im or SRC, frac_top=0.5)
    d = ImageDraw.Draw(im)
    for cx, cy in EYES:
        d.line([(cx - EYE_R + 6, cy + 1), (cx + EYE_R - 6, cy + 1)], fill=LINE, width=11)
    return im


if __name__ == '__main__':
    bg = (120, 160, 120, 255)
    for name, im in [('closed', eyes_closed()), ('happy', eyes_happy()), ('tired', eyes_tired())]:
        c = im.crop((340, 200, 740, 420)); b = Image.new('RGBA', c.size, bg); b.alpha_composite(c)
        b.save(f'./eye_{name}.png')
    t, body = split(tail_mask())
    b = Image.new('RGBA', SRC.size, bg); b.alpha_composite(body); b.resize((640, 614)).save('./body_no_tail.png')
