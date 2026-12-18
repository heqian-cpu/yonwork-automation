"""为 9 月合同 PDF 补写合同编号：已有"合同编号："栏则写在标签后，否则写右上角空白。"""
import os, re, json, sys
import pymupdf
import numpy as np

WORK = os.path.dirname(__file__)
rows = {r['rel']: r for r in json.load(open(os.path.join(WORK, 'list4.json'), encoding='utf8'))}
plan = json.load(open(os.path.join(WORK, 'plan9.json'), encoding='utf8'))


def find_label(page):
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            for s in l['spans']:
                t = s['text'].strip()
                if '合同编号' in t:
                    return s
    return None


def blank_score(page, rect):
    pix = page.get_pixmap(clip=rect, dpi=110, colorspace=pymupdf.csGRAY)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    return float((a > 235).mean())


def top_right_spot(page, width, height):
    """在右上角找一块能完整容纳 width 的空白矩形（右边界内）。"""
    W = page.rect.width; H = page.rect.height
    right = W - 12
    for y in np.arange(0.028, 0.170, 0.011):
        for x0 in np.arange(right - width, 0.44 * W, -0.02 * W):
            r = pymupdf.Rect(x0, H * y, x0 + width, H * y + height)
            if r.x1 > right or r.x0 < 0.44 * W:
                continue
            if blank_score(page, r) > 0.992:
                return r
    return None


def write_pdf(rel, no, dry=False):
    p = rows[rel]['p']
    d = pymupdf.open(p)
    pg = d[0]
    W, H = pg.rect.width, pg.rect.height
    info = {'rel': rel, 'no': no, 'mode': None}
    s = find_label(pg)
    size = 10.5
    if s:
        size = min(11.0, max(9.0, s['size']))
        x = s['bbox'][2] + 5
        y = s['origin'][1]
        # 若右侧空间不足，换行到下一行
        est = pymupdf.get_text_length(no, fontname='helv', fontsize=size)
        if x + est > W - 20:
            x = s['bbox'][0]
            y = s['origin'][1] + size * 1.6
        pg.insert_text((x, y), no, fontname='helv', fontsize=size, color=(0, 0, 0))
        info['mode'] = 'label'
        info['pos'] = [round(x), round(y)]
    else:
        label_w = size * 5.2
        est_w = pymupdf.get_text_length(no, fontname='helv', fontsize=size) + label_w
        r = top_right_spot(pg, est_w + 10, size * 1.75)
        if r is None:
            info['mode'] = 'fail'
            return info
        pg.insert_text((r.x0 + 2, r.y1 - size * 0.35), '合同编号：', fontname='china-s',
                       fontsize=size, color=(0, 0, 0))
        pg.insert_text((r.x0 + 2 + label_w, r.y1 - size * 0.35), no, fontname='helv', fontsize=size, color=(0, 0, 0))
        info['mode'] = 'corner'
        info['pos'] = [round(r.x0), round(r.y1)]
    if not dry:
        d.saveIncr()
    return info


if __name__ == '__main__':
    targets = [p for p in plan if not p['no_file'] and len(p['hits']) == 1 and p['ext'] == '.pdf']
    only = [a for a in sys.argv[1:] if not a.startswith('--')]
    if only:
        targets = [t for t in targets if any(o in t['rel'] for o in only)]
    DONE = ['DG20260911金炜', 'DG20260911欧凯锦漫']
    targets = [t for t in targets if not any(d in t['rel'] for d in DONE)]
    dry = '--dry' in sys.argv
    ok = fail = 0
    for t in targets:
        no = t['hits'][0]
        try:
            info = write_pdf(t['rel'], no, dry=dry)
            print(f"{info['mode']:7s} {t['rel'][:36]:38s} {no} {info.get('pos')}")
            ok += 1 if info['mode'] != 'fail' else 0
            fail += 1 if info['mode'] == 'fail' else 0
        except Exception as e:
            print('ERR', t['rel'], e)
            fail += 1
    print('ok', ok, 'fail', fail)
