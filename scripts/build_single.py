# -*- coding: utf-8 -*-
"""把开发版 index.html + echarts + 两份数据 打包成可离线双击运行的单文件 HTML。

用法：  python scripts/build_single.py
输出：  ../双色球数学实验室.html（ssq-lab 目录下）
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "index.html"
OUT = ROOT / "双色球数学实验室.html"

INLINE = [
    ("assets/echarts.min.js", "ECharts 5（内联）"),
    ("data/ssq_data.js", "2105 期开奖数据（内联）"),
    ("data/theory_data.js", "理论分布（内联）"),
]


def safe_inline(text: str) -> str:
    # 防止脚本内容里出现 </script 提前闭合标签
    return re.sub(r"</(script)", r"<\/\1", text, flags=re.I)


def main() -> int:
    html = SRC.read_text(encoding="utf-8")
    for rel, label in INLINE:
        p = ROOT / rel
        body = p.read_text(encoding="utf-8")
        tag = '<script src="%s"></script>' % rel
        if tag not in html:
            print("!! 找不到引用标签:", tag)
            return 1
        html = html.replace(tag, "<script>\n/* ===== %s ===== */\n%s\n</script>" % (label, safe_inline(body)))
    left = re.findall(r'<script[^>]+src=', html)
    if left:
        print("!! 单文件里仍有外部脚本引用:", left)
        return 1
    if re.search(r'<link[^>]+href=', html):
        print("!! 单文件里仍有外部样式引用")
        return 1
    OUT.write_text(html, encoding="utf-8")
    print("已生成单文件:", OUT)
    print("大小: %.2f MB" % (OUT.stat().st_size / 1024 / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())