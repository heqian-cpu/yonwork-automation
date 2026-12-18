"""为图片合同在右上角空白处写入合同编号。"""
import os, json, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter

WORK = os.path.dirname(__file__)
rows = {r['rel']: r for r in json.load(open(os.path.join(WORK, 'list4.json'), encoding='utf8'))}
plan = json.load(open(os.path.join(WORK, 'plan9.json'), encoding='utf8'))

FONT_PATH = None
for fp in [r'C:\Windows\Fonts\simsun.ttc', r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simhei.ttf']:
    if os.path.exists(fp):
        FONT_PATH = fp
        break


def blank_frac(gray, box):
    x0, y0, x1, y1 = [int(v) for v in box]
    x0 = max(0, x0); y0 = max(0, y0)
    x1 = min(gray.width, x1); y1 = min(gray.height, y1)
    if x1 - x0 < 8 or y1 - y0 < 6:
        return 1.0
    c = gray.crop((x0, y0, x1, y1))
    bg = c.filter(ImageFilter.GaussianBlur(12))
    d = ImageChops.difference(c, bg)
    a = np.asarray(d)
    return float((a > 26).mean())


def find_spot(gray, tw, th):
    """优先右上角，其次页面其它区域。"""
    W, H = gray.size
    right = W - max(6, int(W * 0.006))
    passes = [
        (0.004, 0.22, 0.26, 0.010),
        (0.004, 0.40, 0.10, 0.030),
        (0.004, 0.92, 0.04, 0.055),
    ]
    for y_from, y_to, x_from, thr in passes:
        step = max(3, int(H * 0.006))
        for y0 in range(int(H * y_from), int(H * y_to), step):
            if y0 + th > H - 4:
                break
            for x0 in np.arange(right - tw, W * x_from, -max(4, int(W * 0.012))):
                if x0 < W * x_from:
                    break
                box = (x0, y0, x0 + tw, y0 + th)
                if blank_frac(gray, box) < thr:
                    return box
    return None


def write_img(rel, no, dry=False):
    p = rows[rel]['p']
    im = Image.open(p).convert('RGB')
    W, H = im.size
    fs = max(11, min(40, int(min(W, H) * 0.017)))
    for _ in range(4):
        font = ImageFont.truetype(FONT_PATH, fs)
        label = '合同编号：'
        lab_w = font.getbbox(label)[2] - font.getbbox(label)[0]
        no_w = font.getbbox(no)[2] - font.getbbox(no)[0]
        tw = lab_w + no_w + 6
        th = int(fs * 1.7)
        if tw < W * 0.55:
            break
        fs = int(fs * 0.88)
    gray = im.convert('L')
    box = find_spot(gray, tw, th)
    if box is None:
        return {'rel': rel, 'mode': 'fail'}
    d = ImageDraw.Draw(im)
    x0, y0 = int(box[0]), int(box[1])
    ty = y0 + (th - fs) // 2 - int(fs * 0.12)
    # 采样底色，决定字色与是否垫白
    patch = np.asarray(im.crop((x0, y0, x0 + tw, y0 + th))).reshape(-1, 3)
    bg = np.median(patch, axis=0)
    lum = float(np.mean(bg))
    if lum > 200:
        d.rectangle([x0 - 2, y0 - 1, x0 + tw + 2, y0 + th], fill=(255, 255, 255))
        ink = (20, 20, 20)
    elif lum < 90:
        ink = (245, 245, 245)
    else:
        d.rectangle([x0 - 2, y0 - 1, x0 + tw + 2, y0 + th], fill=(255, 255, 255))
        ink = (20, 20, 20)
    d.text((x0, ty), label, font=font, fill=ink)
    d.text((x0 + lab_w + 6, ty), no, font=font, fill=ink)
    if not dry:
        im.save(p, quality=95, subsampling=0) if p.lower().endswith(('.jpg', '.jpeg')) else im.save(p)
    return {'rel': rel, 'mode': 'corner', 'box': [int(v) for v in box], 'fs': fs}


if __name__ == '__main__':
    targets = [p for p in plan if not p['no_file'] and len(p['hits']) == 1 and p['ext'] in ('.jpg', '.png')]
    only = [a for a in sys.argv[1:] if not a.startswith('--')]
    if only:
        targets = [t for t in targets if any(o in t['rel'] for o in only)]
    donef = os.path.join(WORK, 'img_done.json')
    done = json.load(open(donef, encoding='utf8')) if os.path.exists(donef) and '--redo' not in sys.argv else {}
    targets = [t for t in targets if t['rel'] not in done]
    dry = '--dry' in sys.argv
    ok = fail = 0
    for t in targets:
        try:
            info = write_img(t['rel'], t['hits'][0], dry=dry)
            print(f"{info['mode']:7s} {t['rel'][:36]:38s} {t['hits'][0]} {info.get('box')} fs={info.get('fs')}")
            if info['mode'] != 'fail' and not dry:
                done[t['rel']] = t['hits'][0]
                json.dump(done, open(donef, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
            ok += info['mode'] != 'fail'
            fail += info['mode'] == 'fail'
        except Exception as e:
            print('ERR', t['rel'], e)
            fail += 1
    print('ok', ok, 'fail', fail)
