"""图片类合同补章：OCR定位签章栏 + 以已有客户章为尺寸/位置基准。"""
import os, sys, json, argparse
import numpy as np
from PIL import Image
from scipy import ndimage
from rapidocr_onnxruntime import RapidOCR

WORK = os.path.dirname(os.path.abspath(__file__))
import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE
ZY = os.path.join(WORK, 'seal_zy_xz.png')
_ocr = None


def get_ocr():
    global _ocr
    if _ocr is None:
        _ocr = RapidOCR()
    return _ocr


def red_mask(arr, d=14, rmin=55):
    r = arr[:, :, 0].astype(np.int16); g = arr[:, :, 1].astype(np.int16); b = arr[:, :, 2].astype(np.int16)
    return (r - g > d) & (r - b > d) & (r > rmin)


def find_seals(arr, min_w=28, min_area=1200):
    m = red_mask(arr)
    if m.mean() < 0.00002:
        return []
    dd = ndimage.binary_dilation(m, np.ones((7, 7)))
    lab, n = ndimage.label(dd)
    out = []
    for sl in ndimage.find_objects(lab):
        if sl is None:
            continue
        h = sl[0].stop - sl[0].start; w = sl[1].stop - sl[1].start
        if w < min_w or h < min_w:
            continue
        area = int(m[sl].sum())
        if area < min_area:
            continue
        if not (0.4 <= w / h <= 2.5):
            continue
        out.append((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop, area))
    out.sort(key=lambda x: -x[4])
    keep = []
    for b in out:
        if any(b[0] >= k[0] - 6 and b[1] >= k[1] - 6 and b[2] <= k[2] + 6 and b[3] <= k[3] + 6 for k in keep):
            continue
        keep.append(b)
    return keep


SUP_KW = ['供方', '供应商', '卖方', '供货方']
CUS_KW = ['需方', '客户', '买方', '收货单位', '订购方']


def lines_of(im):
    W, H = im.size
    sc0 = min(1.0, 1500.0 / max(W, H))
    small = im.resize((int(W * sc0), int(H * sc0)), Image.LANCZOS) if sc0 < 1 else im
    res, _ = get_ocr()(np.asarray(small))
    out = []
    for box, t, sc in (res or []):
        xs = [p[0] / sc0 for p in box]; ys = [p[1] / sc0 for p in box]
        out.append(((min(xs), min(ys), max(xs), max(ys)), t.strip(), float(sc)))
    return out


def pick(lines, kws, ymin):
    """返回最下方匹配行的 bbox。"""
    best = None
    for bb, t, sc in lines:
        if bb[1] < ymin or sc < 0.5:
            continue
        if any(k in t for k in kws):
            if best is None or bb[1] > best[1]:
                best = bb
    return best


def plan(rel, p):
    im = Image.open(p).convert('RGB')
    W, H = im.size
    arr = np.asarray(im)
    seals = find_seals(arr)
    lines = lines_of(im)
    sup = pick(lines, SUP_KW, H * 0.20)
    cus = pick(lines, CUS_KW, H * 0.20)
    rec = {'rel': rel, 'W': W, 'H': H, 'seals': [list(map(int, s)) for s in seals],
           'sup': list(map(int, sup)) if sup else None,
           'cus': list(map(int, cus)) if cus else None}
    # 尺寸基准：优先用已检测到的印章宽度
    if seals:
        D = (seals[0][2] - seals[0][0])
        D = max(60, min(D, 0.34 * W))
    else:
        D = max(56, min(0.17 * W, 0.30 * H))
    rec['D'] = round(D, 1)
    # 位置：有客户章+客户锚点 → 镜像；否则默认落在供方标签右上
    if seals and cus and sup and abs(sup[1] - cus[1]) < 0.035 * H:
        b = seals[0]
        dx = (b[0] + b[2]) / 2 - cus[0]
        dy = (b[1] + b[3]) / 2 - cus[1]
        mode = 'mirror'
    else:
        dx, dy = 0.57, 0.04   # 相对 D 的系数
        mode = 'default'
    rec['mode'] = mode
    if sup:
        if mode == 'mirror':
            cx = sup[0] + dx; cy = sup[1] + dy
        else:
            cx = sup[0] + 0.52 * D; cy = sup[1] + 0.55 * D
        x0 = min(max(2, cx - D / 2), W - D - 2)
        y0 = min(max(2, cy - D / 2), H - D - 2)
        rec['zy_box'] = [round(x0), round(y0), round(x0 + D), round(y0 + D)]
    else:
        rec['zy_box'] = None
    return rec


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--list')
    ap.add_argument('--out', default='img_plan.json')
    a = ap.parse_args()
    audit = {x['rel']: x for x in json.load(open(os.path.join(WORK, 'audit9.json'), encoding='utf8'))}
    rels = json.load(open(a.list, encoding='utf8')) if a.list else [
        x['rel'] for x in audit.values() if x['ext'] in ('.png', '.jpg', '.jpeg')]
    out = []
    for rel in rels:
        x = audit.get(rel)
        if not x:
            continue
        try:
            rec = plan(rel, x['p'])
        except Exception as e:
            rec = {'rel': rel, 'err': str(e)}
        out.append(rec)
        print(rel[:44], rec.get('mode'), 'D=', rec.get('D'), 'sup=', rec.get('sup'), 'box=', rec.get('zy_box'), flush=True)
    json.dump(out, open(os.path.join(WORK, a.out), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
