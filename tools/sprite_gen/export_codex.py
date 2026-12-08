"""导出 Codex 桌宠格式：8 列 x 9 行，每格 192x208，spritesheet.webp + pet.json。"""
import json, math, os
from PIL import Image
import gen

gen.RAW = True
CW, CH = 192, 208
OUT = './out/codex/tuanzi'
os.makedirs(OUT, exist_ok=True)

# 从 1500 画布里裁出 192:208 的区域（包住猫和头顶的小道具），再缩放
CROP_H = 1440
CROP_W = int(CROP_H * CW / CH)
CX = gen.FOOT[0] + 90
BOX = (CX - CROP_W // 2, gen.CANVAS - CROP_H, CX + CROP_W // 2, gen.CANVAS)


def cell(f):
    return f.crop(BOX).resize((CW, CH), Image.LANCZOS)


T = 2 * math.pi
F = gen.frame
rows = {
    # 待机：呼吸 + 一次眨眼
    'idle': [F(sy=1.0), F(sy=1.008, tail=2), F('closed', sy=1.012, tail=3), F(sy=1.008, tail=2), F(sy=1.0), F(sy=0.996, tail=-2)],
    'running-right': [F(rot=-3 - 2 * abs(math.sin(T * i / 8)), dy=-int(16 * abs(math.sin(T * i / 8))), tail=8 * math.sin(T * i / 8)) for i in range(8)],
    'running-left': [F(rot=3 + 2 * abs(math.sin(T * i / 8)), dy=-int(16 * abs(math.sin(T * i / 8))), tail=8 * math.sin(T * i / 8)) for i in range(8)],
    'waving': gen.s_celebrate(8)[::2],
    'jumping': [gen.s_remind()[i] for i in (0, 2, 3, 4, 5)],
    'failed': gen.s_sad(8),
    'waiting': gen.s_curious(8)[1:7],
    'running': gen.s_work(8)[:6],
    'review': [F(head=-4 * math.sin(math.pi * i / 5), eyes='closed' if i == 3 else 'open') for i in range(6)],
}

sheet = Image.new('RGBA', (CW * 8, CH * 9), (0, 0, 0, 0))
for r, (k, frames) in enumerate(rows.items()):
    for c, f in enumerate(frames):
        sheet.alpha_composite(cell(f), (c * CW, r * CH))
    print(k, len(frames))
sheet.save(f'{OUT}/spritesheet.webp', lossless=True)
json.dump({'id': 'tuanzi', 'displayName': '团子', 'description': '布偶猫工位搭子',
           'spritesheetPath': 'spritesheet.webp'}, open(f'{OUT}/pet.json', 'w'), ensure_ascii=False, indent=2)
prev = Image.new('RGBA', sheet.size, (235, 240, 232, 255)); prev.alpha_composite(sheet)
prev.convert('RGB').save('./out/codex_contact.png')
print(sheet.size)
