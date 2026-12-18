"""合同补章引擎：为 PDF / 图片 / Excel / Word 合同补盖族兴合同专用章与客户章。"""
import os, re, json, hashlib
import numpy as np
from PIL import Image

SEAL_DIR = r'C:/Users/Administrator/Desktop/深圳粉末部'
PREP = os.path.join(os.path.dirname(__file__), 'prep')
os.makedirs(PREP, exist_ok=True)


def prep_seal(path):
    """把印章图转成透明 RGBA 方图：纸白变透明，彩色墨迹保留。"""
    key = hashlib.md5((path + str(os.path.getmtime(path))).encode('utf8', 'ignore')).hexdigest()[:12]
    out = os.path.join(PREP, key + '.png')
    if os.path.exists(out):
        return out
    im = Image.open(path)
    if im.mode == 'P':
        im = im.convert('RGBA')
    a = np.asarray(im.convert('RGB')).astype(np.float32)
    mx = a.max(2); mn = a.min(2)
    if float(((mx - mn) > 28).mean()) < 0.02:
        # 黑白扫描件：墨迹用标准印章红
        lum = a.mean(2)
        alpha = np.clip((255 - lum) * 1.9, 0, 255)
        alpha[alpha < 30] = 0
        rgb = np.zeros_like(a)
        rgb[:, :, 0] = 198; rgb[:, :, 1] = 36; rgb[:, :, 2] = 40
        rgba = np.dstack([rgb, alpha]).astype(np.uint8)
    else:
        alpha = np.clip((mx - mn) * 1.8, 0, 255)
        alpha[alpha < 16] = 0
        rgba = np.dstack([a, alpha]).astype(np.uint8)
    img = Image.fromarray(rgba, 'RGBA')
    bb = img.split()[3].getbbox()
    if not bb:
        raise ValueError('empty seal ' + path)
    img = img.crop(bb)
    w, h = img.size
    s = max(w, h)
    canvas = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    canvas.paste(img, ((s - w) // 2, (s - h) // 2))
    canvas.save(out)
    return out


def paste_rgba(base_rgb, seal_png, box):
    """box=(x0,y0,x1,y1) 直接粘贴（PIL）。"""
    s = Image.open(seal_png).convert('RGBA')
    w = max(1, int(round(box[2] - box[0]))); h = max(1, int(round(box[3] - box[1])))
    s = s.resize((w, h), Image.LANCZOS)
    base_rgb.paste(s, (int(round(box[0])), int(round(box[1]))), s)
    return base_rgb


# ---------------- 文本锚点 ----------------
def pdf_lines(pg):
    out = []
    for b in pg.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            t = ''.join(s['text'] for s in l['spans']).strip()
            if t:
                out.append((tuple(l['bbox']), t))
    return out


def ocr_lines(img_arr, ocr, min_score=0.5):
    res, _ = ocr(img_arr)
    out = []
    for box, txt, sc in (res or []):
        try:
            sc = float(sc)
        except Exception:
            sc = 1.0
        if sc < min_score:
            continue
        txt = txt.strip()
        if not txt:
            continue
        xs = [p[0] for p in box]; ys = [p[1] for p in box]
        out.append(((min(xs), min(ys), max(xs), max(ys)), txt))
    return out


def find_anchor(lines, patterns, prefer_bottom=True, ymin=0.0, maxlen=999):
    """返回匹配到的行 bbox（取最下方的匹配）。"""
    hits = []
    for bb, t in lines:
        if bb[1] < ymin or len(t) > maxlen:
            continue
        for p in patterns:
            if p in t:
                hits.append((bb, t, p))
                break
    if not hits:
        return None
    hits.sort(key=lambda x: (x[0][1], -len(x[1])))
    return hits[-1][0] if prefer_bottom else hits[0][0]


def box_for(anchor, D, W, H, down=0.28, margin=6):
    cx = (anchor[0] + anchor[2]) / 2
    cy = anchor[3] + down * D
    x0 = cx - D / 2; y0 = cy - D / 2
    x0 = min(max(margin, x0), W - D - margin)
    y0 = min(max(margin, y0), H - D - margin)
    return (x0, y0, x0 + D, y0 + D)
