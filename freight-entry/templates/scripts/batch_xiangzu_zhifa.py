#!/usr/bin/env python3
# 湘族直发12月运费批量驱动：百世/瑞华/安能 oriSum 口径
import json, subprocess, os, time

BASE = r'C:/Users/Administrator/WorkBuddy/2026-10-31-11-58-02/wbrc'
PW = r'C:/Users/Administrator/.workbuddy/skills/playwright-browser-use/pw-browser.js'
NODE = r'C:/Users/Administrator/.workbuddy/binaries/node/versions/22.23.4-6/node.exe'
BATCH = r'D:/workbuddyAI/湘族直发_20261215'
TMP = BATCH + '/tmp'
ATT = BATCH + '/附件改名'
PROG = TMP + '/progress_xy.json'
LIMIT = int(os.environ.get('XY_LIMIT', '0'))

plan = json.load(open(BATCH + '/plan_xy.json', encoding='utf8'))
match = json.load(open(BATCH + '/match_xy.json', encoding='utf8'))
prog = json.load(open(PROG, encoding='utf8')) if os.path.exists(PROG) else {}

ENV = {**os.environ, 'NODE_PATH': r'C:/Users/Administrator/.workbuddy/skills/playwright-browser-use/node_modules'}

def run_tpl(tpl, **subs):
    args = [NODE, BASE + '/run_tpl.js', tpl] + [f'{k}={v}' for k, v in subs.items()]
    p = subprocess.run(args, capture_output=True, text=True, timeout=300, env=ENV)
    out = p.stdout.strip()
    if not out:
        raise RuntimeError('EMPTY_OUT ' + p.stderr[-300:])
    d = json.loads(out)
    if not d.get('ok'):
        raise RuntimeError('CLI_FAIL ' + json.dumps(d, ensure_ascii=False)[:400])
    if d.get('result') in (None, 'undefined'):
        raise RuntimeError('UNDEFINED_RESULT')
    return json.loads(d['result'])

def save():
    json.dump(prog, open(PROG, 'w', encoding='utf8'), ensure_ascii=False, indent=1)

def probe_ready():
    try:
        p = subprocess.run([NODE, PW, 'run-code',
            "const f=page.frames().find(x=>x.url().includes('c1.yonyoucloud'));return JSON.stringify({has:!!f});"],
            capture_output=True, text=True, timeout=60)
        d = json.loads(p.stdout or '{}')
        r = json.loads(d.get('result') or '{}')
        if r.get('has'): return True
    except Exception:
        pass
    print('  PROBE: page 失效, ABORT')
    return False

def recover():
    try:
        run_tpl(TMP + '/recover_tpl.js')
    except Exception as e:
        print('  RECOVER_FAIL', str(e)[:120])

items = [x for x in plan if x.get('so') and not x.get('existing')]
print(f'START xy: 待录 {len(items)}, 已完成 {sum(1 for v in prog.values() if v.get("status")=="done")}')
processed = 0
fail_streak = 0
for x in items:
    wb = x['waybill']
    if prog.get(wb, {}).get('status') == 'done':
        print('SKIP done', wb); continue
    if LIMIT and processed >= LIMIT: break
    processed += 1
    so = x['so']; qty = str(x['qty']); fee = f"{x['amount']:.2f}"
    date = x['date']; sup = x['supplier']; tax = str(x['tax'])
    img = ATT + '/' + x['attach']
    if not os.path.exists(img.replace('D:/', 'D:\\').replace('/', '\\')):
        # run_tpl 内部用正斜杠路径，这里仅做存在性检查
        pass
    print(f'START {wb} {so} Q={qty} 含税={fee} TAX={tax} SUP={sup}')
    if not probe_ready():
        prog[wb] = {'status': 'PAGE_NOT_READY', 'voucher': so}; save()
        print('  ABORT 页面不可用'); break
    try:
        o = None
        for t in range(2):
            try:
                o = run_tpl(TMP + '/back_to_so_search_jg.js', __V__=so)
                if o.get('r', {}).get('hasTarget'): break
            except RuntimeError as e:
                print('  search retry', t, str(e)[:120]); time.sleep(4)
        if not (o and o.get('r', {}).get('hasTarget')):
            raise RuntimeError('SEARCH_FAIL')
        o2 = run_tpl(BASE + '/push_tpl.js', __V__=so)
        if not o2.get('pushOk'):
            if o2.get('st', {}).get('isFeeList'):
                prog[wb] = {'status': 'SKIP_EXISTING', 'voucher': so}; save(); print('  SKIP existing'); continue
            raise RuntimeError('PUSH_FAIL ' + json.dumps(o2.get('st'), ensure_ascii=False)[:200])
        # 表头 + 费用项目/物料
        o3 = run_tpl(BASE + '/fa_tpl.js', __W__=wb, __D__=date)
        if not o3.get('head') or o3['head'].get('memo') != wb:
            raise RuntimeError('HEAD_FAIL ' + json.dumps(o3, ensure_ascii=False)[:250])
        # 供应商（我的收藏）
        o4 = run_tpl(BASE + '/pick_sup_fav3.js', __SUP__=sup)
        if (o4.get('state') or {}).get('supplier') != sup:
            raise RuntimeError('SUP_FAIL ' + json.dumps(o4, ensure_ascii=False)[:300])
        # 税率（我的收藏）
        o5 = run_tpl(BASE + '/pick_tax_fav.js', __TAX__=tax)
        if not any(str(l).startswith('match=1') for l in o5.get('log', [])):
            raise RuntimeError('TAX_FAIL ' + json.dumps(o5, ensure_ascii=False)[:300])
        # 数量 + 含税金额 oriSum
        o6 = run_tpl(BASE + '/set_qty_orisum.js', __Q__=qty, __FEE__=fee)
        st = o6.get('st') or {}
        if str(st.get('oriSum')) != fee and str(st.get('oriSum')) != f'{float(fee):.2f}':
            raise RuntimeError('QTY_FEE_FAIL ' + json.dumps(o6, ensure_ascii=False)[:300])
        # 附件
        names = []
        for t in range(3):
            o7 = run_tpl(BASE + '/attach_tpl.js', __IMG__=img)
            names = (o7.get('post') or {}).get('names') or []
            if x['attach'] in names: break
            time.sleep(2)
        if x['attach'] not in names:
            raise RuntimeError('ATTACH_FAIL ' + json.dumps(names, ensure_ascii=False)[:250])
        # 保存 + 按数量分摊
        o8 = run_tpl(TMP + '/save_min_jg.js', __W__=wb)
        if not o8.get('ok') or not o8.get('code'):
            raise RuntimeError('SAVE_FAIL ' + json.dumps(o8, ensure_ascii=False)[:400])
        prog[wb] = {'status': 'done', 'code': o8.get('code'), 'voucher': so,
                    'date': date, 'qty': qty, 'oriSum': fee, 'tax': tax, 'supplier': sup,
                    'attach': x['attach'], 'divState': o8.get('divState') or {},
                    'log': o8.get('log', [])}
        save()
        print(f'  OK {wb} -> {o8["code"]}')
        fail_streak = 0
    except Exception as e:
        prog[wb] = {'status': 'FAILED', 'err': str(e)[:600], 'voucher': so, 'oriSum': fee}
        save()
        print('  FAILED', wb, str(e)[:300])
        fail_streak += 1
        recover()
        if fail_streak >= 3:
            print('BATCH_STOP 3连败'); break
print('BATCH_END done=%d failed=%d' % (
    sum(1 for v in prog.values() if v.get('status') == 'done'),
    sum(1 for v in prog.values() if v.get('status') == 'FAILED')))
