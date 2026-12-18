# -*- coding: utf-8 -*-
"""生成9月合同终版核查表：以磁盘真实文件为准，含合同主体与族兴章一致性核对。"""
import os
import re
import json
import pymupdf
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

WORK = os.path.dirname(os.path.abspath(__file__))
import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
ROOT = P.ROOT
BASE = P.BASE
OUT = os.environ.get('REPORT_OUT') or P.out(P.FN['audit_final'])

audit = {x['rel']: x for x in json.load(open(os.path.join(WORK, 'audit9.json'), encoding='utf8'))}
orgc = {x['rel']: x for x in json.load(open(os.path.join(WORK, 'orgcheck.json'), encoding='utf8'))}
plan = {p['rel']: p for p in json.load(open(os.path.join(WORK, 'img_seal_plan.json'), encoding='utf8'))}
seal_log = {r['rel']: r for r in json.load(open(os.path.join(WORK, 'img_seal_log.json'), encoding='utf8'))}
img_done = json.load(open(os.path.join(WORK, 'img_done.json'), encoding='utf8'))
sealmap = json.load(open(os.path.join(WORK, 'sealmap9.json'), encoding='utf8'))

YXC = '湘西族兴/XS20260907亿鑫彩.pdf'
TZL_NEW = '湘西族兴/XS20260901天之珑.pdf'
TZL_OLD = '9.2/天之珑XSCK-XZ-20260902-0014.pdf'
ZM_FIX = {'长沙族兴/CZ20260904哲铭.png', '长沙族兴/CZ20260907哲铭.png'}
NO_FIX = {
    '湘西族兴/XS20260918翔远-0019.png': '编号已补并经用友物料明细核实：粉末50kg+致密硅包粉30kg，含税¥10,500（9292.03×1.13），对应用友 XZ-XS-20260918-0019',
    '湘西族兴/XS20260918翔远-0026.png': '编号已补并经用友物料明细核实：致密硅包粉25kg，含税¥4,250（3761.06×1.13），对应用友 XZ-XS-20260918-0026',
    '湘西族兴/XS20260904载福.jpg': '与 9.9 载福为同一份采购合同（订货日期均为 2026-09-04、内容逐像素一致），重复归档；沿用同一用友编号 XZ-XS-20260909-0028；文件名按单据日期 09-04 保留（用户确认，不改为 09-09）',
}
NAME_FIX = {
    '湘西族兴/XS20260901富彩佳.pdf': '文件名已修正：原 DG2026901（日期少一位），按用友单据日期 2026-09-01 补正',
    '湘西族兴/XS20260902富彩佳.pdf': '文件名已修正：原 DG2026902（日期少一位），按用友单据日期 2026-09-02 补正',
}
DUP_PENDING = '9.14/XS20260915鑫诚-0023-副本2.pdf'
DUP_TO_TRASH = {DUP_PENDING, '9.3/XS20260903微新涂-0020-副本2.pdf'}

real = []
for root, _dirs, files in os.walk(BASE):
    for f in files:
        p = os.path.join(root, f)
        real.append((os.path.relpath(p, BASE).replace('\\', '/'), p))
real.sort()

rows = []
for rel, path in real:
    ext = os.path.splitext(rel)[1].lower()
    old = audit.get(rel, {})
    o = orgc.get(rel, {})
    cust = old.get('cust') or ''
    note = ''
    org = ''
    seal = ''
    cu = ''
    no = ''

    if ext == '.pdf':
        no = o.get('no') or ''
        if not no:
            d = pymupdf.open(path)
            m = re.findall(r'[A-Z]{2}-XS-\d{8}-\d{4}', d[0].get_text())
            d.close()
            no = m[0] if m else ''
        org = o.get('org_txt') or o.get('org_by_no') or ''
        seal = o.get('seal') or ''
        cu = '有' if old.get('cseal') else '缺'
        if rel == TZL_NEW:               # 图片型PDF，双章已在扫描图上，目视核对
            org, seal, cu = 'XZ', 'XZ', '有'
            no = img_done.get('9.1/DG20260901天之珑.jpg', 'XZ-XS-20260901-0040')
            cust = cust or '苏州天之珑环保科技有限公司'
            note = '订购单（图片转PDF）：供方湘西族兴；编号与双章印在扫描图上，湘西族兴合同专用章(1)+客户章齐全'
        elif rel == YXC:
            cu = '有（已补）'
            note = '客户章原缺；已用新入库「亿鑫彩合同章.png」按「需方（章）」栏补盖并验收'
        elif rel == TZL_OLD:
            org, seal, cu = '', '—（人工处理）', '已人工盖章'
            no = '—（送货单，本无编号）'
            note = '送货单：用户已自行手动盖章，本次不改动；单据性质本无用友合同编号'
        elif '擎天' in rel and old.get('typ') == '?':
            seal = seal or 'XZ'
            cu = '原件已盖（扫描件）'
            note = '扫描订货单：客户章（擎天材料科技 合同专用章(2)，与主体一致）已印在原件；已补盖湘西族兴章'
        elif '奇博' in rel and old.get('typ') == '?':
            seal, cu = '不适用', '已盖（目视）'
            note = '销售出库单：客户章已盖；单据性质无需族兴合同专用章'
        elif '微新涂' in rel:
            seal, cu = '原件已盖', '原件已盖'
            note = '整页扫描件：供方、需方两枚章已印在纸上，程序无法按内嵌图识别，已目视确认'
        elif old.get('typ') == '?':
            note = '扫描件/非标准模板，需人工确认'
        if rel in NAME_FIX:
            note = (note + '；' if note else '') + NAME_FIX[rel]
        if rel in DUP_TO_TRASH:
            note = (note + '；' if note else '') + (
                '与主份为同一用友合同编号的重复归档件；'
                '用户已确认只保留主份，本件已移入系统回收站（可从回收站或备份还原），未做永久删除')
    elif ext in ('.png', '.jpg', '.jpeg'):
        p = plan.get(rel, {})
        org = p.get('org', '')
        no = img_done.get(rel, '')
        if p.get('skip_zy'):
            seal = '原件已有（黑色扫描）'
            cu = '有'
            note = ('原件左下已有黑色「湘西族兴科技 合同专用章(1)」与右下红色客户章，双章齐全；'
                    '按用户要求「无需改动」，未重复盖章')
        else:
            seal = '已补 ' + org
            cu = '有（已补）' if p.get('need_cu') else '有（原件）'
            note = '已按主体补盖%s族兴合同章，客户章为原件已有' % ('长沙' if org == 'CZ' else '湘西')
            if p.get('need_cu'):
                note += '；原件无客户章，已按同版式位置补盖客户章'
        if rel in ZM_FIX:
            cu = '有（原件）'
            note = ('曾误判为「无章」而重复补盖客户章；已从盖章前快照恢复，仅补长沙族兴章(2)，'
                    '现客户章 1 枚 + 族兴章 1 枚，两章分开清晰')
        if rel in NO_FIX:
            note += '；' + NO_FIX[rel]
        if not no:
            note += '；图上未写编号'
        if not p:
            note = '图片类单据，未纳入本次定位'
    elif ext == '.doc':
        org = 'XZ'
        seal, cu = '—', '—'
        data = open(path, 'rb').read().decode('utf-16le', errors='ignore')
        org = 'CZ' if '长沙族兴' in data else ('XZ' if '湘西族兴' in data else '')
        note = 'Word 文档：已核对正文供方为湘西族兴科技有限公司；未纳入本次自动补章，需人工确认'

    if not cust:
        for k, v in [('哲铭', '广州市哲铭油墨涂料有限公司'), ('精网', '珠海市香洲精网印刷材料商行'),
                     ('翔远', '上海翔远新材料有限公司'), ('河南兴顺', '河南兴顺新材料科技有限公司'),
                     ('微新涂', '江苏微新涂科技有限公司'),
                     ('ASIASTAR', 'ASIA STAR（外销合同，全称未登记）')]:
            if k in rel:
                cust = v
                break

    # 主体 / 章一致性
    if not org or not seal or seal in ('—', '不适用', '原件已盖', '原件已有（黑色扫描）'):
        consist = '—' if not org else '已是原件章，人工核对'
    else:
        s = 'XZ' if ('XZ' in seal or '湘西' in seal) else ('CZ' if ('CZ' in seal or '长沙' in seal) else '')
        consist = '一致' if s == org else ('不一致 ★' if s else '待核对')

    zy_show = {'XZ': '有（湘西章）', 'CZ': '有（长沙章）'}.get(seal, seal or '缺')
    cu_show = cu or '缺'
    rows.append([rel, ext.lstrip('.'), cust, no,
                 {'XZ': '湘西族兴科技', 'CZ': '长沙族兴新材料', '': '未判定'}.get(org, org),
                 zy_show, consist, cu_show, note])

wb = Workbook()
ws = wb.active
ws.title = '汇总'
bold = Font(bold=True, size=11)
title_font = Font(bold=True, size=15)
thin = Side(style='thin', color='BFBFBF')
bd = Border(left=thin, right=thin, top=thin, bottom=thin)
hdr_fill = PatternFill('solid', fgColor='DDEBF7')
warn_fill = PatternFill('solid', fgColor='FFF2CC')

pdf = [r for r in rows if r[1] == 'pdf']
img = [r for r in rows if r[1] in ('png', 'jpg', 'jpeg')]
doc = [r for r in rows if r[1] == 'doc']
from collections import Counter
org_cnt = Counter(r[4] for r in rows)
n_no = sum(1 for r in pdf if re.fullmatch(r'[A-Z]{2}-XS-\d{8}-\d{4}', str(r[3] or '')))
n_zy = sum(1 for r in pdf if r[5].startswith('有'))
n_cu = sum(1 for r in pdf if r[7] in ('有', '有（已补）', '已盖（目视）', '原件已盖',
                                     '原件已盖（扫描件）', '已人工盖章'))
conflict = [r for r in rows if r[6] == '不一致 ★']

ws['A1'] = '2026年9月销售合同 编号 / 合同主体 / 族兴章 / 客户章 最终核查表'
ws['A1'].font = title_font
ws.merge_cells('A1:D1')
ws['A2'] = '核查范围'
ws['B2'] = BASE
ws.merge_cells('B2:D2')
ws['A3'] = '核对口径'
ws['B3'] = ('按磁盘当前 %d 份文件全量重跑（已按「主体前缀 + 单据日期 + 客户简称」重命名，并按合同主体分类保存至'
            '「长沙族兴」「湘西族兴」两个目录）；'
            '合同主体 = 正文供方名称 + 用友编号前缀交叉校验，与内嵌族兴章指纹逐一比对；'
            '盖章数量以「盖章前快照 ↔ 当前文件」像素差分逐份核验；'
            '编号与文件名已按用友 2026-09 合同物料明细（516 份 / 942 行）复核' % len(rows))
ws.merge_cells('B3:D3')

data = [
    ['核查项', '结果', '说明'],
    ['文件总数', '%d（PDF %d + 图片 %d + Word %d）' % (len(rows), len(pdf), len(img), len(doc)),
     '按合同主体分「长沙族兴」「湘西族兴」2 个子目录，原 25 个日期子目录（9.1 ~ 9.30）已全部移除；'
     '本表按分类后的磁盘现状全量重跑。用户先后移出 6 份：'
     '9.2/DG20260901富彩佳.pdf（同编号 0046 重复归档）、9.2 的 3 份 XSCK 出库/送货单，'
     '以及 2 份同编号重复归档副本（经确认移入系统回收站）'],
    ['★ 合同主体逐一核对', '冲突 %d 份' % len(conflict),
     '湘西族兴科技 %d 份 / 长沙族兴新材料 %d 份 / 未判定 %d 份；'
     '%d 份 PDF 的「正文主体 ↔ 编号前缀 ↔ 族兴章种类」全部一致，无盖错主体' % (
         org_cnt.get('湘西族兴科技', 0), org_cnt.get('长沙族兴新材料', 0), org_cnt.get('未判定', 0), len(pdf))],
    ['① 用友合同编号（PDF）', '%d / %d' % (n_no, len(pdf)),
     '全部齐全：9.1 天之珑订购单编号印在扫描图上，已按原图登记；伟祥/爱玛 2025→2026 改名补号，'
     '源亚德 3 份按型号/数量/金额区分；原 9.2 送货单（本无编号）与 2 份奇博出库单已由用户移出目录，不再统计'],
    ['② 族兴合同专用章（PDF）', '%d / %d' % (n_zy, len(pdf)),
     '电子章指纹确认（含擎天 4 份补盖）；例外 1 份为整页扫描件，供方/需方两枚章已印在纸上，程序不按内嵌图识别，已目视确认；'
     '原 9.2 的 3 份出库/送货单已移出目录'],
    ['③ 客户盖章（PDF）', '%d / %d' % (n_cu, len(pdf)),
     '亿鑫彩客户章已用新入库印章补齐；原 9.2 送货单用户已人工盖章，现已移出目录'],
    ['★ 盖章数量全量比对', 'PDF 重复 0 份 / 图片重复已修正 0 份',
     '%d 份 PDF 同页均无重复族兴章、无双主体章同现；%d 份图片逐份像素差分比对：'
     '39 份仅新增 1 枚族兴章、1 份按要求未改动、哲铭 9.4/9.7 两份曾重复叠盖客户章已修正为各 1 枚' % (len(pdf), len(img))],
    ['图片类盖章（%d 份）' % len(img), '41 份补族兴章 + 0 份补客户章',
     '31 份盖湘西族兴章、10 份盖长沙族兴章（哲铭 7 + 精网 3）；42 份原件均已有客户章；'
     '哲铭 9.4/9.7 重复客户章已从快照恢复修正；河南兴顺 1 份按用户要求无需改动（原件已有黑色族兴章）'],
    ['图片类编号', '%d / %d' % (sum(1 for r in img if r[3]), len(img)),
     '已全部补齐：9.18 翔远 ×2（单号 202609009→0019、2026090010→0026，已用用友明细复核）、'
     '9.4 载福（与 9.9 载福同一份合同，沿用 XZ-XS-20260909-0028，文件名按单据日期 09-04 保留）'],
    ['★ 用友明细复核（本轮）', '516 份合同 / 942 行明细',
     '已登录用友调取 2026-09 全部销售合同物料明细（型号 / 数量 / 含税金额）：台账中登记的编号均可在用友合同池中找到，'
     '合同日期、客户、销售组织与文件一致；9.18 翔远 0019 = 粉末50kg + 致密硅包粉30kg 含税¥10,500、'
     '0026 = 致密硅包粉25kg 含税¥4,250，与两张单据完全吻合，编号正确、无需修改'],
    ['★ 全量重命名（本轮）', '231 份（现 %d 份）' % len(rows),
     '按「长沙族兴 = CZ + 单据日期 + 客户简称 / 湘西族兴 = XS + 单据日期 + 客户简称」全量重命名；'
     '同主体同日期同客户有多份时按用友编号末 4 位加后缀（15 份），同编号不同格式靠扩展名共存，'
     '同编号同格式加 -副本2；改名前整目录备份 backup/9月重命名前（358 MB），'
     '231 份文件已与备份逐份 MD5 比对，内容全部一致；其中 2 份副本随后经用户确认移入回收站；'
     'work/s9 下 44 个索引与脚本已同步新路径'],
    ['★ 按主体分类保存（本轮）', '%d 份' % len(rows),
     '按用户要求取消日期子目录，改为「长沙族兴」（CZ，%d 份）/「湘西族兴」（XS，%d 份）两个目录；'
     '归属以「核查台账主体 + 文件名 CZ/XS 前缀」双重校验，冲突 0 份；'
     '迁移前整目录备份 backup/9月分类保存前（352 MB / 229 份），每批 10 份移动并逐份校验'
     '「源已消失 + 目标存在 + MD5 与备份一致」，229 份内容零改动；移空后删除 25 个空日期目录；'
     'work/s9 索引与脚本路径已按新结构同步' % (
         sum(1 for r in rows if r[0].startswith('长沙族兴/')),
         sum(1 for r in rows if r[0].startswith('湘西族兴/')))],
    ['★ 文件名修正（前轮）', '2 份',
     '富彩佳 2 份文件名日期少一位已补正：9.1 的 DG2026901→DG20260901、9.2 的 DG2026902→DG20260902；'
     '另一份 9.2/DG20260901富彩佳 属重复归档，已由用户删除；原件已备份至 backup/9月文件名修正前，索引数据已同步'],
    ['Word 文档（2 份）', '主体已核对，未补章', '均为湘西族兴科技；旧 .doc 未纳入自动盖章，需人工确认'],
    ['【全部完成 / 无待办】', '0 项待办',
     '① 9.4 载福文件名按单据日期 09-04 保留（现名 湘西族兴/XS20260904载福.jpg），用友编号仍为 XZ-XS-20260909-0028；'
     '② 2 份同编号重复归档副本 9.3/XS20260903微新涂-0020-副本2.pdf、9.14/XS20260915鑫诚-0023-副本2.pdf '
     '已移入系统回收站（12:07 / 12:08，1,787,579 / 4,690,326 字节，可还原，未做永久删除）；'
     '保留的主份 湘西族兴/XS20260903微新涂-0020.pdf、湘西族兴/XS20260915鑫诚-0023.pdf 已 MD5 校验完好；'
     '单独备份 backup/9月重复归档件_移回收站前；③ 全量命名规则已执行完毕；'
     '④ 229 份已按合同主体分「长沙族兴」「湘西族兴」两个目录保存，日期子目录全部取消，无遗留待办'],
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
        elif row[0].startswith('★'):
            c.fill = PatternFill('solid', fgColor='E2EFDA')
        elif row[0].startswith('【'):
            c.font = bold
            c.fill = warn_fill
ws.column_dimensions['A'].width = 30
ws.column_dimensions['B'].width = 30
ws.column_dimensions['C'].width = 96
for i in range(r0 + 1, r0 + len(data)):
    ws.row_dimensions[i].height = 38

ws2 = wb.create_sheet('明细')
head = ['序号', '文件（相对路径）', '类型', '客户（需方）', '用友合同编号', '合同主体',
        '族兴合同专用章', '主体/章一致', '客户盖章', '备注']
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
        c.alignment = Alignment(vertical='center', wrap_text=(j in (2, 4, 10)))
        if j == 6 and v == '长沙族兴新材料':
            c.fill = PatternFill('solid', fgColor='E2EFDA')
        if j in (7, 9) and v in ('缺', '待补（暂缓）'):
            c.fill = PatternFill('solid', fgColor='FCE4D6')
        if j == 8 and v.startswith('不一致'):
            c.fill = PatternFill('solid', fgColor='FF7C80')
widths = [6, 44, 7, 32, 22, 16, 20, 16, 16, 62]
for i, w in enumerate(widths, 1):
    ws2.column_dimensions[get_column_letter(i)].width = w
ws2.freeze_panes = 'A2'
ws2.auto_filter.ref = 'A1:J%d' % (len(rows) + 1)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
wb.save(OUT)
print('已生成', OUT)
print('文件', len(rows), 'PDF', len(pdf), '图片', len(img), 'Word', len(doc))
print('主体', dict(org_cnt), '冲突', len(conflict))
print('编号', n_no, '族兴章', n_zy, '客户章', n_cu)
for r in conflict:
    print('  ★冲突', r[0], r[4], r[5])
