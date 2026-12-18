# -*- coding: utf-8 -*-
"""生成9月合同盖章核查表（汇总 + 明细）。按磁盘当前真实状态输出。"""
import os
import json
import re
import pymupdf
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = P.ROOT
OUT = P.out(f'{P.CN_YM}合同盖章核查表_更新版.xlsx')

audit = json.load(open(os.path.join(WORK, 'audit9.json'), encoding='utf8'))
img_done = json.load(open(os.path.join(WORK, 'img_done.json'), encoding='utf8'))
qt_done = {r['rel'] for r in json.load(open(os.path.join(WORK, 'qt_log.json'), encoding='utf8'))}

TZL = '9.2/天之珑XSCK-XZ-20260902-0014.pdf'
YXC = '湘西族兴/XS20260907亿鑫彩.pdf'
WXT = '9.3/XS20260903微新涂-0020-副本2.pdf'

rows = []
for x in audit:
    rel, ext, cust = x['rel'], x['ext'], x.get('cust') or ''
    no = x.get('no_any') or x.get('no2') or ''
    if ext == '.pdf' and not no:
        try:
            d = pymupdf.open(x['p'])
            m = re.findall(r'[A-Z]{2}-XS-\d{8}-\d{4}', d[0].get_text())
            d.close()
            no = m[0] if m else ''
        except Exception:
            pass
    if ext in ('.png', '.jpg', '.jpeg'):
        no = img_done.get(rel) or no

    zy = '有' if x.get('has_zy') else '缺'
    cu = '有' if x.get('cseal') else '缺'
    note = ''

    if rel == TZL:
        no = no or '—（送货单，暂缓）'
        zy, cu = '不适用', '待补（暂缓）'
        note = '送货单：按用户要求暂不处理，编号与客户签收章留待后续确认'
    elif rel == YXC:
        zy, cu = '有', '缺'
        note = '标准合同，族兴章已盖；印章库无该客户印章图，需提供印章图后补客户章'
    elif rel == WXT:
        zy, cu = '原件已盖', '原件已盖'
        note = '整页扫描件：供方、需方两枚章均已印在纸上，程序无法按内嵌图识别，已目视确认'
    elif '擎天' in rel and x.get('typ') == '?':
        zy, cu = '有（补盖）', '原件已盖'
        note = ('扫描订货单：客户章（擎天材料科技 合同专用章(2)，与合同主体一致）已印在原件；'
                '已在「供方（盖章）」栏补盖湘西族兴合同专用章' + ('并验收' if rel in qt_done else ''))
    elif '奇博' in rel and x.get('typ') == '?':
        zy, cu = '不适用', '已盖（目视）'
        note = '销售出库单：客户章已盖；单据性质无需族兴合同专用章'
    elif x.get('typ') == '?':
        note = '扫描件/非标准模板，需人工确认'
    elif ext in ('.png', '.jpg', '.jpeg'):
        zy, cu = '—', '—'
        n = len(x.get('seals', []))
        note = ('图片类客户单据：检测到 %d 枚红章；' % n if n else '图片类客户单据：未检测到红章；')
        note += '版式各异、自动定位易错位，未自动补章，需人工逐份确认'
    elif ext == '.doc':
        zy, cu = '—', '—'
        note = 'Word 文档，未纳入本次 PDF/图片自动处理，需人工确认'

    if ext in ('.png', '.jpg', '.jpeg') and not img_done.get(rel):
        note += '；未匹配到用友编号，图上未写号'

    rows.append([rel, ext.lstrip('.'), cust, no, zy, cu, note])

wb = Workbook()
ws = wb.active
ws.title = '汇总'
bold = Font(bold=True, size=11)
title_font = Font(bold=True, size=15)
thin = Side(style='thin', color='BFBFBF')
bd = Border(left=thin, right=thin, top=thin, bottom=thin)
hdr_fill = PatternFill('solid', fgColor='DDEBF7')

pdf = [r for r in rows if r[1] == 'pdf']
img = [r for r in rows if r[1] in ('png', 'jpg', 'jpeg')]
doc = [r for r in rows if r[1] == 'doc']
n_pdf = len(pdf)
n_no = sum(1 for r in pdf if r[3] and re.match(r'^[A-Z]{2}-XS-', r[3]))
n_zy = sum(1 for r in pdf if r[4].startswith('有'))
n_cu = sum(1 for r in pdf if r[5].startswith('有'))
n_img_no = sum(1 for r in img if img_done.get(r[0]))

ws['A1'] = '2026年9月销售合同 用友编号 / 族兴合同专用章 / 客户盖章 核查结果'
ws['A1'].font = title_font
ws.merge_cells('A1:D1')
ws['A2'] = '核查范围'
ws['B2'] = r'C:\Users\Administrator\Desktop\合同\2026年黄\2026年9月销售合同'
ws.merge_cells('B2:D2')
ws['A3'] = '统计口径'
ws['B3'] = '按磁盘当前文件实时重跑（含 2025→2026 改名、源亚德定向补号、擎天补章、淡章加深）'
ws.merge_cells('B3:D3')

data = [
    ['核查项', '已完成 / 总数', '说明 / 待办'],
    ['文件总数（PDF %d + 图片 %d + Word %d）' % (n_pdf, len(img), len(doc)),
     '%d' % len(rows), '按日期分 25 个子目录'],
    ['① 用友合同编号（PDF）', '%d / %d' % (n_no, n_pdf),
     '缺 1 份为 9.2 天之珑送货单，按用户要求暂不处理；伟祥/爱玛已由 2025 改名为 2026 并补号，源亚德 3 份按型号/数量/金额区分补号'],
    ['② 族兴合同专用章（PDF）', '%d / %d' % (n_zy, n_pdf),
     '电子章指纹确认（含擎天 4 份补盖）；另 1 份微新涂为整页扫描件两章已在纸上、2 份奇博出库单不适用、1 份天之珑暂缓'],
    ['③ 客户盖章（PDF）', '%d / %d' % (n_cu, n_pdf),
     '可识别电子客户章；另 5 份扫描件（擎天 4 + 微新涂 1）与 2 份奇博出库单已目视确认。缺 2 份：天之珑暂缓、亿鑫彩印章库无图待补'],
    ['图片类编号', '%d / %d' % (n_img_no, len(img)),
     '图上已写号；3 份（9.18 翔远 ×2、9.4 载福）未匹配到用友编号'],
    ['图片类盖章', '未自动处理',
     '43 份客户自制单据版式各异，试排 8 份有 4 份错位，自动定位不可靠，建议人工逐份确认后再补'],
    ['Word 文档', '未处理', '2 份 .doc，未纳入本次自动处理'],
    ['【尚未闭环】', '4 类',
     '① 亿鑫彩客户章需提供印章图；② 天之珑送货单按用户要求暂缓；③ 图片类 43 份盖章待人工确认；④ 图片类 3 份缺用友编号'],
]
r0 = 5
for i, row in enumerate(data):
    for j, v in enumerate(row):
        c = ws.cell(row=r0 + i, column=j + 1, value=v)
        c.border = bd
        c.alignment = Alignment(vertical='center', wrap_text=True)
        if i == 0:
            c.font = bold
            c.fill = hdr_fill
        elif row[0].startswith('【'):
            c.font = bold
            c.fill = PatternFill('solid', fgColor='FFF2CC')
ws.column_dimensions['A'].width = 36
ws.column_dimensions['B'].width = 18
ws.column_dimensions['C'].width = 92
for i in range(r0 + 1, r0 + len(data)):
    ws.row_dimensions[i].height = 34

ws2 = wb.create_sheet('明细')
head = ['序号', '文件（相对路径）', '类型', '客户（需方）', '用友合同编号', '族兴合同专用章', '客户盖章', '备注']
for j, h in enumerate(head, 1):
    c = ws2.cell(row=1, column=j, value=h)
    c.font = bold
    c.fill = hdr_fill
    c.border = bd
    c.alignment = Alignment(horizontal='center', vertical='center')
for i, r in enumerate(rows, 2):
    for j, v in enumerate([i - 1] + r, 1):
        c = ws2.cell(row=i, column=j, value=v)
        c.border = bd
        c.alignment = Alignment(vertical='center', wrap_text=(j in (2, 4, 8)))
        if j in (6, 7) and v in ('缺', '待补（暂缓）'):
            c.fill = PatternFill('solid', fgColor='FCE4D6')
widths = [6, 46, 7, 34, 22, 16, 14, 62]
for i, w in enumerate(widths, 1):
    ws2.column_dimensions[get_column_letter(i)].width = w
ws2.freeze_panes = 'A2'
ws2.auto_filter.ref = 'A1:H%d' % (len(rows) + 1)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
wb.save(OUT)
print('已生成', OUT)
print('PDF', n_pdf, '编号', n_no, '族兴章', n_zy, '客户章', n_cu,
      '图片编号', n_img_no, '/', len(img))
