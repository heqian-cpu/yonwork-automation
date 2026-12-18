"""为9月合同PDF补盖族兴合同专用章 / 客户章（基于实测锚点偏移）。"""
import os, sys, json, argparse
import pymupdf
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sealio import load as load_seal

WORK = os.path.dirname(os.path.abspath(__file__))
import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE

ZY_XZ = os.path.join(WORK, 'seal_zy_xz.png')
ZY_CZ = os.path.join(WORK, 'seal_zy_cz.png')

# 实测参数：相对锚点行 bbox 的偏移（单位 pt）
ZY_DX, ZY_DY, ZY_D = 106.2, -26.2, 127.4   # 锚点：供方（章）
CU_DX, CU_DY, CU_D = 86.7, -15.9, 111.2    # 锚点：需方（章）
MARGIN = 8


def find_line(pg, pats, ymin=0):
    best = None
    for b in pg.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            t = ''.join(s['text'] for s in l['spans']).strip()
            if not t or l['bbox'][1] < ymin:
                continue
            for p in pats:
                if p in t:
                    r = pymupdf.Rect(l['bbox'])
                    if best is None or r.y0 > best.y0:
                        best = r
                    break
    return best


def anchors(pg):
    sup = find_line(pg, ['供方（章）', '供方(章)', '供方 (章)'])
    cus = find_line(pg, ['需方（章）', '需方(章)', '需方 (章)'])
    return sup, cus


def box_at(a, dx, dy, D, seal_png, W, H):
    """锚点 a 右上方落章，返回 (x0,y0,x1,y1)，保持印章图长宽比。"""
    im = Image.open(seal_png)
    sw, sh = im.size
    s = D / max(sw, sh)
    w, h = sw * s, sh * s
    cx = a.x0 + dx
    cy = a.y1 + dy
    x0, y0 = cx - w / 2, cy - h / 2
    x0 = min(max(MARGIN, x0), W - w - MARGIN)
    y0 = min(max(MARGIN, y0), H - h - MARGIN)
    return (x0, y0, x0 + w, y0 + h)


SUP_PATS = ['供方（章）', '供方(章)', '供方(盖章)', '供方：（盖章）', '供方：',
            '供应商：（签名盖章）', '供应商(盖章)', '供应商：', '卖方：', '卖方（章）']
CUS_PATS = ['需方（章）', '需方(章)', '需方(盖章)', '需方：', '买方：', '客户签收（盖章）', '客户：']


def do_b(rel_list, dry=False):
    """B类：客户模板采购订单/合同，用需方章位置镜像到供方侧。"""
    audit = {x['rel']: x for x in json.load(open(os.path.join(WORK, 'audit9.json'), encoding='utf8'))}
    log = []
    for rel in rel_list:
        x = audit.get(rel)
        if not x:
            continue
        d = pymupdf.open(x['p'])
        pg = d[0]
        W, H = pg.rect.width, pg.rect.height
        sup = find_line(pg, SUP_PATS, ymin=H * 0.35)
        cus = find_line(pg, CUS_PATS, ymin=H * 0.35)
        if sup is None:
            log.append({'rel': rel, 'skip': 'no-sup'}); d.close(); continue
        D = ZY_D
        if x['cseal'] and cus is not None:
            bb = x['cseal'][0]['bb']
            dx = (bb[0] + bb[2]) / 2 - cus.x0
            dy = (bb[1] + bb[3]) / 2 - cus.y0
        else:
            dx, dy = 70.0, 5.0
        im = Image.open(ZY_XZ)
        sw, sh = im.size
        s = D / max(sw, sh)
        w, h = sw * s, sh * s
        cx = sup.x0 + dx
        cy = sup.y0 + dy
        x0 = min(max(MARGIN, cx - w / 2), W - w - MARGIN)
        y0 = min(max(MARGIN, cy - h / 2), H - h - MARGIN)
        box = (x0, y0, x0 + w, y0 + h)
        if dry:
            log.append({'rel': rel, 'plan': [round(v, 1) for v in box], 'sup': [round(v) for v in sup],
                        'dx': round(dx, 1), 'dy': round(dy, 1)})
            d.close(); continue
        pg.insert_image(pymupdf.Rect(*box), filename=ZY_XZ, overlay=True, keep_proportion=True)
        d.saveIncr(); d.close()
        log.append({'rel': rel, 'done': ['zy'], 'box': [round(v, 1) for v in box]})
        print(rel, 'B-zy', [round(v) for v in box], flush=True)
    json.dump(log, open(os.path.join(WORK, 'stamp_b_log.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    return log


def do(rel_list, dry=False):
    audit = {x['rel']: x for x in json.load(open(os.path.join(WORK, 'audit9.json'), encoding='utf8'))}
    smap = json.load(open(os.path.join(WORK, 'sealmap9.json'), encoding='utf8'))
    bad = set()  # 印章已逐一目视核对，无黑名单
    log = []
    for rel in rel_list:
        x = audit.get(rel)
        if not x or x['ext'] != '.pdf':
            continue
        p = x['p']
        need_zy = not x['has_zy']
        need_cu = not x['cseal']
        cust = x.get('cust') or ''
        sp = smap.get(cust)
        cust_ok = bool(sp) and os.path.exists(sp) and cust not in bad
        if not need_zy and not (need_cu and cust_ok):
            continue
        zy_img = ZY_CZ if x.get('zy_kind') == 'CZ' or x.get('org') == '长沙' else ZY_XZ
        d = pymupdf.open(p)
        pg = d[0]
        W, H = pg.rect.width, pg.rect.height
        sup, cus = anchors(pg)
        acts = []
        if need_zy and sup:
            b = box_at(sup, ZY_DX, ZY_DY, ZY_D, zy_img, W, H)
            acts.append(('zy', zy_img, b))
        if need_cu and cust_ok and cus:
            sp2 = load_seal(sp)
            b = box_at(cus, CU_DX, CU_DY, CU_D, sp2, W, H)
            acts.append(('cust', sp2, b))
        if not acts:
            log.append({'rel': rel, 'skip': 'no-anchor', 'zy': need_zy, 'cu': need_cu})
            d.close(); continue
        if dry:
            log.append({'rel': rel, 'plan': [(k, [round(v, 1) for v in b]) for k, _, b in acts]})
            d.close(); continue
        for kind, img, b in acts:
            pg.insert_image(pymupdf.Rect(*b), filename=img, overlay=True, keep_proportion=True)
        d.saveIncr()
        d.close()
        log.append({'rel': rel, 'done': [k for k, _, b in acts]})
        print(rel, '->', [k for k, _, b in acts], flush=True)
    json.dump(log, open(os.path.join(WORK, 'stamp_log9.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    return log


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', default=None, help='json 文件，内含 rel 列表')
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--mode', default='A')
    a = ap.parse_args()
    if a.list:
        rels = json.load(open(a.list, encoding='utf8'))
    else:
        rels = [x['rel'] for x in json.load(open(os.path.join(WORK, 'audit9.json'), encoding='utf8'))]
    if a.mode == 'B':
        do_b(rels, a.dry)
    else:
        do(rels, a.dry)
