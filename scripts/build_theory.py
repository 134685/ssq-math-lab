# -*- coding: utf-8 -*-
"""
穷举 C(33,6)=1,107,568 种红球组合，计算各"形态指标"的理论分布。
输出 data/theory.json 与 data/theory_data.js（window.SSQ_THEORY）。
"""
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def main():
    total = 0
    sum_cnt = Counter()
    odd_cnt = Counter()
    big_cnt = Counter()          # 17-33 为大
    zone_cnt = Counter()         # 三区 1-11 / 12-22 / 23-33
    consec_cnt = Counter()       # 连号组数（长度≥2 的极大连续段个数）
    maxrun_cnt = Counter()       # 最长连号长度（无连号为 0）
    tail_cnt = Counter()         # 同尾组数（同个位数字出现 ≥2 次的组数）
    span_cnt = Counter()         # 跨度 max-min
    ac_cnt = Counter()           # AC 值 = 两两差值去重数 - 5

    for c in combinations(range(1, 34), 6):
        total += 1
        s = sum(c)
        sum_cnt[s] += 1
        odd_cnt[sum(1 for x in c if x % 2)] += 1
        big_cnt[sum(1 for x in c if x >= 17)] += 1
        z = [0, 0, 0]
        for x in c:
            z[0 if x <= 11 else (1 if x <= 22 else 2)] += 1
        zone_cnt[f"{z[0]}-{z[1]}-{z[2]}"] += 1

        # 连号
        groups = 0
        run = 1
        longest = 0
        for i in range(1, 6):
            if c[i] == c[i - 1] + 1:
                run += 1
            else:
                if run >= 2:
                    groups += 1
                    longest = max(longest, run)
                run = 1
        if run >= 2:
            groups += 1
            longest = max(longest, run)
        consec_cnt[groups] += 1
        maxrun_cnt[longest] += 1

        tails = Counter(x % 10 for x in c)
        tail_cnt[sum(1 for v in tails.values() if v >= 2)] += 1

        span_cnt[c[-1] - c[0]] += 1
        diffs = set()
        for i in range(6):
            for j in range(i + 1, 6):
                diffs.add(c[j] - c[i])
        ac_cnt[len(diffs) - 5] += 1

    theory = {
        "total": total,
        "sum": {"min": 21, "counts": [sum_cnt[s] for s in range(21, 184)]},
        "odd": [odd_cnt[k] for k in range(0, 7)],
        "big": [big_cnt[k] for k in range(0, 7)],
        "zone": {k: zone_cnt[k] for k in sorted(zone_cnt)},
        "consec": [consec_cnt[k] for k in range(0, 4)],
        "maxrun": [maxrun_cnt[k] for k in range(0, 7)],
        "sametail": [tail_cnt[k] for k in range(0, 4)],
        "span": {"min": 5, "counts": [span_cnt[s] for s in range(5, 33)]},
        "ac": [ac_cnt[k] for k in range(0, 11)],
    }
    assert sum(theory["sum"]["counts"]) == total
    assert sum(theory["zone"].values()) == total

    (DATA_DIR / "theory.json").write_text(
        json.dumps(theory, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    js = ("/* 红球形态指标理论分布（穷举 C(33,6)=1,107,568 种组合，自动生成） */\n"
          "window.SSQ_THEORY = " + json.dumps(theory, ensure_ascii=False, separators=(",", ":")) + ";\n")
    (DATA_DIR / "theory_data.js").write_text(js, encoding="utf-8")

    print("total combos:", total)
    print("sum range:", min(sum_cnt), max(sum_cnt), " mean:", sum(s * v for s, v in sum_cnt.items()) / total)
    print("P(>=1 连号):", (total - consec_cnt[0]) / total)
    print("P(同尾):", (total - tail_cnt[0]) / total)
    print("zone top:", zone_cnt.most_common(5))
    print("AC dist:", [ac_cnt[k] for k in range(0, 11)])


if __name__ == "__main__":
    main()