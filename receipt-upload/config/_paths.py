# -*- coding: utf-8 -*-
"""统一路径解析：读 config/run_config.json，派生回单上传技能当月所有路径。
其他脚本一律 import _paths as P，用 P.XXX，不要在脚本里写死路径/日期。
运行 `python config/_paths.py` 打印当月派生结果做核对。
"""
import json, os, calendar
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))            # .../receipt-upload/config
BASE = os.path.dirname(HERE)                                   # .../receipt-upload
CFG = os.path.join(HERE, "run_config.json")

with open(CFG, "r", encoding="utf-8") as f:
    C = json.load(f)

YEAR = int(C["year"])
MONTH = int(C["month"])
WORKSPACE = C["workspace"].rstrip("/")
RECEIPT_ROOT = C["receipt_root"].rstrip("/")
SIGNER_TABLE = C.get("signer_table", "")
BATCH_SIZE = int(C.get("batch_size", 6))
AUDIT_D1 = C["audit_date_start"]
AUDIT_D2 = C["audit_date_end"]
SERVICE_CODE = C.get("service_code", "st_salesout")
SIGN_BILL = C.get("sign_bill", "usp_signconfirmation")

# 月份字符串
YM = f"{YEAR}{MONTH:02d}"                    # 202612
YM_DASH = f"{YEAR}-{MONTH:02d}"              # 2026-12
LAST_DAY = calendar.monthrange(YEAR, MONTH)[1]
MONTH_D1 = f"{YEAR}-{MONTH:02d}-01"
MONTH_D2 = f"{YEAR}-{MONTH:02d}-{LAST_DAY:02d}"

# 输出目录（工作区内）
OUT = os.path.join(WORKSPACE, "output", f"回单上传_{YM}")
AUDIT_DIR = os.path.join(WORKSPACE, "output", f"回单数量审计_{YM}")

# 关键产物文件名（派生）
CHECK_LIST = f"回单_单据编号核对清单_{YM}.csv"        # 准入分类清单
RESULT_LEDGER = f"回单上传最终结果台账_{YM}.csv"       # 最终结果台账
NEED_CODE_LIST = f"待补编号清单_{YM}.csv"              # 无系统编号，不上传
NEED_STAMP_LIST = f"待补章或签名清单_{YM}.csv"         # 日期有但章/签名都无（非退货）
NEED_DATE_LIST = f"待补签收日期清单_{YM}.csv"          # 缺日期，不上传
MISMATCH_LIST = f"待核实清单_{YM}.csv"                 # 编号/客户/数量对不上
AUDIT_REPORT = f"签收单数量审计报告_{YM}.md"

def p(*parts):
    return os.path.join(OUT, *parts)

def print_paths():
    print("=== 回单上传技能 当月派生路径 ===")
    print(f"年月         : {YEAR} 年 {MONTH} 月  (YM={YM}, {YM_DASH})")
    print(f"工作区       : {WORKSPACE}")
    print(f"回单文件夹   : {RECEIPT_ROOT}")
    print(f"签收人表     : {SIGNER_TABLE or '(未配置)'}")
    print(f"批次上限     : {BATCH_SIZE}")
    print(f"当月区间     : {MONTH_D1} ~ {MONTH_D2}")
    print(f"审计取数区间 : {AUDIT_D1} ~ {AUDIT_D2}")
    print(f"输出目录     : {OUT}")
    print(f"审计目录     : {AUDIT_DIR}")
    print("--- 产物文件名 ---")
    for k in ("CHECK_LIST","RESULT_LEDGER","NEED_CODE_LIST","NEED_STAMP_LIST",
              "NEED_DATE_LIST","MISMATCH_LIST","AUDIT_REPORT"):
        print(f"{k:16}: {globals()[k]}")
    print("--- 用友常量 ---")
    print(f"serviceCode  : {SERVICE_CODE}")
    print(f"签收单 bill  : {SIGN_BILL}")
    ok = os.path.isdir(RECEIPT_ROOT)
    print(f"\n回单文件夹存在: {'是' if ok else '否  <-- 请先确认路径'}")

if __name__ == "__main__":
    print_paths()
