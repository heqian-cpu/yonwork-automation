"""9月合同体检：印章检测（红色连通域）+ 编号检测。"""
import os, sys, json, re
import numpy as np
import pymupdf
from PIL import Image
from scipy import ndimage

import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE
WORK = os.path.join(os.path.dirname(__file__))
PV = os.path.join(WORK, 'pv')
os.makedirs(PV, exist_ok=True)


def red_mask(arr):
    r = arr[:, :, 0].astype(np.int16); g = arr[:, :, 1].astype(np.int16); b = arr[:, :, 2].astype(np.int16)
    m = (r - g > 18) & (r - b > 18) & (r > 70)
    return m


def find_seals(arr, min_w=40, min_area=6000):
    """返回 [(x0,y0,x1,y1,area)]，按面积降序。"""
    m = red_mask(arr)
    if m.mean() < 0.00005:
        return []
    d = ndimage.binary_dilation(m, np.ones((9, 9)))
    lab, n = ndimage.label(d)
    out = []
    for sl in ndimage.find_objects(lab):
        if sl is None:
            continue
        h = sl[0].stop - sl[0].start; w = sl[1].stop - sl[1].start
        if w < min_w or h < min_w:
            continue
        sub = m[sl]
        area = int(sub.sum())
        if area < min_area:
            continue
        asp = w / h
        if not (0.45 <= asp <= 2.2):
            continue
        out.append((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop, area))
    out.sort(key=lambda x: -x[4])
    # 去掉被大框包含的小框
    keep = []
    for b in out:
        inside = False
        for k in keep:
            if b[0] >= k[0] - 5 and b[1] >= k[1] - 5 and b[2] <= k[2] + 5 and b[3] <= k[3] + 5:
                inside = True; break
        if not inside:
            keep.append(b)
    return keep


def render(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.pdf':
        d = pymupdf.open(path)
        pg = d[0]
        pix = pg.get_pixmap(dpi=150)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
        return arr, pg.rect.width, pg.rect.height, 1
    im = Image.open(path).convert('RGB')
    arr = np.asarray(im)
    return arr, im.width, im.height, 1


if __name__ == '__main__':
    rows = json.load(open(os.path.join(WORK, 'list.json'), encoding='utf8'))
    out = []
    for r in rows:
        if r['ext'] == '.doc':
            continue
        p = r['p']
        try:
            arr, W, H, _ = render(p)
        except Exception as e:
            out.append({'rel': r['rel'], 'err': str(e)})
            continue
        seals = find_seals(arr)
        H2, W2 = arr.shape[:2]
        rec = {'rel': r['rel'], 'ext': r['ext'], 'w': W2, 'h': H2,
               'no': r.get('no'),
               'seals': [{'box': [round(b[0] / W2, 3), round(b[1] / H2, 3), round(b[2] / W2, 3), round(b[3] / H2, 3)],
                          'px': [int(b[0]), int(b[1]), int(b[2]), int(b[3])], 'area': b[4]} for b in seals]}
        out.append(rec)
        print(f"{r['rel'][:40]:42s} seals={len(seals)}", flush=True)
    json.dump(out, open(os.path.join(WORK, 'detect.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    import collections
    print(collections.Counter(len(x.get('seals', [])) for x in out))
