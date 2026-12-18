#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一路径解析：读 run_config.json，派生当月所有路径。
用法：python config/_paths.py 打印当月派生路径做核对。
知识型技能：本模块供参考脚本 import，换月只改 run_config.json。
"""
import json, os

_HERE = os.path.dirname(os.path.abspath(__file__))
_SKILL = os.path.dirname(_HERE)
CFG = json.load(open(os.path.join(_HERE, 'run_config.json'), encoding='utf8'))

YEAR = CFG['year']
MONTH = CFG['month']
YM = f'{YEAR}{MONTH:02d}'
WORKSPACE = CFG['workspace']
TICKET_ROOT = CFG['ticket_root']
TEMPLATES = os.path.join(_SKILL, 'templates')
SCRIPTS = os.path.join(TEMPLATES, 'scripts')
DATA = os.path.join(TEMPLATES, 'data')
OUTPUT = os.path.join(WORKSPACE, 'output')
ATTACH = os.path.join(WORKSPACE, '附件改名')

FN = {
    'manifest': 'manifest.json',
    'match': 'match.json',
    'plan': f'plan_{MONTH}.json',
    'qty_map': 'qty_map.json',
    'result': f'费用单录入结果_{YM}.csv',
    'bill_list': '账单清单.tsv',
}

def ensure_dirs():
    for d in (WORKSPACE, OUTPUT, ATTACH):
        os.makedirs(d, exist_ok=True)

if __name__ == '__main__':
    print(f'年/月        : {YEAR} / {MONTH}')
    print(f'票据根目录   : {TICKET_ROOT}')
    print(f'工作区       : {WORKSPACE}')
    print(f'输出目录     : {OUTPUT}')
    print(f'附件改名目录 : {ATTACH}')
    print(f'模板脚本     : {SCRIPTS}')
    print(f'数据样例     : {DATA}')
    print('---- 当月产物文件名 ----')
    for k, v in FN.items():
        print(f'{k:12}: {v}')
    print('---- 供应商映射 ----')
    for k, v in CFG['carrier_supplier'].items():
        print(f'{k:8} -> {v}')
