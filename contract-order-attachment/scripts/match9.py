"""把 235 份 9 月合同与用友合同池匹配，产出编号补写方案。"""
import os, re, json, datetime, collections

WORK = os.path.dirname(__file__)
import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
BASE = P.BASE
pool = json.load(open(os.path.join(WORK, 'pool9.json'), encoding='utf8'))
rows = json.load(open(os.path.join(WORK, 'list4.json'), encoding='utf8'))
ocr = json.load(open(os.path.join(WORK, 'img_ocr.json'), encoding='utf8'))

ORG_X = '湘西族兴科技有限公司'
ORG_C = '长沙族兴新材料股份有限公司'
BYKEY = collections.defaultdict(list)
for p in pool:
    BYKEY[(p['org'], p['cust'], p['date'])].append(p)
CUSTS = {p['org']: sorted({q['cust'] for q in pool if q['org'] == p['org']}) for p in pool}


def norm(s):
    return re.sub(r'[（）()\s·]', '', s or '')


def find_cust(name, org):
    if not name:
        return None
    n = norm(name)
    cands = CUSTS[org]
    for c in cands:
        if norm(c) == n:
            return c
    # 去掉"市/省"等再比
    def core(x):
        x = re.sub(r'(股份)?有限公司$', '', x)
        for p in ['佛山市', '东莞市', '深圳市', '广州市', '中山市', '江门市', '惠州市', '肇庆市', '清远市',
                  '温州市', '苏州市', '无锡市', '杭州市', '宁波市', '厦门市', '合肥市', '南昌市', '赣州市',
                  '济南市', '郑州市', '洛阳市', '武汉市', '长沙市', '成都市', '昆明市', '上海市', '天津市',
                  '北京市', '重庆市', '江苏省', '浙江省', '广东省', '山东省', '河南省', '河北省', '湖北省',
                  '湖南省', '四川省', '江西省', '福建省', '安徽省', '云南省', '山西省', '辽宁省']:
            if x.startswith(p):
                x = x[len(p):]
                break
        return x
    cn = core(n)
    for c in cands:
        if core(norm(c)) == cn:
            return c
    if len(cn) >= 2:
        for c in cands:
            if norm(c).startswith(cn) or core(norm(c)).startswith(cn):
                return c
        for c in cands:
            if cn in norm(c):
                return c
    return None


def parse_name(rel):
    b = os.path.splitext(os.path.basename(rel))[0]
    m = re.search(r'(\d{8})', b)
    d = m.group(1) if m else None
    rest = b
    if m:
        rest = b.replace(m.group(0), '')
    rest = re.sub(r'^[DG\s\-_]*', '', rest)
    rest = re.sub(r'(销售合同|合同|采购|订购单|订单)', '', rest)
    rest = re.sub(r'(XS?CK-?XZ-?\d*|XSCK.*$)', '', rest)
    rest = re.sub(r'(ZP[A-Z]?\d+[A-Z]?)$', '', rest)
    rest = re.sub(r'^\d{5,}', '', rest)
    rest = re.sub(r'[（(]\s*\d+\s*[)）]', '', rest)
    rest = re.sub(r'[-_\s]*\d{3,}$', '', rest)
    rest = re.sub(r'\s+', ' ', rest)
    return d, rest.strip(' -_')


def body_has_cs(r):
    if r.get('org') == '长沙':
        return True
    body = ''
    if r['ext'] in ('.jpg', '.png'):
        body = ocr.get(r['rel'], {}).get('text', '')
    return '长沙族兴' in body


def guess_cust_from_text(txt, org):
    """从正文里找出命中的池客户全称，取最长的。"""
    n = norm(txt)
    best = None
    for c in CUSTS[org]:
        if norm(c) in n:
            if best is None or len(c) > len(best):
                best = c
    return best


def main():
    out = []
    for r in rows:
        rec = {'rel': r['rel'], 'ext': r['ext'], 'no_file': r.get('no2')}
        d, short = parse_name(r['rel'])
        rec['date8'] = d
        rec['short'] = short
        # 组织判定
        org = ORG_X
        if r.get('org') == '长沙' or body_has_cs(r):
            org = ORG_C
        # 正文全文（PDF 已在 list4 里存过 cust 字段；图片用 OCR）
        body = ''
        if r['ext'] in ('.jpg', '.png'):
            body = ocr.get(r['rel'], {}).get('text', '')
        rec['org'] = '长沙' if org == ORG_C else '湘西'
        cust = find_cust(r.get('cust'), org) or guess_cust_from_text(body, org) or find_cust(short, org)
        if not cust:
            o2 = ORG_C if org == ORG_X else ORG_X
            cust = find_cust(r.get('cust'), o2) or guess_cust_from_text(body, o2) or find_cust(short, o2)
            if cust:
                org = o2
                rec['org'] = '长沙' if org == ORG_C else '湘西'
        rec['cust'] = cust
        hits = BYKEY.get((org, cust, d), []) if cust else []
        rec['hits'] = [h['no'] for h in hits]
        rec['sales'] = hits[0]['sales'] if hits else None
        out.append(rec)
    json.dump(out, open(os.path.join(WORK, 'plan9.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    st = collections.Counter()
    for r in out:
        if r['no_file']:
            st['已编号'] += 1
        elif len(r['hits']) == 1:
            st['唯一命中'] += 1
        elif len(r['hits']) > 1:
            st['多候选'] += 1
        elif r['cust']:
            st['客户对但日期无'] += 1
        else:
            st['客户未识别'] += 1
    print(st)
    for k in ['多候选', '客户对但日期无', '客户未识别']:
        sub = [r for r in out if (k == '多候选' and len(r['hits']) > 1) or
               (k == '客户对但日期无' and r['cust'] and not r['hits'] and not r['no_file']) or
               (k == '客户未识别' and not r['cust'] and not r['no_file'])]
        print('---', k, len(sub))
        for r in sub:
            print(f"   {r['rel'][:40]:42s} d={r['date8']} org={r['org']} cust={r['cust']} hits={r['hits']}")


if __name__ == '__main__':
    main()
