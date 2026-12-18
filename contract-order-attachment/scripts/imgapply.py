"""按方案把族兴章贴到图片类合同上（仅采购订单/采购合同/销售合同）。"""
import os, sys, json
import numpy as np
from PIL import Image

WORK = os.path.dirname(os.path.abspath(__file__))
import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE
sys.path.insert(0, WORK)
from sealio import load as load_seal

ZY = os.path.join(WORK, 'seal_zy_xz.png')


def overlap(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return ix * iy


def shift_off(box, cseals, W, H):
    """若与已有客户章重叠，向下/左微调。"""
    for _ in range(8):
        if all(overlap(box, c) < 0.25 * (box[2] - box[0]) * (box[3] - box[1]) for c in cseals):
            return box
        x0, y0, x1, y1 = box
        d = box[2] - box[0]
        y0 += d * 0.18; y1 += d * 0.18
        if y1 > H - 2:
            y0 = box[1] - d * 0.18 * (_ + 1); y1 = y0 + d
            if y0 < 2:
                y0 = 2; y1 = y0 + d
        box = [x0, y0, x1, y1]
    return box


def apply(plan_file, dry=False):
    plans = {p['rel']: p for p in json.load(open(os.path.join(WORK, plan_file), encoding='utf8'))}
    ocr = json.load(open(os.path.join(WORK, 'img_ocr.json'), encoding='utf8'))
    done, skipped = [], []
    for rel, p in plans.items():
        if not p.get('zy_box'):
            skipped.append((rel, 'no-anchor')); continue
        txt = ' '.join(t for _, t in ocr.get(rel, {}).get('lines', []))
        if ('对账' in txt) or ('送货单' in txt and '采购' not in txt) or ('出库单' in txt and '采购' not in txt):
            skipped.append((rel, '单据类不盖合同章')); continue
        src = os.path.join(BASE, rel.replace('/', os.sep))
        im = Image.open(src)
        fmt = im.format; info = im.info
        base = im.convert('RGB')
        W, H = base.size
        box = [float(v) for v in p['zy_box']]
        cseals = [s for s in p.get('seals', []) if s[2] - s[0] > 40 and s[3] - s[1] > 40]
        cseals = [c for c in cseals if c != p.get('seals', [None])[0] or True]
        box = shift_off(box, cseals, W, H)
        s = load_seal(ZY)
        seal = Image.open(s).convert('RGBA')
        w = max(1, int(round(box[2] - box[0]))); h = max(1, int(round(box[3] - box[1])))
        seal = seal.resize((w, h), Image.LANCZOS)
        if p.get('mode') == 'mirror':
            base.paste(seal, (int(round(box[0])), int(round(box[1]))), seal)
        else:
            base.paste(seal, (int(round(box[0])), int(round(box[1]))), seal)
        kw = {}
        if info.get('icc_profile'):
            kw['icc_profile'] = info['icc_profile']
        if info.get('dpi'):
            kw['dpi'] = info['dpi']
        if fmt == 'JPEG':
            base.save(src, 'JPEG', quality=95, subsampling=0, **kw)
        else:
            base.save(src, 'PNG', **kw)
        done.append(rel)
        print('OK', rel, flush=True)
    json.dump({'done': done, 'skipped': skipped}, open(os.path.join(WORK, 'img_stamp_log.json'), 'w', encoding='utf8'),
              ensure_ascii=False, indent=1)
    print('完成', len(done), '跳过', len(skipped))


if __name__ == '__main__':
    apply(sys.argv[1] if len(sys.argv) > 1 else 'img_plan2.json')
