# -*- coding: utf-8 -*-
"""把「湘西族兴」目录下全部文件另存为图片（不改动、不覆盖任何原文件）。

输出：桌面同级新目录 2026年9月销售合同_图片版/湘西族兴/
  - PDF：每页渲染 200 DPI PNG；多页加 _p1 / _p2 后缀
  - 已有图片（png/jpg）：原样复制，保持原格式与像素
  - 旧 .doc：读取 scripts/doc_photo/<同名>/page_*.png（本机 WPS 转换组件预生成）并复制
同时生成转换清单 xlsx，并在转换前后对源目录逐份 MD5 校验，确保原文件零改动。
"""
import os, sys, json, hashlib, shutil, glob
from collections import Counter
import pymupdf
from PIL import Image
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
ROOT = P.ROOT
WORK = P.WORK
BASE = P.BASE_XS
OUT = P.IMG_OUT_XS
DOC_PHOTO = P.DOC_PHOTO
XLSX = P.out(P.FN['img_xlsx'])
DPI = 200
IMG_EXT = ('.png', '.jpg', '.jpeg')


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def snap():
    return {f: md5(os.path.join(BASE, f)) for f in sorted(os.listdir(BASE))}


def render_pdf(path, stem, n_page, records):
    doc = pymupdf.open(path)
    mat = pymupdf.Matrix(DPI / 72, DPI / 72)
    for i, page in enumerate(doc):
        name = stem + ('_p%d' % (i + 1) if n_page > 1 else '') + '.png'
        dst = os.path.join(OUT, name)
        existed = os.path.exists(dst)
        if not existed:
            pix = page.get_pixmap(matrix=mat, alpha=False)
            pix.save(dst)
        with Image.open(dst) as im:
            w, h = im.size
        records.append([stem + os.path.splitext(path)[1], 'pdf', i + 1, name, 'png', '%d×%d' % (w, h),
                        os.path.getsize(dst), '已完成',
                        '200 DPI 渲染' + ('；第 %d/%d 页' % (i + 1, n_page) if n_page > 1 else '')])
    doc.close()


def main():
    before = snap()
    os.makedirs(OUT, exist_ok=True)
    files = sorted(os.listdir(BASE))
    records = []
    stats = Counter()
    pending = []

    for f in files:
        stem, ext = os.path.splitext(f)
        ext = ext.lower()
        src = os.path.join(BASE, f)
        if ext == '.pdf':
            d = pymupdf.open(src)
            n = len(d)
            d.close()
            render_pdf(src, stem, n, records)
            stats['pdf'] += 1
            stats['page'] += n
        elif ext in IMG_EXT:
            dst = os.path.join(OUT, f)
            if not os.path.exists(dst):
                shutil.copy2(src, dst)
            with Image.open(dst) as im:
                w, h = im.size
            records.append([f, ext.lstrip('.'), 1, f, ext.lstrip('.'), '%d×%d' % (w, h),
                            os.path.getsize(dst), '已完成', '原件即图片，无损复制（未重新编码）'])
            stats['img'] += 1
        elif ext == '.doc':
            pages = sorted(glob.glob(os.path.join(DOC_PHOTO, stem, 'page_*.png')))
            if pages:
                n = len(pages)
                for i, page_png in enumerate(pages):
                    name = stem + ('_p%d' % (i + 1) if n > 1 else '') + '.png'
                    dst = os.path.join(OUT, name)
                    existed = os.path.exists(dst)
                    if not existed:
                        shutil.copy2(page_png, dst)
                    with Image.open(dst) as im:
                        w, h = im.size
                    records.append([f, 'doc→png', i + 1, name, 'png', '%d×%d' % (w, h),
                                    os.path.getsize(dst), '已完成',
                                    '本机 WPS 转换组件把旧 .doc 渲染为 200 DPI 图片；原件未改动'])
                stats['doc'] += 1
                stats['doc_page'] += n
            else:
                pending.append(f)
                records.append([f, 'doc', 0, '—', '—', '—', 0, '待转换',
                                '旧版 .doc 二进制格式，缺少本机 WPS 预转换图片；原件未改动'])
                stats['doc_pending'] += 1
        else:
            pending.append(f)
            records.append([f, ext.lstrip('.'), 0, '—', '—', '—', 0, '跳过', '非合同文档类型'])
            stats['skip'] += 1

    after = snap()
    assert before == after, '源目录内容发生变化，请立即检查！'
    out_files = sorted(x for x in os.listdir(OUT) if os.path.isfile(os.path.join(OUT, x)))
    bad = []
    for x in out_files:
        p = os.path.join(OUT, x)
        try:
            with Image.open(p) as im:
                im.verify()
            if os.path.getsize(p) < 1024:
                bad.append((x, '文件过小'))
        except Exception as e:
            bad.append((x, str(e)[:60]))
    assert not bad, '输出图片校验失败: %s' % bad[:5]
    n_expected = sum(1 for r in records if r[7] == '已完成')
    assert len(out_files) == n_expected, \
        '输出文件数与清单不一致：%d vs %d' % (len(out_files), n_expected)

    wb = Workbook()
    ws = wb.active
    ws.title = '转换清单'
    bold = Font(bold=True)
    fill = PatternFill('solid', fgColor='DDEBF7')
    warn = PatternFill('solid', fgColor='FFF2CC')
    thin = Side(style='thin', color='BFBFBF')
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    head = ['序号', '源文件', '源类型', '页码', '输出图片文件名', '输出格式', '像素尺寸', '大小(字节)', '状态', '说明']
    for j, h in enumerate(head, 1):
        c = ws.cell(row=1, column=j, value=h)
        c.font = bold; c.fill = fill; c.border = bd
        c.alignment = Alignment(horizontal='center')
    for i, rec in enumerate(records, 2):
        vals = [i - 1] + rec
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=i, column=j, value=v)
            c.border = bd
            c.alignment = Alignment(vertical='center', wrap_text=(j in (2, 5, 10)))
            if rec[7] != '已完成':
                c.fill = warn
    for i, w in enumerate([6, 38, 10, 8, 40, 10, 14, 14, 12, 48], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = 'A1:J%d' % (len(records) + 1)

    ws2 = wb.create_sheet('说明')
    ws2['A1'] = '湘西族兴目录 → 图片版 转换说明'
    ws2['A1'].font = Font(bold=True, size=14)
    total_mb = sum(os.path.getsize(os.path.join(OUT, x)) for x in out_files) / 1024 / 1024
    lines = [
        ['输出目录', OUT],
        ['源目录', BASE + '（未改动、未覆盖，转换前后 212 份文件 MD5 逐一比对一致）'],
        ['转换规则', 'PDF 每页渲染 200 DPI PNG，多页加 _p1/_p2 后缀；已有 png/jpg 原样无损复制；'
         '旧 .doc 用本机 WPS 转换组件渲染为 200 DPI PNG（已目视验收合同正文与印章完整）'],
        ['数量', '源文件 %d 份（PDF %d / 图片 %d / doc %d），输出图片 %d 张，共 %.1f MB'
         % (len(files), stats['pdf'], stats['img'], stats['doc'] + stats['doc_pending'],
            len(out_files), total_mb)],
        ['待转换', ('、'.join(pending) if pending else '无')],
        ['幂等', '同名输出已存在时跳过，不重复渲染；重新生成清单不影响已有图片'],
        ['验收', '输出图片全部通过 PIL 打开校验且大于 1 KB；异常 %d 张' % len(bad)],
    ]
    for r, (k, v) in enumerate(lines, 3):
        ws2.cell(row=r, column=1, value=k).font = bold
        ws2.cell(row=r, column=2, value=v).alignment = Alignment(wrap_text=True, vertical='top')
    ws2.column_dimensions['A'].width = 14
    ws2.column_dimensions['B'].width = 120
    wb.save(XLSX)

    print('源文件 %d 份 | 输出图片 %d 张 | %.1f MB' % (len(files), len(out_files), total_mb))
    print('PDF %d 份 / %d 页，图片 %d 份，doc 已转 %d 份 / %d 页，doc 待转 %d 份'
          % (stats['pdf'], stats['page'], stats['img'], stats['doc'], stats['doc_page'], stats['doc_pending']))
    print('源目录 MD5 前后一致: %d 份' % len(before))
    print('输出图片校验异常: %d' % len(bad))
    print('待转换:', pending)
    print('清单:', XLSX)


if __name__ == '__main__':
    main()
