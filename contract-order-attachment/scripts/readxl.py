"""直接解析 xlsx（绕过 openpyxl 样式报错）。返回 list[list[str]]。"""
import zipfile, re, xml.etree.ElementTree as ET

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'

def col_idx(ref):
    m = re.match(r'([A-Z]+)', ref)
    if not m: return 0
    s = m.group(1); n = 0
    for ch in s: n = n * 26 + (ord(ch) - 64)
    return n - 1

def read(path, sheet_index=0):
    z = zipfile.ZipFile(path)
    # shared strings
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        root = ET.fromstring(z.read('xl/sharedStrings.xml'))
        for si in root.findall(NS + 'si'):
            ss.append(''.join(t.text or '' for t in si.iter(NS + 't')))
    names = sorted([n for n in z.namelist() if n.startswith('xl/worksheets/sheet')])
    data = z.read(names[sheet_index])
    root = ET.fromstring(data)
    rows = []
    for row in root.iter(NS + 'row'):
        cells = {}
        for c in row.findall(NS + 'c'):
            ref = c.get('r') or ''
            t = c.get('t')
            v = c.find(NS + 'v')
            isel = c.find(NS + 'is')
            if t == 's' and v is not None:
                val = ss[int(v.text)]
            elif t == 'inlineStr' and isel is not None:
                val = ''.join(x.text or '' for x in isel.iter(NS + 't'))
            elif v is not None:
                val = v.text or ''
            else:
                val = ''
            cells[col_idx(ref)] = val
        if cells:
            n = max(cells) + 1
            rows.append([cells.get(i, '') for i in range(n)])
        else:
            rows.append([])
    return rows

if __name__ == '__main__':
    import sys
    rows = read(sys.argv[1])
    print('rows', len(rows), 'cols', max(len(r) for r in rows))
    for r in rows[:4]:
        print([x[:18] for x in r[:32]])
