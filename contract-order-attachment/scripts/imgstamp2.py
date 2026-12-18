# -*- coding: utf-8 -*-
"""图片类客户单据：补盖族兴合同专用章（按供方主体选 XZ/CZ），缺客户章的补齐客户章。

定位思路：单据上已有客户章（原件盖章回传），族兴章落在与其同高、水平镜像到
供方签章栏的位置；无客户章的单据以同版式参照框定位。先 --preview 目视核验，
确认后 --go 落章（落章前自动备份）。
"""
import os
import sys
import json
import shutil
import re
from PIL import Image, ImageDraw, ImageFont

WORK = os.path.dirname(os.path.abspath(__file__))
import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
ROOT = P.ROOT
BASE = P.BASE
BACKUP = P.bak(P.FN['bak_imgstamp'])
ZY = {'XZ': os.path.join(WORK, 'seal_zy_xz.png'),
      'CZ': os.path.join(WORK, 'seal_zy_cz.png')}
sys.path.insert(0, WORK)
from sealio import load as load_seal  # noqa: E402

# 原件已有族兴章（黑色扫描件）与客户章，避免叠章；已目视核对
SKIP_ZY = {'湘西族兴/XS20260914河南兴顺.jpg'}

# 红色章检测阈值偏严，这两份原件其实已有客户章（盖章前快照目视确认），
# 曾被误判为「无章」而重复补盖客户章。强制标记为已有客户章，不再补客户章。
FORCE_HAS_CU = {'长沙族兴/CZ20260904哲铭.png', '长沙族兴/CZ20260907哲铭.png'}

CUST_FIX = {
    '哲铭': '广州市哲铭油墨涂料有限公司',
    '精网': '珠海市香洲精网印刷材料商行',
    '翔远': '上海翔远新材料有限公司',
    '微信图片': '河南兴顺新材料科技有限公司',
}
# 哲铭 2 份无章单据的客户章参照框（取自同版式 9.14 哲铭，按比例归一化）
REF_CU = (0.2823, 0.7455, 0.4831, 0.8973)

# 部分版式的客户章位置居中，镜像会把族兴章挤到客户章旁边或压住表格数据，
# 改用 OCR 识别到的供方签章栏锚点定位（相对锚点左上角的偏移，单位 = 章直径 D）
ANCHOR_RULES = {
    '哲铭': (r'供方签|供方医委', 0.50, -0.17),
    '精网': (r'供应商签字盖章', 0.50, -0.10),
    '载福': (r'公司\s*\(盖章\)', 0.42, 0.05),
}


def override_box(rel, ocr, cu_box, D):
    """按供方签章栏锚点重定位族兴章；无匹配时返回 None 走镜像规则。"""
    lines = ocr.get(rel, {}).get('lines', [])
    if '千之彩' in rel:      # 客户章在右下「签名或盖章回传」处，族兴章并排其左
        cy = (cu_box[1] + cu_box[3]) / 2
        return [cu_box[0] - D - 24, cy - D / 2, cu_box[0] - 24, cy + D / 2]
    for key, (pat, kx, ky) in ANCHOR_RULES.items():
        if key not in rel:
            continue
        cands = [bb for bb, t in lines if re.search(pat, t)]
        if not cands:
            continue
        bb = max(cands, key=lambda b: b[1])
        cx, cy = bb[0] + D * kx, bb[1] + D * ky
        return [cx - D / 2, cy - D / 2, cx + D / 2, cy + D / 2]
    return None


def group(rel):
    for k in ['聚华', '翔远', '哲铭', '精网', '载福', '新盈凯']:
        if k in rel:
            return k
    return '其他'


def customer(x):
    c = x.get('cust')
    if c:
        return c
    for k, v in CUST_FIX.items():
        if k in x['rel']:
            return v
    return ''


def org_of(x, ocr):
    """供方主体：OCR 原文优先，编号前缀交叉校验。"""
    txt = ' '.join(t for _, t in ocr.get(x['rel'], {}).get('lines', []))
    if '长沙族兴' in txt:
        o = 'CZ'
    elif '湘西族兴' in txt:
        o = 'XZ'
    else:
        no = img_done.get(x['rel'], '')
        o = 'CZ' if no.startswith('CZ') else 'XZ'
    no = img_done.get(x['rel'], '')
    if no and no[:2] != o:
        print('  [主体冲突] %s OCR=%s 编号=%s，以 OCR 为准' % (x['rel'], o, no[:2]))
    return o


def plan_one(x, ocr, rb, smap):
    rel, W, H = x['rel'], x['W'], x['H']
    org = org_of(x, ocr)
    cust = customer(x)
    boxes = rb.get(rel, [])
    if boxes or rel in FORCE_HAS_CU:
        cu_box = list(boxes[0])[:4] if boxes else \
            [REF_CU[0] * W, REF_CU[1] * H, REF_CU[2] * W, REF_CU[3] * H]
        need_cu = False
    else:
        cu_box = [REF_CU[0] * W, REF_CU[1] * H, REF_CU[2] * W, REF_CU[3] * H]
        need_cu = True
    cw, ch = cu_box[2] - cu_box[0], cu_box[3] - cu_box[1]
    D = min(cw, ch) * 0.98
    ccx, ccy = (cu_box[0] + cu_box[2]) / 2, (cu_box[1] + cu_box[3]) / 2
    zbox = override_box(rel, ocr, cu_box, D)
    if zbox is None:                  # 默认：水平镜像到供方侧，与客户章同高
        zcx = W - ccx
        zbox = [zcx - D / 2, ccy - D / 2, zcx + D / 2, ccy + D / 2]
    # 不越界
    zbox = [max(2, zbox[0]), max(2, zbox[1]), min(W - 2, zbox[2]), min(H - 2, zbox[3])]
    seal_c = smap.get(cust) if need_cu else None
    return {'rel': rel, 'W': W, 'H': H, 'org': org, 'cust': cust,
            'cu_box': [round(v, 1) for v in cu_box], 'need_cu': need_cu,
            'skip_zy': rel in SKIP_ZY,
            'cust_seal': seal_c if (seal_c and os.path.exists(seal_c)) else None,
            'zy_box': [round(v, 1) for v in zbox], 'grp': group(rel)}


def stamp(base, box, png, alpha=1.0):
    s = Image.open(png).convert('RGBA')
    w, h = max(1, int(box[2] - box[0])), max(1, int(box[3] - box[1]))
    s = s.resize((w, h), Image.LANCZOS)
    if alpha < 1.0:
        a = s.split()[3].point(lambda v: int(v * alpha))
        s.putalpha(a)
    base.paste(s, (int(box[0]), int(box[1])), s)


def preview(plans, outdir):
    os.makedirs(outdir, exist_ok=True)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 15)
    by = {}
    for p in plans:
        by.setdefault(p['grp'], []).append(p)
    zy_cache = {o: load_seal(f) for o, f in ZY.items()}
    for g, items in by.items():
        cols = 3
        cw, ch = 520, 560
        rows = (len(items) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * cw, rows * (ch + 26)), 'white')
        dr = ImageDraw.Draw(sheet)
        for i, p in enumerate(items):
            cx, cy = (i % cols) * cw, (i // cols) * (ch + 26)
            im = Image.open(os.path.join(BASE, p['rel'].replace('/', os.sep))).convert('RGBA')
            if not p.get('skip_zy'):
                stamp(im, p['zy_box'], zy_cache[p['org']], 0.95)
            if p['need_cu'] and p['cust_seal']:
                stamp(im, p['cu_box'], load_seal(p['cust_seal']), 0.95)
            im = im.convert('RGB')
            d2 = ImageDraw.Draw(im)
            if not p.get('skip_zy'):
                d2.rectangle(p['zy_box'], outline=(0, 150, 0), width=3)
            d2.rectangle(p['cu_box'], outline=(0, 90, 255), width=3)
            im.thumbnail((cw - 8, ch - 6), Image.LANCZOS)
            sheet.paste(im, (cx + 4, cy + 24))
            dr.text((cx + 4, cy + 4), '%s | %s | %s' % (p['rel'].split('/')[-1][:24], p['org'],
                     '补客户章' if p['need_cu'] else '客户章已有'), fill='black', font=font)
            dr.rectangle([cx, cy, cx + cw - 1, cy + ch + 24], outline='#999999')
        out = os.path.join(outdir, 'pv_%s.png' % g)
        sheet.save(out)
        print(out, sheet.size, len(items))


def backup(plans):
    n = 0
    for p in plans:
        src = os.path.join(BASE, p['rel'].replace('/', os.sep))
        dst = os.path.join(BACKUP, p['rel'].replace('/', os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst):
            shutil.copy2(src, dst)
            n += 1
    print('备份', n, '份 ->', BACKUP)


def apply(plans):
    backup(plans)
    zy_cache = {o: load_seal(f) for o, f in ZY.items()}
    log = []
    for p in plans:
        acts = []
        if not p.get('skip_zy'):
            acts.append('zy_' + p['org'])
        if p['need_cu'] and p['cust_seal']:
            acts.append('cust')
        if not acts:
            print('跳过（原件双章已具备）', p['rel'], flush=True)
            continue
        src = os.path.join(BASE, p['rel'].replace('/', os.sep))
        im = Image.open(src)
        fmt = im.format
        base = im.convert('RGBA')
        if not p.get('skip_zy'):
            stamp(base, p['zy_box'], zy_cache[p['org']])
        if p['need_cu'] and p['cust_seal']:
            stamp(base, p['cu_box'], load_seal(p['cust_seal']))
        out = base.convert('RGB')
        kw = {}
        if fmt == 'JPEG':
            kw = dict(quality=95, subsampling=0)
        out.save(src, format=fmt, **kw)
        log.append({'rel': p['rel'], 'org': p['org'], 'acts': acts,
                    'zy_box': p['zy_box'], 'cu_box': p['cu_box']})
        print('盖章', p['rel'], acts, flush=True)
    json.dump(log, open(os.path.join(WORK, 'img_seal_log.json'), 'w', encoding='utf8'),
              ensure_ascii=False, indent=1)
    return log


if __name__ == '__main__':
    audit = json.load(open(os.path.join(WORK, 'audit9.json'), encoding='utf8'))
    ocr = json.load(open(os.path.join(WORK, 'img_ocr.json'), encoding='utf8'))
    rb = json.load(open(os.path.join(WORK, 'redboxes.json'), encoding='utf8'))
    smap = json.load(open(os.path.join(WORK, 'sealmap9.json'), encoding='utf8'))
    global img_done
    img_done = json.load(open(os.path.join(WORK, 'img_done.json'), encoding='utf8'))
    imgs = [x for x in audit if x['ext'] in ('.png', '.jpg', '.jpeg') and os.path.exists(x['p'])]
    plans = [plan_one(x, ocr, rb, smap) for x in imgs]
    json.dump(plans, open(os.path.join(WORK, 'img_seal_plan.json'), 'w', encoding='utf8'),
              ensure_ascii=False, indent=1)
    from collections import Counter
    print('共', len(plans), '份；主体', Counter(p['org'] for p in plans),
          '；需补族兴章', sum(1 for p in plans if not p.get('skip_zy')),
          '；需补客户章', sum(1 for p in plans if p['need_cu']),
          '；原件双章已具备跳过', sum(1 for p in plans if p.get('skip_zy')))
    for p in plans:
        if p['need_cu']:
            print('  待补客户章', p['rel'], '章图', p['cust_seal'], '框', p['cu_box'])
    if '--go' in sys.argv:
        apply(plans)
    else:
        preview(plans, os.path.join(WORK, 'pv_img2'))
