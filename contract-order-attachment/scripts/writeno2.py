# -*- coding: utf-8 -*-
"""指定清单写合同编号（用于多候选/改名后的定向补号）"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import writeno  # noqa: E402
from writeno import write_pdf  # noqa: E402

import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE + '/'

# 文件改名后 list4.json 的旧 key 失效，这里补齐
for old, new in [('9.16/DG20250916伟祥.pdf', '湘西族兴/XS20260916伟祥.pdf'),
                 ('9.29/DG20250929爱玛.pdf', '长沙族兴/CZ20260929爱玛.pdf')]:
    if old in writeno.rows and new not in writeno.rows:
        rec = dict(writeno.rows[old])
        rec['rel'] = new
        rec['p'] = os.path.join(BASE, new.replace('/', os.sep))
        writeno.rows[new] = rec

JOBS = [
    ('湘西族兴/XS20260916伟祥.pdf', 'XZ-XS-20260916-0013'),
    ('长沙族兴/CZ20260929爱玛.pdf', 'CZ-XS-20260929-0037'),
    ('湘西族兴/XS20260924源亚德-0011.pdf', 'XZ-XS-20260924-0011'),
    ('湘西族兴/XS20260924源亚德-0019.pdf', 'XZ-XS-20260924-0019'),
    ('湘西族兴/XS20260924源亚德-0021.pdf', 'XZ-XS-20260924-0021'),
]

if __name__ == '__main__':
    dry = '--dry' in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith('--')]
    jobs = [j for j in JOBS if not only or any(o in j[0] for o in only)]
    for rel, no in jobs:
        try:
            info = write_pdf(rel, no, dry=dry)
            print('%-7s %-42s %s %s' % (info['mode'], rel[:40], no, info.get('pos')))
        except Exception as e:
            print('ERR', rel, e)
