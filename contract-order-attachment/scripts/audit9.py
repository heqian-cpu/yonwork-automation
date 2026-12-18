"""重建9月合同精确核查表：PDF内嵌图指纹+放置坐标 / 图片印章 / 编号。"""
import os, sys, json, hashlib, collections
import pymupdf
from PIL import Image
import numpy as np
from scipy import ndimage

import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE
WORK = os.path.dirname(os.path.abspath(__file__))

XZ = 'a49c1d9e4e'   # 湘西族兴 合同专用章
CZ = 'b49d47aa2e'   # 长沙族兴 合同专用章
QT = '01081561d6'   # 擎天扫描订货单补盖的族兴章（旋转版）
LOGO = '0a0885fcc6'  # 族兴 LOGO
SKIP = {LOGO, '17d34bf61d'}
_ins = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ins_hash.json')
INS = json.load(open(_ins, encoding='utf8')) if os.path.exists(_ins) else {}
XZ_SET = {XZ, QT} | ({INS['XZ']} if INS.get('XZ') else set())
CZ_SET = {CZ} | ({INS['CZ']} if INS.get('CZ') else set())


def md5_short(b):
    return hashlib.md5(b).hexdigest()[:10]


def pdf_info(path):
    d = pymupdf.open(path)
    pg = d[0]
    W, H = pg.rect.width, pg.rect.height
    txt = pg.get_text()
    imgs = []
    for it in pg.get_image_info(xrefs=True):
        xref = it.get('xref', 0)
        if not xref:
            continue
        try:
            raw = d.extract_image(xref)
        except Exception:
            continue
        h = md5_short(raw['image'])
        bb = it['bbox']
        imgs.append({'h': h, 'bb': [round(v, 2) for v in bb],
                     'w': raw['width'], 'hh': raw['height'],
                     'sz': [round(bb[2] - bb[0], 2), round(bb[3] - bb[1], 2)]})
    d.close()
    return W, H, txt, imgs


def red_mask(arr):
    r = arr[:, :, 0].astype(np.int16); g = arr[:, :, 1].astype(np.int16); b = arr[:, :, 2].astype(np.int16)
    return (r - g > 18) & (r - b > 18) & (r > 70)


def find_seals(arr, min_w=40, min_area=6000):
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
        area = int(m[sl].sum())
        if area < min_area:
            continue
        if not (0.45 <= w / h <= 2.2):
            continue
        out.append((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop, area))
    out.sort(key=lambda x: -x[4])
    keep = []
    for b in out:
        if any(b[0] >= k[0] - 5 and b[1] >= k[1] - 5 and b[2] <= k[2] + 5 and b[3] <= k[3] + 5 for k in keep):
            continue
        keep.append(b)
    return keep


if __name__ == '__main__':
    l4 = json.load(open(os.path.join(WORK, 'list4.json'), encoding='utf8'))
    # 以磁盘真实文件为准（部分文件已由 2025 改名为 2026）
    real = {}
    for root, _dirs, files in os.walk(BASE):
        for fn in files:
            fp = os.path.join(root, fn)
            real[os.path.relpath(fp, BASE).replace('\\', '/')] = fp
    out = []
    for r in l4:
        rel, p = r['rel'], r['p']
        if not os.path.exists(p):
            cand = rel.replace('2025', '2026')
            if cand in real:
                rel, p = cand, real[cand]
            elif rel in real:
                p = real[rel]
        rec = {'rel': rel, 'ext': r['ext'], 'p': p,
               'no2': r.get('no2'), 'cust': r.get('cust_full') or r.get('cust'), 'org': r.get('org')}
        if r['ext'] == '.pdf':
            try:
                W, H, txt, imgs = pdf_info(p)
            except Exception as e:
                rec['err'] = str(e); out.append(rec); continue
            hs = [i['h'] for i in imgs]
            rec.update({'W': round(W, 2), 'H': round(H, 2), 'chars': len(txt),
                        'imgs': imgs,
                        'has_zy': bool(XZ_SET & set(hs)) or bool(CZ_SET & set(hs)),
                        'zy_kind': 'XZ' if (XZ_SET & set(hs)) else ('CZ' if (CZ_SET & set(hs)) else ''),
                        'has_logo': LOGO in hs,
                        'others': [i for i in imgs if i['h'] not in SKIP and i['h'] not in XZ_SET and i['h'] not in CZ_SET]})
            # 编号
            import re
            m = re.search(r'([A-Z]{2}-XS-\d{8}-\d{4})', txt)
            rec['no_txt'] = m.group(1) if m else None
            rec['_txt'] = txt
        elif r['ext'] in ('.png', '.jpg', '.jpeg'):
            im = Image.open(p).convert('RGB')
            arr = np.asarray(im)
            sl = find_seals(arr)
            H2, W2 = arr.shape[:2]
            rec.update({'W': W2, 'H': H2, 'seals': [
                {'box': [b[0] / W2, b[1] / H2, b[2] / W2, b[3] / H2], 'area': b[4]} for b in sl]})
        out.append(rec)
        print(f"{r['rel'][:46]:48s} {rec.get('zy_kind','-'):2s} logo={int(bool(rec.get('has_logo')))} other={len(rec.get('others',[]))} seals={len(rec.get('seals',[]))} no={bool(rec.get('no_txt'))}", flush=True)
    def sealish(i):
        w, h = i['sz']
        return 40 <= w <= 230 and 40 <= h <= 230 and 0.5 <= w / h <= 2.0
    for x in out:
        if x['ext'] == '.pdf':
            x['cseal'] = [i for i in x.get('others', []) if sealish(i)]
            t = ''.join(l for l in x.get('_txt', ''))
            x['typ'] = 'A' if ('供方（章）' in t or '供方(章)' in t) else ('B' if '供方' in t else '?')
            x.pop('_txt', None)
            x['no_any'] = x.get('no_txt')
    json.dump(out, open(os.path.join(WORK, 'audit9.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print('\n=== 汇总 ===')
    pdfs = [x for x in out if x['ext'] == '.pdf']
    print('PDF', len(pdfs), '有族兴章', sum(1 for x in pdfs if x.get('has_zy')))
    print('PDF 无族兴章', sum(1 for x in pdfs if not x.get('has_zy')))
    print('PDF 有客户章图', sum(1 for x in pdfs if x.get('others')))
    print('PDF 无客户章图', sum(1 for x in pdfs if not x.get('others')))
    print('PDF 有编号文本', sum(1 for x in pdfs if x.get('no_txt')))
    print('无LOGO的PDF', sum(1 for x in pdfs if not x.get('has_logo')))
