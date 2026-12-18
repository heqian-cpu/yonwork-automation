"""裁出每枚检测到的印章，拼成网格图，供目视识别归属。"""
import os, json, sys
import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFont

WORK = os.path.dirname(__file__)
import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE
FONT = None
for fp in [r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simhei.ttf']:
    if os.path.exists(fp):
        FONT = ImageFont.truetype(fp, 13); break


def crop_seals():
    d = json.load(open(os.path.join(WORK, 'detect.json'), encoding='utf8'))
    items = []
    for r in d:
        if not r.get('seals'):
            continue
        p = os.path.join(BASE, r['rel'])
        if r['ext'] == '.pdf':
            pg = pymupdf.open(p)[0]
            pix = pg.get_pixmap(dpi=150)
            im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
        else:
            im = Image.open(p).convert('RGB')
        for i, s in enumerate(r['seals']):
            x0, y0, x1, y1 = s['px']
            pad = int((x1 - x0) * 0.06)
            box = (max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))
            c = im.crop(box)
            if c.width > 420:
                c = c.resize((420, int(420 * c.height / c.width)))
            items.append((r['rel'], i, s['box'], c))
    return items


def sheets(items, cols=6, cell=230, rows=4):
    per = cols * rows
    for si in range(0, len(items), per):
        chunk = items[si:si + per]
        W, H = cols * cell, rows * (cell + 26)
        sh = Image.new('RGB', (W, H), 'white')
        dr = ImageDraw.Draw(sh)
        for k, (rel, i, box, im) in enumerate(chunk):
            r, cc = divmod(k, cols)
            x, y = cc * cell, r * (cell + 26)
            th = im.copy(); th.thumbnail((cell - 12, cell - 12))
            sh.paste(th, (x + (cell - th.width) // 2, y + (cell - 12 - th.height) // 2))
            dr.rectangle([x, y, x + cell - 1, y + cell - 1], outline='#ddd')
            dr.text((x + 4, y + cell + 1), f'{si + k + 1}. {rel.split("/")[-1][:22]}', fill='black', font=FONT)
            dr.text((x + 4, y + cell + 13), f'y={box[1]:.2f} x={box[0]:.2f}', fill='#0055aa', font=FONT)
        out = os.path.join(WORK, f'seals_{si // per + 1}.png')
        sh.save(out)
        print(out, len(chunk))


if __name__ == '__main__':
    items = crop_seals()
    print('total seals', len(items))
    sheets(items)
