# -*- coding: utf-8 -*-
"""擎天扫描订货单：定位红章 + 供方/需方锚点，生成族兴章落位方案"""
import os
import sys
import json

import numpy as np
import pymupdf
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE + '/'
DPI = 170
_ocr = None


def get_ocr():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    return _ocr


def render(pg):
    pix = pg.get_pixmap(dpi=DPI)
    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    return im


def ocr_lines(im):
    res, _ = get_ocr()(np.asarray(im))
    out = []
    for box, t, sc in (res or []):
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        out.append(((min(xs), min(ys), max(xs), max(ys)), t.strip(), float(sc)))
    return out


def find_box(lines, pats):
    best = None
    for (x0, y0, x1, y1), t, sc in lines:
        for p in pats:
            if p in t:
                if best is None or y0 > best[1]:
                    best = (x0, y0, x1, y1)
                break
    return best


def red_seals(im):
    a = np.asarray(im).astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    m = (r - g > 12) & (r - b > 12) & (r > 60)
    if not m.any():
        return []
    from scipy import ndimage
    m = ndimage.binary_dilation(m, np.ones((7, 7)))
    lab, n = ndimage.label(m)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) < 3000:
            continue
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        w, h = x1 - x0, y1 - y0
        if w < 40 or h < 40 or not (0.5 < w / h < 2.0):
            continue
        out.append([int(x0), int(y0), int(x1), int(y1)])
    out.sort(key=lambda b: -((b[2] - b[0]) * (b[3] - b[1])))
    return out[:3]


def plan(rel):
    p = BASE + rel
    d = pymupdf.open(p)
    pg = d[0]
    W, H = pg.rect.width, pg.rect.height
    im = render(pg)
    px2pt = 72.0 / DPI
    lines = ocr_lines(im)
    sup = find_box(lines, ['供方（盖章）', '供方(盖章)', '供方（章）'])
    cus = find_box(lines, ['需方（盖章）', '需方(盖章)', '需方（章）'])
    seals = red_seals(im)
    d.close()
    return {
        'rel': rel, 'W': W, 'H': H, 'img': im.size,
        'px2pt': px2pt, 'sup': sup, 'cus': cus, 'seals': seals,
        'sup_txt': [t for _, t, _ in lines if '供方' in t or '需方' in t],
    }


if __name__ == '__main__':
    rels = ['湘西族兴/XS20260902擎天.pdf', '湘西族兴/XS20260905擎天.pdf',
            '湘西族兴/XS20260922擎天.pdf', '湘西族兴/XS20260924擎天.pdf']
    res = []
    for rel in rels:
        r = plan(rel)
        res.append(r)
        print('###', rel, 'page %.0fx%.0f' % (r['W'], r['H']), 'img', r['img'])
        print('   供方', r['sup'], ' 需方', r['cus'], ' 客户章', r['seals'])
    json.dump(res, open(os.path.join(P.WORK, 'qt_plan.json'), 'w', encoding='utf8'),
              ensure_ascii=False, indent=1)
