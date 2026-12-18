#!/usr/bin/env python3
# 韵达费用单批量驱动 v3（python+run_tpl 通道，德邦 db4 验证版改造）
# 口径：税率3 无税 oriMoney 供应商韵吉达 附件 运单号.png
import json, subprocess, sys, os, re, time

BASE = r'C:/Users/Administrator/WorkBuddy/2026-10-31-11-58-02/wbrc'
PW = r'C:/Users/Administrator/.workbuddy/skills/playwright-browser-use/pw-browser.js'
NODE = r'C:/Users/Administrator/.workbuddy/binaries/node/versions/22.23.4-6/node.exe'
TMP = r'D:/workbuddyAI/韵达卡行_20261214/tmp'
ATT = r'D:/workbuddyAI/韵达卡行_20261214/附件改名'
PROG = TMP + '/progress_yd3.json'
LIMIT = int(os.environ.get('YD_LIMIT', '0'))

plan = json.load(open(r'D:/workbuddyAI/韵达卡行_20261214/plan_yd.json', encoding='utf8'))
mapdb = json.load(open(r'D:/workbuddyAI/韵达卡行_20261214/match_yd2.json', encoding='utf8'))
prog = {}
if os.path.exists(PROG):
    prog = json.load(open(PROG, encoding='utf8'))

def run_tpl(tpl, **subs):
    args = [NODE, BASE + '/run_tpl.js', tpl] + [f'{k}={v}' for k, v in subs.items()]
    p = subprocess.run(args, capture_output=True, text=True, timeout=300,
                       env={**os.environ, 'NODE_PATH': r'C:/Users/Administrator/.workbuddy/skills/playwright-browser-use/node_modules'})
    out = p.stdout.strip()
    if not out:
        raise RuntimeError('EMPTY_OUT stderr=' + p.stderr[-300:])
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
            "const f=page.frames().find(x=>x.url().includes('c1.yonyoucloud'));return JSON.stringify({has:!!f,url:page.url().slice(0,50)});"],
            capture_output=True, text=True, timeout=60)
        d = json.loads(p.stdout)
        r = json.loads(d.get('result') or '{}')
        if r.get('has'): return True
    except Exception:
        pass
    print('  PROBE: page 失效, 重开门户...')
    try:
        subprocess.run([NODE, PW, 'open', 'https://www.yonyoucloud.com/'], capture_output=True, timeout=120)
    except Exception: pass
    time.sleep(10)
    try:
        p = subprocess.run([NODE, PW, 'run-code',
            "const f=page.frames().find(x=>x.url().includes('c1.yonyoucloud'));if(!f)return JSON.stringify({has:false});const ok=await f.evaluate(()=>{const els=[...document.querySelectorAll('span,div,a')].filter(e=>(e.innerText||'').trim()==='销售出库'&&e.children.length===0);if(els.length){els[0].click();return true;}return false;});return JSON.stringify({has:true,clicked:ok});"],
            capture_output=True, text=True, timeout=90)
        time.sleep(10)
        d = json.loads(p.stdout or '{}')
        r = json.loads(d.get('result') or '{}')
        if r.get('clicked'): return True
        print('  PROBE: 重开后未找到销售出库入口')
    except Exception as e:
        print('  PROBE_FAIL', str(e)[:100])
    return False

def recover():
    try:
        run_tpl(TMP + '/recover_tpl.js')
    except Exception as e:
        print('  RECOVER_FAIL', str(e)[:120])

fail_streak = 0
items = [x for x in plan if x.get('status') == 1 and x.get('verifystate') == 2]
print(f'START yd3: 待录 {len(items)}, 已完成 {sum(1 for v in prog.values() if v.get("status")=="done")}')
processed = 0
for x in items:
    wb = x['waybill']
    if prog.get(wb, {}).get('status') == 'done':
        print('SKIP done', wb); continue
    so = mapdb.get(wb)
    if not so:
        prog[wb] = {'status': 'DEFER_NO_SO'}; save(); continue
    if LIMIT and processed >= LIMIT: break
    processed += 1
    fee = f"{x['fee']:.2f}"          # 无税 oriMoney
    qty = str(x['qty'])
    date = x['date']
    img = ATT + '/' + wb[-4:] + '.png'
    carrier = x.get('carrier','韵达')
    fill_js = TMP + '/fill_all_kx.js' if carrier == '卡行' else TMP + '/fill_all_yd.js'
    supplier = '深圳市卡行天下精准物流有限公司' if carrier == '卡行' else '深圳市韵吉达供应链有限公司'
    is_neg = x['fee'] < 0
    print(f'START {wb} {so} Q={qty} 无税={fee}{" [红字]" if is_neg else ""}')
    if not probe_ready():
        prog[wb] = {'status': 'PAGE_NOT_READY', 'voucher': so, 'fee': fee}
        save(); print('  ABORT 页面不可用，停止本批（可重跑，已完成的会跳过）'); break
    try:
        o = None
        for t in range(2):
            try:
                o = run_tpl(BASE + '/back_to_so_and_search.js', __V__=so)
                if o.get('ok') and o.get('r', {}).get('hasTarget'): break
            except RuntimeError as e:
                print('  search retry', t, str(e)[:120]); time.sleep(4)
        if not (o and o.get('ok') and o.get('r', {}).get('hasTarget')):
            raise RuntimeError('SEARCH_FAIL')
        o2 = run_tpl(BASE + '/push_tpl.js', __V__=so)
        if not o2.get('ok'): raise RuntimeError('PUSH_FAIL ' + json.dumps(o2, ensure_ascii=False)[:200])
        st = o2.get('st') or {}
        if not st.get('hasFeeForm') or st.get('isFeeList'):
            prog[wb] = {'status': 'SKIP_EXISTING', 'voucher': so, 'fee': fee}
            save(); print('  SKIP existing'); continue
        if o2.get('Q') and abs(float(o2['Q']) - float(qty)) > 0.001:
            print(f'  WARN pushQ={o2["Q"]} planQ={qty} 用plan值')
        last_err = None
        done35 = False
        for attempt in range(3):
            try:
                o3 = run_tpl(fill_js)
                if not o3.get('ok'):
                    raise RuntimeError('FILL_FAIL ' + json.dumps(o3.get('log', o3), ensure_ascii=False)[:300])
                o4 = run_tpl(BASE + '/pick_tax_fav.js', __TAX__='3')
                if not any(str(l).startswith('match=1') for l in o4.get('log', [])):
                    raise RuntimeError('TAX_PICK_FAIL ' + json.dumps(o4, ensure_ascii=False)[:250])
                o4b = run_tpl(BASE + '/submit_tax_check.js')
                if str((o4b.get('cells') or {}).get('taxRate')) != '3':
                    raise RuntimeError('TAX_SUBMIT_FAIL ' + json.dumps(o4b.get('cells'), ensure_ascii=False)[:200])
                o5 = run_tpl(BASE + '/set_qty_ori.js', __Q__=qty, __FEE__=fee)
                if not o5.get('ok'):
                    raise RuntimeError('QTYFEE_FAIL ' + json.dumps(o5.get('log', o5), ensure_ascii=False)[:300])
                done35 = True
                break
            except RuntimeError as e:
                last_err = e
                print(f'  fill attempt#{attempt+1} fail: {str(e)[:150]}')
                time.sleep(3)
        if not done35:
            raise last_err
        o6 = run_tpl(BASE + '/fa_tpl.js', __W__=wb, __D__=date)
        if not o6.get('head') or o6['head'].get('memo') != wb:
            raise RuntimeError('HEAD_FAIL ' + json.dumps(o6, ensure_ascii=False)[:200])
        names = []
        for t in range(3):
            o7 = run_tpl(BASE + '/attach_tpl.js', __IMG__=img)
            names = (o7.get('post') or {}).get('names') or []
            if wb[-4:] + '.png' in names: break
            time.sleep(2)
        if wb[-4:] + '.png' not in names:
            raise RuntimeError('ATTACH_FAIL ' + json.dumps(names, ensure_ascii=False)[:200])
        o8 = run_tpl(TMP + '/save_min_yd.js', __W__=wb)
        if not o8.get('ok') or not o8.get('code'):
            raise RuntimeError('SAVE_FAIL ' + json.dumps(o8, ensure_ascii=False)[:400])
        prog[wb] = {'status': 'done', 'code': o8.get('code'), 'voucher': so, 'date': date,
                    'qty': qty, 'fee': fee, 'tax': '3', 'supplier': supplier, 'carrier': carrier,
                    'attach': wb[-4:] + '.png',
                    'divide': next((l for l in o8.get('log', []) if str(l).startswith('divide=')), ''),
                    'divOk': (o8.get('divState') or {}).get('hasModifier') and (o8.get('divState') or {}).get('hasBear')}
        save()
        print(f'  OK {wb} -> {o8["code"]}')
        fail_streak = 0
    except Exception as e:
        prog[wb] = {'status': 'FAILED', 'err': str(e)[:600], 'voucher': so, 'fee': fee}
        save()
        print('  FAILED', wb, str(e)[:300])
        fail_streak += 1
        recover()
        if fail_streak >= 3:
            print('BATCH_STOP 3连败'); break
print('BATCH_END done=%d failed=%d' % (
    sum(1 for v in prog.values() if v.get('status') == 'done'),
    sum(1 for v in prog.values() if v.get('status') == 'FAILED')))
