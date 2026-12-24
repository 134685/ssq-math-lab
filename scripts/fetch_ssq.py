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
import html
import json
import re
import sys
import urllib.request
import time
from datetime import datetime
from pathlib import Path

API = ("https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice"
       "?name=ssq&pageNo=1&pageSize=100")
API_500 = "https://datachart.500.com/ssq/history/newinc/history.php?limit=30"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": "https://www.cwl.gov.cn/ygkj/wqkjgg/ssq/",
    "Accept": "application/json, text/plain, */*",
}
HEADERS_500 = {
    "User-Agent": HEADERS["User-Agent"],
    "Referer": "https://datachart.500.com/ssq/history/history.shtml",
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


def fetch_500_text():
    """备用源：500 网历史开奖页（最近 30 期，适合给增量更新兜底）。"""
    last_err = None
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(API_500, headers=HEADERS_500)
            with urllib.request.urlopen(req, timeout=40) as resp:
                return resp.read().decode("gb18030", errors="replace")
        except Exception as exc:
            last_err = exc
            if attempt < 3:
                print(f"备用源抓取失败（第 {attempt}/3 次）：{exc}，3 秒后重试…")
                time.sleep(3)
    raise RuntimeError(f"抓取 500 网备用源失败：{last_err}")


def parse_500_rows(text):
    """解析 500 网历史开奖页为与官方接口同结构的数据行。

    页面列：期号(5位) / 红球×6 / 蓝球 / 空列 / 奖池 / 一等奖注数奖金 /
    二等奖注数奖金 / 销量 / 开奖日期；只含一、二等奖明细，福运奖记 0。
    """
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    trs = re.findall(r'<tr[^>]*class="t_tr1"[^>]*>(.*?)</tr>', text, re.S)
    rows = []
    for tr in trs:
        cells = []
        for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S):
            v = re.sub(r"<[^>]+>", "", c)
            cells.append(html.unescape(v).replace("\xa0", " ").strip())
        if len(cells) < 16 or not re.fullmatch(r"\d{5}", cells[0]):
            continue
        code = "20" + cells[0]  # 26148 -> 2026148
        reds = sorted(int(cells[i]) for i in range(1, 7))
        prizes = []
        first_n, first_m = int(cells[10] or 0), to_money(cells[11])
        second_n, second_m = int(cells[12] or 0), to_money(cells[13])
        if first_n or first_m:
            prizes.append([1, first_n, first_m])
        if second_n or second_m:
            prizes.append([2, second_n, second_m])
        rows.append({
            "code": code,
            "date": cells[15],
            "red": reds,
            "blue": int(cells[7]),
            "sales": to_money(cells[14]),
            "pool": to_money(cells[9]),
            "prizes": prizes,
            "fyj": [0, 0],
        })
    return rows


def fetch_rows():
    """优先官方接口；若被拦截（例如 GitHub Actions 海外 IP 返回 403），改用 500 网备用源。"""
    try:
        raw = fetch_raw()
        return "cwl.gov.cn", sorted((parse_one(x) for x in raw), key=lambda r: r["code"])
    except Exception as exc:
        print(f"官方接口不可用：{exc}")
        print("切换备用源：500 网历史开奖页…")

    text = fetch_500_text()
    rows = sorted(parse_500_rows(text), key=lambda r: r["code"])
    if not rows:
        raise RuntimeError("备用源 500 网未解析到有效开奖数据")
    print(f"备用源返回 {len(rows)} 期（{rows[0]['code']}~{rows[-1]['code']}）")
    return "500.com", rows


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
    source, rows = fetch_rows()
    write_history(rows)


if __name__ == "__main__":
    main()