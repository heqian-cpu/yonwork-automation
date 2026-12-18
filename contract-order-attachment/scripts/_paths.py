# -*- coding: utf-8 -*-
"""统一路径解析：所有脚本的 BASE / ROOT / 产物路径都从这里派生。

换月只改 config/run_config.json，本文件无需改动。
脚本内不再硬编码月份和绝对路径；WORK 仍取脚本自身目录（章图、seal 引擎、json 相邻）。
"""
import os
import json

WORK = os.path.dirname(os.path.abspath(__file__))                    # .../scripts
SKILL_DIR = os.path.dirname(WORK)                                     # .../contract-order-attachment
CFG_PATH = os.path.join(SKILL_DIR, 'config', 'run_config.json')
CFG = json.load(open(CFG_PATH, encoding='utf8'))

YEAR = int(CFG['year'])
MONTH = int(CFG['month'])
Y = str(YEAR)
M = str(MONTH)
MM = f'{MONTH:02d}'
YM = f'{YEAR}{MM}'                                    # 202609
CN_YM = f'{YEAR}年{MONTH}月'                          # 2026年9月
CN_M = f'{MONTH}月'                                   # 9月

SRC_ROOT = CFG['source_root'].rstrip('/')
WORKSPACE = CFG['workspace'].rstrip('/')
SEAL_LIB = CFG.get('seal_library_root', '').rstrip('/')
WPS_EXE = CFG.get('wps_convert_exe', '')

# 源合同目录（含主体子目录）
BASE = f'{SRC_ROOT}/{CN_YM}销售合同'                   # 对应旧脚本的 BASE
BASE_XS = f'{BASE}/湘西族兴'                           # img_export9 的 BASE
IMG_OUT_XS = f'{SRC_ROOT}/{CN_YM}销售合同_图片版/湘西族兴'   # 旧 img_export9 的 OUT

# 工作区产物目录
ROOT = WORKSPACE
OUTPUT = os.path.join(WORKSPACE, 'output')
BACKUP = os.path.join(WORKSPACE, 'backup')

# 常用产物文件名（集中命名，避免各脚本各写一份月份）
FN = {
    'audit':          f'{CN_YM}合同盖章核查表_最终版.xlsx',
    'audit_renamed':  f'{CN_YM}合同盖章核查表_重命名后.xlsx',
    'audit_final':    f'{CN_YM}合同盖章核查表_最终版.xlsx',
    'rename_xlsx':    f'{CN_M}合同重命名对照表_待确认.xlsx',
    'classify_xlsx':  f'{CN_M}合同分类保存对照表_待确认.xlsx',
    'img_xlsx':       f'{CN_M}湘西族兴_图片转换清单.xlsx',
    'bak_classify':   f'{CN_M}分类保存前',
    'bak_imgstamp':   f'{CN_M}图片单据_盖章前快照',
    'bak_rename':     f'{CN_M}重命名前',
    'bak_original':   f'{CN_M}合同_原始备份',
}

# 章图资源（收拢后随脚本走）
SEAL_ZY_XZ = os.path.join(WORK, 'seal_zy_xz.png')
SEAL_ZY_CZ = os.path.join(WORK, 'seal_zy_cz.png')
SEAL_ZY_XZ_ROT = os.path.join(WORK, 'seal_zy_xz_rot.png')
SEAL_ENGINE_DIR = os.path.join(WORK, 'seal')           # seal_ocr.py 的 sys.path
DOC_PHOTO = os.path.join(WORK, 'doc_photo')


def out(name):
    return os.path.join(OUTPUT, name)


def bak(name):
    return os.path.join(BACKUP, name)


if __name__ == '__main__':
    for k in ('YEAR', 'MONTH', 'BASE', 'BASE_XS', 'IMG_OUT_XS', 'ROOT',
              'OUTPUT', 'BACKUP', 'SEAL_LIB'):
        print(f'{k} = {globals()[k]}')
