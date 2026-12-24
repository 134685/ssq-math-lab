# -*- coding: utf-8 -*-
"""
抓取中国福利彩票网「双色球」全部历史开奖数据。

来源：中国福彩网官方开奖公告接口（公开 JSON，无需登录）
输出：
  data/ssq_history.json   原始清洗后的数组（按期号升序）
  data/ssq_data.js        同一份数据的 JS 版本（window.SSQ_DATA = {...}），供离线 HTML 直接 <script> 引入
用法：
  python scripts/fetch_ssq.py
"""
import json
import re
import sys
import urllib.request
import time
from datetime import datetime
from pathlib import Path

API = ("https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice"
       "?name=ssq&pageNo=1&pageSize=100")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": "https://www.cwl.gov.cn/ygkj/wqkjgg/ssq/",
    "Accept": "application/json, text/plain, */*",
}

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def fetch_raw():
    last_err = None
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(API, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=40) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            if payload.get("state") != 0:
                raise RuntimeError(f"接口返回异常: {payload.get('message')}")
            return payload["result"]
        except Exception as exc:
            last_err = exc
            if attempt < 3:
                print(f"抓取失败（第 {attempt}/3 次）：{exc}，3 秒后重试…")
                time.sleep(3)
    raise RuntimeError(f"抓取中国福彩网失败：{last_err}")


def to_money(v):
    """把 '5250000（含加奖250000）' 之类的字符串解析成整数元。"""
    if v is None:
        return 0
    m = re.search(r"\d+", str(v).replace(",", ""))
    return int(m.group()) if m else 0


def parse_one(x):
    reds = sorted(int(v) for v in x["red"].split(","))
    prizes = []
    for p in x.get("prizegrades", []):
        try:
            t = int(p.get("type") or 0)
        except (TypeError, ValueError):
            continue
        if 1 <= t <= 6:
            num = int(p.get("typenum") or 0)
            prizes.append([t, num, to_money(p.get("typemoney"))])
    prizes.sort(key=lambda r: r[0])
    fyj_num = int(x.get("fyjCount") or 0)
    fyj_money = to_money(x.get("fyjMoney")) if fyj_num else 0
    date = re.sub(r"\(.*\)", "", x["date"]).strip()
    return {
        "code": str(x["code"]),
        "date": date,
        "red": reds,
        "blue": int(x["blue"]),
        "sales": int(x.get("sales") or 0),
        "pool": int(x.get("poolmoney") or 0),
        "prizes": prizes,          # [[奖级, 中奖注数, 单注奖金], ...] 一~六等奖
        "fyj": [fyj_num, fyj_money] if fyj_num else [0, 0],  # 福运奖（特别规定期间）
    }


def validate(rows):
    errs = []
    seen = set()
    for r in rows:
        if r["code"] in seen:
            errs.append(f"{r['code']}: 期号重复")
        seen.add(r["code"])
        if len(r["red"]) != 6 or len(set(r["red"])) != 6:
            errs.append(f"{r['code']}: 红球不是 6 个不重复号码 {r['red']}")
        if any(not (1 <= n <= 33) for n in r["red"]):
            errs.append(f"{r['code']}: 红球越界 {r['red']}")
        if not (1 <= r["blue"] <= 16):
            errs.append(f"{r['code']}: 蓝球越界 {r['blue']}")
        try:
            datetime.strptime(r["date"], "%Y-%m-%d")
        except ValueError:
            errs.append(f"{r['code']}: 日期格式异常 {r['date']}")
    return errs


def write_history(rows):
    """校验并写出 ssq_history.json / ssq_data.js（rows 需按期号升序）。"""
    rows = sorted(rows, key=lambda r: r["code"])
    errs = validate(rows)
    if errs:
        print("数据校验发现问题：")
        for e in errs[:20]:
            print("  -", e)
        sys.exit(1)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    hist = {
        "meta": {
            "game": "双色球",
            "source": "中国福利彩票网（cwl.gov.cn）开奖公告接口",
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "count": len(rows),
            "first": {"code": rows[0]["code"], "date": rows[0]["date"]},
            "last": {"code": rows[-1]["code"], "date": rows[-1]["date"]},
            "rules": "2026-02-01 起新规则：红 1-33 选 6 + 蓝 1-16 选 1，2 元/注；奖池≥15亿执行特别规定增设福运奖（3+0，5元）",
        },
        "draws": rows,
    }
    (DATA_DIR / "ssq_history.json").write_text(
        json.dumps(hist, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    js = ("/* 双色球历史开奖数据（自动生成，勿手改）。来源：中国福彩网 cwl.gov.cn */\n"
          "window.SSQ_DATA = " + json.dumps(hist, ensure_ascii=False, separators=(",", ":")) + ";\n")
    (DATA_DIR / "ssq_data.js").write_text(js, encoding="utf-8")

    span = f"{rows[0]['code']}（{rows[0]['date']}）~ {rows[-1]['code']}（{rows[-1]['date']}）"
    print(f"OK  {len(rows)} 期  {span}")
    print(f"    最新一期：红 {rows[-1]['red']} 蓝 {rows[-1]['blue']}  销量 {rows[-1]['sales']:,}  奖池 {rows[-1]['pool']:,}")
    print(f"    写出：{DATA_DIR / 'ssq_history.json'}")
    print(f"    写出：{DATA_DIR / 'ssq_data.js'}")
    return hist


def main():
    raw = fetch_raw()
    rows = sorted((parse_one(x) for x in raw), key=lambda r: r["code"])
    write_history(rows)


if __name__ == "__main__":
    main()