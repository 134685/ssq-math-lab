# -*- coding: utf-8 -*-
"""增量更新双色球数据并重新打包单文件看板。

特点：
  * 从中国福彩网抓取最新开奖（接口通常一次返回全部历史）；
  * 以本地完整历史为底，按期号合并；抓取结果缺失旧期时也不会丢历史；
  * 合并后再次校验（期号唯一、红/蓝球范围、日期格式）；
  * 自动调用 scripts/build_single.py 重新生成单文件 HTML。

用法：
  python scripts/update_data.py
"""
import json
import subprocess
import sys
from pathlib import Path

from fetch_ssq import DATA_DIR, ROOT, fetch_rows, write_history


def load_existing():
    path = DATA_DIR / "ssq_history.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data.get("draws", [])
    except Exception as exc:
        print(f"读取本地历史失败：{exc}")
        sys.exit(1)


def main():
    print("[1/3] 读取本地完整历史…")
    existing = load_existing()
    print(f"      本地已有 {len(existing)} 期")

    print("[2/3] 抓取最新开奖（官方接口优先，备用源兜底）…")
    source, fetched = fetch_rows()
    print(f"      数据源：{source}，抓取到 {len(fetched)} 期")

    merged = {r["code"]: r for r in existing}
    new_codes = []
    for r in fetched:
        if r["code"] not in merged:
            new_codes.append(r["code"])
            merged[r["code"]] = r
        elif source == "cwl.gov.cn":
            # 官方接口字段完整，可覆盖旧记录；500 网备用源字段较少，只补新期、不覆盖旧期
            merged[r["code"]] = r
    rows = sorted(merged.values(), key=lambda r: r["code"])
    existing_rows = sorted(existing, key=lambda r: r["code"])

    if new_codes:
        print(f"      新增 {len(new_codes)} 期：{', '.join(new_codes)}")
    elif rows == existing_rows:
        print("      没有新增期号，本地数据已是最新，无需重新打包")
        return
    else:
        print("      没有新增期号，但已有期号的数据有修订")

    write_history(rows)

    print("[3/3] 重新打包单文件看板…")
    build_script = ROOT / "scripts" / "build_single.py"
    subprocess.run([sys.executable, str(build_script)], check=True)
    print("更新完成。")


if __name__ == "__main__":
    main()