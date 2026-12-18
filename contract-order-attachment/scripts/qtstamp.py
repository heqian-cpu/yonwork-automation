# -*- coding: utf-8 -*-
"""擎天扫描订货单：补盖湘西族兴合同专用章
版式：page 578x824（竖），内容旋转 90° 放置。
正向图（rotate -90）坐标 -> 原图坐标： x = fy,  y = H_img - fx
"""
import os
import sys
import json

import numpy as np
import pymupdf
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sealio import load as load_seal  # noqa: E402

import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE + '/'
WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)))
DPI = 170
PX2PT = 72.0 / DPI
SEAL = os.path.join(WORK, 'seal_zy_xz.png')

_ocr = None


def get_ocr():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    return _ocr


def fwd(pg, dpi=DPI):
    """渲染正向图（内容可正常阅读）"""
    pix = pg.get_pixmap(dpi=dpi)
    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    if im.width < im.height:
        im = im.rotate(-90, expand=True)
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
    out.sort(key=lambda bb: -((bb[2] - bb[0]) * (bb[3] - bb[1])))
    return out[:3]


def plan(rel):
    p = BASE + rel
    d = pymupdf.open(p)
    pg = d[0]
    pg_size = (pg.rect.width, pg.rect.height)
    im = fwd(pg)
    lines = ocr_lines(im)
    sup = find_box(lines, ['供方（盖章）', '供方(盖章)', '供方（章）'])
    seals = red_seals(im)
    d.close()
    D = 232.0
    if seals:
        s = seals[0]
        D = max(200.0, min(255.0, (s[2] - s[0]) * 0.90))
    if sup is None:
        return None
    cx = sup[0] + D * 0.545
    cy = sup[1] + D * 0.325
    box = (cx - D / 2, cy - D / 2, cx + D / 2, cy + D / 2)
    return {'rel': rel, 'sup': sup, 'seal0': seals[0] if seals else None,
            'D': D, 'fbox': box, 'imgsize': im.size, 'pg': pg_size}


def fbox_to_pdf(fbox, im_size, pg_size):
    """正向图坐标 → PDF 坐标(pt)
    内容整体顺时针旋转 90° 存放在页面里：
      pdf_x = fy / FH * W
      pdf_y = (1 - fx / FW) * H
    """
    FW, FH = im_size
    W, H = pg_size
    fx0, fy0, fx1, fy1 = fbox
    x0 = fy0 / FH * W
    x1 = fy1 / FH * W
    y0 = (1 - fx1 / FW) * H
    y1 = (1 - fx0 / FW) * H
    return pymupdf.Rect(x0, y0, x1, y1)


def rotated_seal():
    """把印章转成与页面内容一致的方向"""
    src = load_seal(SEAL)
    im = Image.open(src).convert('RGBA').rotate(90, expand=True)
    out = os.path.join(WORK, 'seal_zy_xz_rot.png')
    im.save(out)
    return out


def preview(plans, out):
    cells = []
    seal = Image.open(load_seal(SEAL)).convert('RGBA')
    for pl in plans:
        p = BASE + pl['rel']
        d = pymupdf.open(p)
        im = fwd(d[0])
        d.close()
        bx = pl['fbox']
        s = seal.resize((int(bx[2] - bx[0]), int(bx[3] - bx[1])), Image.LANCZOS)
        canvas = im.convert('RGBA')
        canvas.alpha_composite(s, (int(bx[0]), int(bx[1])))
        canvas = canvas.convert('RGB')
        sc = 900 / canvas.width
        canvas = canvas.resize((900, max(1, int(canvas.height * sc))), Image.LANCZOS)
        cells.append((pl['rel'], canvas))
    hh = max(c.height for _, c in cells)
    sheet = Image.new('RGB', (900, (hh + 6) * len(cells)), 'white')
    for i, (rel, c) in enumerate(cells):
        sheet.paste(c, (0, i * (hh + 6)))
    sheet.save(out)
    print(out, sheet.size)


def apply(plans):
    log = []
    seal_rot = rotated_seal()
    for pl in plans:
        p = BASE + pl['rel']
        d = pymupdf.open(p)
        pg = d[0]
        rect = fbox_to_pdf(pl['fbox'], pl['imgsize'], pl['pg'])
        pg.insert_image(rect, filename=seal_rot, overlay=True, keep_proportion=True)
        d.saveIncr()
        d.close()
        log.append({'rel': pl['rel'], 'rect': [round(v, 1) for v in rect]})
        print('盖章', pl['rel'], [round(v, 1) for v in rect])
    json.dump(log, open(os.path.join(WORK, 'qt_log.json'), 'w', encoding='utf8'),
              ensure_ascii=False, indent=1)


if __name__ == '__main__':
    rels = ['湘西族兴/XS20260902擎天.pdf', '湘西族兴/XS20260905擎天.pdf',
            '湘西族兴/XS20260922擎天.pdf', '湘西族兴/XS20260924擎天.pdf']
    plans = []
    for rel in rels:
        pl = plan(rel)
        if pl is None:
            print('锚点缺失', rel)
            continue
        plans.append(pl)
        print('%-34s sup=%s D=%.0f box=%s' % (rel, [round(v) for v in pl['sup']],
                                              pl['D'], [round(v) for v in pl['fbox']]))
    json.dump(plans, open(os.path.join(WORK, 'qt_plan.json'), 'w', encoding='utf8'),
              ensure_ascii=False, indent=1)
    if '--go' in sys.argv:
        apply(plans)
    else:
        preview(plans, os.path.join(WORK, 'qt_preview.png'))
