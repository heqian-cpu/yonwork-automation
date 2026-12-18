# -*- coding: utf-8 -*-
"""数量审计聚合 —— 参考实现（提炼自 2026-12-17 服务端独立复核逻辑）。

用法：
  python audit_aggregate.py <sign_detail.json> <local_outcodes.json> [out_report.md]

输入：
  sign_detail.json   pull_sign_detail.js 落盘的服务端签收明细（含 rows）
  local_outcodes.json 本批出库单清单 + 各单明细行基准（见 templates/data 或 12月 _audit12_local_outcodes.json）
                      结构示例：{"XSCK-XZ-...": {"qty": 发货合计数量, "rows": 明细行数, "isReturn": false}, ...}
输出：
  审计报告（四项核对 + 例外清单）

比对口径：
  1. 逐行 qty vs received（|差|<=0.01）
  2. 出库单签收覆盖（退货单例外）
  3. 签收明细行数 vs 出库单明细行数
  4. 签收数量合计 vs 出库单发货合计
  ★按来源出库单号 src 聚合，不按原始行号连续性判断（一单拆多签收单会行号重置）。
"""
import json, sys, os
from collections import defaultdict

TOL = 0.01

def load(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)

def num(x):
    try: return float(x)
    except: return None

def main():
    if len(sys.argv) < 3:
        print(__doc__); sys.exit(1)
    sd = load(sys.argv[1])
    rows = sd.get("rows", sd) if isinstance(sd, dict) else sd
    local = load(sys.argv[2])
    out = sys.argv[3] if len(sys.argv) > 3 else "audit_report.md"

    # 探测字段名（不同导出结构名可能不同）
    def fv(r, *names):
        for n in names:
            if n in r: return r[n]
        return None

    # 按 src 聚合签收明细
    by_src = defaultdict(list)
    for r in rows:
        src = fv(r, 'src', 'sourceBillCode', 'source_code', 'outBillCode')
        if src: by_src[str(src)].append(r)

    # 1) 逐行 qty vs received
    line_bad = []
    for r in rows:
        q = num(fv(r, 'qty', 'num', 'quantity'))
        rc = num(fv(r, 'received', 'signNum', 'receivedQty'))
        if q is not None and rc is not None and abs(q - rc) > TOL:
            line_bad.append((fv(r, 'src'), fv(r, 'billcode', 'code'), q, rc))

    # 2~4) 按出库单比对
    coverage_bad, rowcnt_bad, total_bad = [], [], []
    for code, base in local.items():
        if base.get('isReturn'):        # 退货单不建 QSQR，不算缺失
            continue
        details = by_src.get(code, [])
        if not details:
            coverage_bad.append(code); continue
        # 行数
        base_rows = base.get('rows')
        if base_rows is not None and len(details) != int(base_rows):
            rowcnt_bad.append((code, int(base_rows), len(details)))
        # 合计数量
        base_qty = num(base.get('qty'))
        if base_qty is not None:
            s = sum(num(fv(r, 'received', 'qty', 'num', 'quantity')) or 0 for r in details)
            if abs(s - base_qty) > TOL:
                total_bad.append((code, base_qty, round(s, 3)))

    passed = not (line_bad or coverage_bad or rowcnt_bad or total_bad)
    L = []
    L.append("# 签收单数量审计报告")
    L.append("")
    L.append(f"数据源：服务端签收明细 {len(rows)} 行；比对出库单 {len(local)} 张。")
    L.append("")
    L.append(f"## 结论：{'数量核对通过，未发现漏洞' if passed else '发现数量差异，见下表'}")
    L.append("")
    L.append("| 核对项 | 验收标准 | 结果 |")
    L.append("|---|---|---|")
    L.append(f"| 逐行 qty vs received | 应收=实收(|差|≤0.01) | {len(line_bad)} 条不符 |")
    L.append(f"| 出库单签收覆盖 | 每张需建单都有签收明细(退货例外) | {len(coverage_bad)} 张缺失 |")
    L.append(f"| 签收行数 vs 出库单明细行数 | 行数相等 | {len(rowcnt_bad)} 张不符 |")
    L.append(f"| 签收数量合计 vs 发货合计 | 合计相等 | {len(total_bad)} 张不符 |")
    L.append("")
    if coverage_bad:
        L.append("### 缺失签收明细的出库单（先排除退货单）")
        L += ["- " + c for c in coverage_bad[:50]]; L.append("")
    if rowcnt_bad:
        L.append("### 行数不符 (code, 出库单行数, 签收行数)")
        L += [f"- {c}: {a} vs {b}" for c, a, b in rowcnt_bad[:50]]; L.append("")
    if total_bad:
        L.append("### 合计数量不符 (code, 发货合计, 签收合计)")
        L += [f"- {c}: {a} vs {b}" for c, a, b in total_bad[:50]]; L.append("")
    if line_bad:
        L.append("### 逐行数量不符 (src, 单号, qty, received)")
        L += [f"- {s} / {b}: {q} vs {rc}" for s, b, q, rc in line_bad[:50]]; L.append("")
    L.append("## 说明")
    L.append("- 按来源出库单号(src)聚合，不按原始行号连续性判断（一单拆多签收单行号会重置）。")
    L.append("- 补做历史回单签收日期填原始发货日，取数区间须覆盖原始发货月份。")
    L.append("- 退货单(XSTH,数量为负)不建QSQR，不计入覆盖核对。")

    with open(out, "w", encoding="utf-8") as fp:
        fp.write("\n".join(L))
    print(f"审计完成：{'通过' if passed else '有差异'}，报告 -> {out}")

if __name__ == "__main__":
    main()
