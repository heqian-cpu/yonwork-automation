# -*- coding: utf-8 -*-
"""2026年9月销售合同批量重命名。

规则：长沙族兴 -> CZ + 单据日期 + 客户简称；湘西族兴 -> XS + 单据日期 + 客户简称。
同一主体 / 同一日期 / 同一客户有多份时，按用友合同编号加对应后缀区分。

默认 dry-run：生成对照表与 rename_plan.json，不动磁盘。
加 --apply：先备份由调用方完成，本脚本分两阶段、每批 10 份执行重命名并逐批校验。
"""
import os
import re
import sys
import json
from collections import defaultdict, Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from readxl import read
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = P.ROOT
BASE = P.BASE
TABLE = P.out(f'{P.CN_YM}合同盖章核查表_最终版_删重后.xlsx')
PLAN_JSON = os.path.join(WORK, 'rename_plan.json')
OUT_XLSX = P.out(P.FN['rename_xlsx'])

SPECIAL_SHORT = {
    '微信图片_20260914162803_7_23': '河南兴顺',
    'XXH20260901 销售合同 ASIA STAR': 'ASIASTAR',
}
ILLEGAL = set('\\/:*?"<>|')


def short_name(stem):
    if stem in SPECIAL_SHORT:
        return SPECIAL_SHORT[stem]
    m = re.match(r'^([\u4e00-\u9fff]+)', stem)
    if m and ('XSCK' in stem or stem.startswith('XXH') or 'DG' not in stem):
        return m.group(1)
    s = re.sub(r'^DG', '', stem)
    s = re.sub(r'20\d{6}', '', s)
    s = re.sub(r'\s*\(\d+\)\s*$', '', s)
    s = re.sub(r'[A-Z]{2,}\d[A-Z0-9]*$', '', s)
    s = re.sub(r'\d+$', '', s)
    return s.strip(' _-')


def primary_rank(it):
    """同编号同格式的重复件排序：明显副本 / 归档日期与单据日期不符的排后。"""
    rank = 0
    if re.search(r'\(\d+\)$', it['stem']):
        rank += 10
    d = it['dir'].split('/')[-1] if it['dir'] else ''
    if d.startswith('9.') and d[2:].isdigit() and int(d[2:]) != int(it['date'][-2:]):
        rank += 10
    return (rank, it['rel'])


def doc_date(stem, no, rel):
    m = re.search(r'(20\d{6})', stem)
    if m:
        return m.group(1)
    if no:
        m = re.search(r'(20\d{6})', no)
        if m:
            return m.group(1)
    d = rel.split('/')[0].replace('9.', '')
    return '202609' + d.zfill(2)


def build_plan():
    tbl = {r[1]: r for r in read(TABLE, 1)[1:]}
    real = []
    for root, _dirs, files in os.walk(BASE):
        for f in files:
            real.append(os.path.relpath(os.path.join(root, f), BASE).replace('\\', '/'))
    real.sort()

    items = []
    for rel in real:
        r = tbl.get(rel, [])
        cust, no, org = (r[3], r[4], r[5]) if r else ('', '', '')
        stem, ext = os.path.splitext(os.path.basename(rel))
        prefix = 'XS' if org == '湘西族兴科技' else ('CZ' if org == '长沙族兴新材料' else '')
        if not prefix:
            prefix = 'XS' if ('XZ' in stem or 'XZ' in no) else ''
        d = doc_date(stem, no, rel)
        sn = short_name(stem)
        tail = no[-4:] if re.fullmatch(r'[A-Z]{2}-XS-\d{8}-\d{4}', no or '') else ''
        items.append(dict(rel=rel, dir=os.path.dirname(rel), stem=stem, ext=ext,
                          prefix=prefix, date=d, short=sn, no=no, org=org,
                          cust=cust, tail=tail, suffix='', base=prefix + d + sn,
                          tag='', group_size=1))

    groups = defaultdict(list)
    for it in items:
        groups[(it['prefix'], it['date'], it['short'])].append(it)

    notes = []
    for key, g in sorted(groups.items()):
        base = g[0]['base']
        for it in g:
            it['group_size'] = len(g)
        if len(g) == 1:
            g[0]['new_stem'] = base
            continue
        keys = [it['tail'] or 'NO' for it in g]
        if len(set(keys)) == len(g):
            for it in g:
                it['suffix'] = '-' + it['tail']
                it['new_stem'] = base + it['suffix']
                it['tag'] = '编号不同，按编号尾号区分'
        else:
            sub = defaultdict(list)
            for it in g:
                sub[it['tail'] or 'NO'].append(it)
            for k, sg in sub.items():
                exts = [it['ext'] for it in sg]
                if len(sg) == 1:
                    sg[0]['new_stem'] = base + '-' + k
                    sg[0]['suffix'] = '-' + k
                    sg[0]['tag'] = '编号不同，按编号尾号区分'
                elif len(set(exts)) == len(sg):
                    for it in sg:
                        it['new_stem'] = base
                        it['tag'] = '同一合同编号的不同格式（pdf / 图片），靠扩展名区分'
                else:
                    sg = sorted(sg, key=primary_rank)
                    for i, it in enumerate(sg):
                        it['suffix'] = '-' + k if i == 0 else '-' + k + '-副本%d' % (i + 1)
                        it['new_stem'] = base + it['suffix']
                        it['tag'] = ('同一合同编号的第 %d 份（重复归档 / 不同扫描件），'
                                     '加副本后缀区分，建议人工确认是否只保留一份' % (i + 1))
        notes.append((key, g))

    for it in items:
        it['new_name'] = it['new_stem'] + it['ext']
        it['new_rel'] = (it['dir'] + '/' if it['dir'] else '') + it['new_name']

    # 合法性 / 唯一性检查
    problems = []
    for it in items:
        if not it['prefix'] or not it['short'] or not re.fullmatch(r'20\d{6}', it['date']):
            problems.append('字段缺失: ' + it['rel'])
        if any(ch in ILLEGAL for ch in it['new_name']):
            problems.append('非法字符: ' + it['new_name'])
    dup = [k for k, v in Counter(it['new_rel'] for it in items).items() if v > 1]
    for k in dup:
        problems.append('目标名重复: ' + k)
    return items, notes, problems


def write_report(items, notes, problems):
    wb = Workbook()
    ws = wb.active
    ws.title = '重命名对照'
    bold = Font(bold=True)
    fill = PatternFill('solid', fgColor='DDEBF7')
    warn = PatternFill('solid', fgColor='FFF2CC')
    thin = Side(style='thin', color='BFBFBF')
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    head = ['序号', '原文件（相对路径）', '原文件名', '新文件（相对路径）', '新文件名',
            '主体前缀', '单据日期', '客户简称', '客户全称', '用友合同编号',
            '同组份数', '后缀', '处理说明']
    for j, h in enumerate(head, 1):
        c = ws.cell(row=1, column=j, value=h)
        c.font = bold
        c.fill = fill
        c.border = bd
        c.alignment = Alignment(horizontal='center')
    for i, it in enumerate(items, 2):
        vals = [i - 1, it['rel'], os.path.basename(it['rel']), it['new_rel'], it['new_name'],
                it['prefix'], it['date'], it['short'], it['cust'], it['no'],
                it['group_size'], it['suffix'], it['tag']]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=i, column=j, value=v)
            c.border = bd
            c.alignment = Alignment(vertical='center', wrap_text=(j in (2, 4, 9, 13)))
            if it['group_size'] > 1:
                c.fill = warn
    for i, w in enumerate([6, 42, 34, 42, 34, 9, 12, 15, 32, 24, 9, 18, 52], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = 'A1:M%d' % (len(items) + 1)

    ws2 = wb.create_sheet('说明')
    ws2['A1'] = '重命名规则与待确认事项'
    ws2['A1'].font = Font(bold=True, size=14)
    lines = [
        ['规则', '长沙族兴 = CZ + 单据日期 + 客户简称；湘西族兴 = XS + 单据日期 + 客户简称'],
        ['日期口径', '优先取文件名中的 8 位单据日期（9.4 载福按用户要求保留 09-04），缺失时取用友编号日期，再兜底取所在目录日期'],
        ['后缀口径', '同主体 / 同日期 / 同客户多份：编号不同则加 -编号末4位；编号相同但格式不同则靠扩展名区分；编号相同且格式相同则加 -副本N'],
        ['文件总数', str(len(items))],
        ['主体分布', 'XS %d 份 / CZ %d 份' % (sum(1 for i in items if i['prefix'] == 'XS'),
                                          sum(1 for i in items if i['prefix'] == 'CZ'))],
        ['多份组', '%d 组' % sum(1 for _k, g in notes if len(g) > 1)],
        ['问题', '；'.join(problems) if problems else '无'],
        ['执行方式', '两阶段重命名（先临时名，再目标名），每批 10 份、逐批校验；执行前整目录备份'],
        ['同步范围', '磁盘文件名、work/s9 索引 json、核查明细路径、report_final.py 中的路径常量'],
    ]
    for i, (a, b) in enumerate(lines, 3):
        ws2.cell(row=i, column=1, value=a).font = bold
        c = ws2.cell(row=i, column=2, value=b)
        c.alignment = Alignment(wrap_text=True, vertical='center')
        ws2.row_dimensions[i].height = 32
    ws2.column_dimensions['A'].width = 16
    ws2.column_dimensions['B'].width = 110
    wb.save(OUT_XLSX)
    json.dump(items, open(PLAN_JSON, 'w', encoding='utf8'), ensure_ascii=False, indent=1)


def apply_plan(items):
    """两阶段重命名，每批 10 份，逐批校验。"""
    tmp = {}
    for i, it in enumerate(items):
        tmp[it['rel']] = '__RN_TMP_%04d__%s' % (i, it['ext'])
    batches = [items[i:i + 10] for i in range(0, len(items), 10)]

    def check(expect, stage, bi):
        now = set()
        for root, _d, fs in os.walk(BASE):
            for f in fs:
                now.add(os.path.relpath(os.path.join(root, f), BASE).replace('\\', '/'))
        missing = [p for p in expect if p not in now]
        if missing:
            raise RuntimeError('第%d批(%s)校验失败，缺失: %s' % (bi, stage, missing[:3]))

    for bi, batch in enumerate(batches, 1):
        for it in batch:
            os.rename(os.path.join(BASE, it['rel']),
                      os.path.join(BASE, (it['dir'] + '/' if it['dir'] else '') + tmp[it['rel']]))
        done_idx = set(range(bi * 10)) & set(range(len(items)))
        expect = set()
        for i, it in enumerate(items):
            pre = it['dir'] + '/' if it['dir'] else ''
            expect.add(pre + (tmp[it['rel']] if i in done_idx else os.path.basename(it['rel'])))
        check(expect, '临时名', bi)
        print('阶段1 第%d/%d批 完成' % (bi, len(batches)))

    for bi, batch in enumerate(batches, 1):
        for it in batch:
            src = os.path.join(BASE, (it['dir'] + '/' if it['dir'] else '') + tmp[it['rel']])
            os.rename(src, os.path.join(BASE, it['new_rel']))
        done_idx = set(range(bi * 10)) & set(range(len(items)))
        expect = set()
        for i, it in enumerate(items):
            pre = it['dir'] + '/' if it['dir'] else ''
            expect.add(pre + (it['new_name'] if i in done_idx else tmp[it['rel']]))
        check(expect, '目标名', bi)
        print('阶段2 第%d/%d批 完成' % (bi, len(batches)))

    print('重命名完成，共', len(items), '份')


if __name__ == '__main__':
    items, notes, problems = build_plan()
    if '--apply' in sys.argv:
        saved = json.load(open(PLAN_JSON, encoding='utf8'))
        cur = {(i['rel'], i['new_rel'], i['new_name']) for i in items}
        old = {(i['rel'], i['new_rel'], i['new_name']) for i in saved}
        assert cur == old, '计划与磁盘文件不一致，请重新 dry-run 后再执行'
        apply_plan(saved)
    else:
        write_report(items, notes, problems)
        print('文件', len(items), 'XS', sum(1 for i in items if i['prefix'] == 'XS'),
              'CZ', sum(1 for i in items if i['prefix'] == 'CZ'))
        print('多份组', sum(1 for _k, g in notes if len(g) > 1))
        for key, g in notes:
            if len(g) > 1:
                print('组', key, len(g), '份')
                for it in g:
                    print('   ', it['rel'], '->', it['new_name'], '|', it['tag'])
        print('问题', problems if problems else '无')
        print('示例', [it['new_name'] for it in items[:5]])
        print('对照表', OUT_XLSX)
