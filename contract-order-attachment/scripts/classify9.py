# -*- coding: utf-8 -*-
"""按合同主体（长沙族兴 / 湘西族兴）把 9 月合同从日期子目录迁移到两个主体目录。
用法：
  python classify9.py            # 只读：生成迁移计划 + 对照表，检查同名冲突
  python classify9.py --apply    # 执行：每批 10 份移动并校验，之后移除空的日期子目录
"""
import os, sys, re, json, hashlib
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from readxl import read
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
ROOT = P.ROOT
BASE = P.BASE
TBL = P.out(P.FN['audit_renamed'])
OUT_XLSX = P.out(P.FN['classify_xlsx'])
PLAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'classify_plan.json')
BAK = P.bak(P.FN['bak_classify'])
FOLDERS = ('长沙族兴', '湘西族兴')


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def scan():
    rows = read(TBL, 1)[1:]
    tbl = {r[1]: r for r in rows}
    real = []
    for root, _dirs, fs in os.walk(BASE):
        for f in fs:
            real.append(os.path.relpath(os.path.join(root, f), BASE).replace('\\', '/'))
    assert set(real) == set(tbl), '台账与磁盘文件不一致，请先重跑核查表'
    items = []
    for rel in sorted(real):
        r = tbl[rel]
        org, name = r[5], os.path.basename(rel)
        folder = '长沙族兴' if org == '长沙族兴新材料' else ('湘西族兴' if org == '湘西族兴科技' else '')
        assert folder, '主体未判定: ' + rel
        assert name[:2] == ('CZ' if folder == '长沙族兴' else 'XS'), '文件名前缀与主体不符: ' + rel
        items.append(dict(rel=rel, org=org, folder=folder, name=name,
                          new_rel=folder + '/' + name, cust=r[3], no=r[4],
                          ext=os.path.splitext(name)[1].lower()))
    dup = [k for k, v in Counter(i['new_rel'] for i in items).items() if v > 1]
    exists = [i['new_rel'] for i in items if os.path.exists(os.path.join(BASE, i['new_rel']))]
    return items, dup, exists


def write_report(items, dup, exists):
    wb = Workbook()
    ws = wb.active
    ws.title = '分类迁移对照'
    bold = Font(bold=True)
    fill = PatternFill('solid', fgColor='DDEBF7')
    cz = PatternFill('solid', fgColor='FCE4D6')
    thin = Side(style='thin', color='BFBFBF')
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    head = ['序号', '原文件（相对路径）', '原文件名', '目标文件（相对路径）', '目标目录',
            '合同主体', '客户全称', '用友合同编号', '文件类型']
    for j, h in enumerate(head, 1):
        c = ws.cell(row=1, column=j, value=h)
        c.font = bold; c.fill = fill; c.border = bd
        c.alignment = Alignment(horizontal='center')
    for i, it in enumerate(items, 2):
        vals = [i - 1, it['rel'], it['name'], it['new_rel'], it['folder'],
                it['org'], it['cust'], it['no'], it['ext'].lstrip('.')]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=i, column=j, value=v)
            c.border = bd
            c.alignment = Alignment(vertical='center', wrap_text=(j in (2, 4, 7)))
            if it['folder'] == '长沙族兴':
                c.fill = cz
    for i, w in enumerate([6, 44, 36, 40, 12, 18, 34, 24, 10], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = 'A1:I%d' % (len(items) + 1)

    ws2 = wb.create_sheet('说明')
    ws2['A1'] = '按主体分类保存 — 规则与待确认事项'
    ws2['A1'].font = Font(bold=True, size=14)
    lines = [
        ['目标结构', '%s/ 下只保留「长沙族兴」「湘西族兴」两个子目录，25 个日期子目录（9.1 ~ 9.30）在移空后删除' % BASE],
        ['归属判定', '以核查台账明细中的合同主体为准（正文供方名称 + 用友编号前缀 + 族兴章指纹三重交叉的结果），并与文件名 CZ / XS 前缀逐一复核'],
        ['文件名', '保持不变（仅移动，不重命名、不改动文件内容）；扩展名不变'],
        ['同名检查', '目标路径重复 %d 组，目标已存在 %d 份；必须均为 0 才可执行' % (len(dup), len(exists))],
        ['数量', '共 %d 份：湘西族兴 %d / 长沙族兴 %d' % (len(items),
            sum(1 for i in items if i['folder'] == '湘西族兴'),
            sum(1 for i in items if i['folder'] == '长沙族兴'))],
        ['执行方式', '整目录先备份到 backup/9月分类保存前；每批 10 份移动，逐份校验「源已消失 + 目标存在 + MD5 与备份一致」；全部完成后只删除空的日期目录'],
        ['同步范围', 'work/s9 下索引 json 与脚本中的完整相对路径 9.x/文件名 → 主体/文件名；核查台账按新路径重新生成'],
        ['风险', '桌面文件路径变化后，原有引用旧路径的快捷方式、索引、台账需用同步后的版本；已保留整目录备份可完整回滚'],
        ['不删除', '不删除任何合同文件；副本类文件此前已按确认移入系统回收站，本次不涉及'],
    ]
    for r, (k, v) in enumerate(lines, 3):
        ws2.cell(row=r, column=1, value=k).font = bold
        ws2.cell(row=r, column=2, value=v).alignment = Alignment(wrap_text=True, vertical='top')
    ws2.column_dimensions['A'].width = 16
    ws2.column_dimensions['B'].width = 110
    wb.save(OUT_XLSX)


def apply(items):
    assert os.path.isdir(BAK), '备份目录不存在，请先备份: ' + BAK
    for d in FOLDERS:
        os.makedirs(os.path.join(BASE, d), exist_ok=True)
    batches = [items[i:i + 10] for i in range(0, len(items), 10)]
    for bi, batch in enumerate(batches, 1):
        for it in batch:
            src = os.path.join(BASE, it['rel'])
            dst = os.path.join(BASE, it['new_rel'])
            assert os.path.isfile(src), '源不存在，停止: ' + it['rel']
            assert not os.path.exists(dst), '目标已存在，停止: ' + it['new_rel']
            os.rename(src, dst)
        for it in batch:
            dst = os.path.join(BASE, it['new_rel'])
            src = os.path.join(BASE, it['rel'])
            bak = os.path.join(BAK, it['rel'])
            assert os.path.isfile(dst) and not os.path.exists(src), '移动校验失败: ' + it['rel']
            assert os.path.isfile(bak) and md5(dst) == md5(bak), '内容校验失败: ' + it['rel']
        print('第 %d/%d 批完成（%d 份）' % (bi, len(batches), len(batch)))
    removed = []
    for d in sorted(os.listdir(BASE)):
        p = os.path.join(BASE, d)
        if os.path.isdir(p) and re.fullmatch(r'9\.\d+', d):
            assert not os.listdir(p), '目录非空，不删除: ' + d
            os.rmdir(p)
            removed.append(d)
    left = []
    for root, _dirs, fs in os.walk(BASE):
        for f in fs:
            left.append(os.path.relpath(os.path.join(root, f), BASE).replace('\\', '/'))
    assert set(left) == set(i['new_rel'] for i in items), '最终文件集合与计划不一致'
    print('迁移完成：%d 份；已移除空日期目录 %d 个：%s' % (len(left), len(removed), ', '.join(removed)))
    print('目录结构：', {d: len(os.listdir(os.path.join(BASE, d))) for d in FOLDERS})


if __name__ == '__main__':
    items, dup, exists = scan()
    print('文件 %d 份 | 湘西 %d / 长沙 %d | 目标重名 %d 组 | 目标已存在 %d 份'
          % (len(items), sum(1 for i in items if i['folder'] == '湘西族兴'),
             sum(1 for i in items if i['folder'] == '长沙族兴'), len(dup), len(exists)))
    if dup or exists:
        print('存在问题，禁止执行：', dup[:5], exists[:5])
        sys.exit(1)
    if '--apply' in sys.argv:
        saved = json.load(open(PLAN, encoding='utf8'))
        assert len(saved) == len(items) and all(a['rel'] == b['rel'] and a['new_rel'] == b['new_rel']
                                                for a, b in zip(saved, items)), '计划与磁盘不一致，请重新 dry-run'
        apply(saved)
    else:
        json.dump(items, open(PLAN, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        write_report(items, dup, exists)
        print('迁移计划:', PLAN)
        print('对照表:', OUT_XLSX)
