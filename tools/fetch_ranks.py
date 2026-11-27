#!/usr/bin/env python3
"""从 valorant-api.com 下载段位图标到 ranks/。

用法：
    python3 tools/fetch_ranks.py

图标版权归 Riot Games 所有，仅作展示用途。
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "ranks")
API = "https://valorant-api.com/v1/competitivetiers"


def main():
    os.makedirs(OUT, exist_ok=True)
    print("拉取段位数据 …")
    raw = subprocess.run(
        ["curl", "-sL", "--max-time", "60", API],
        capture_output=True, check=True
    ).stdout
    series = json.loads(raw)["data"]
    tiers = series[-1]["tiers"]

    want = [0] + list(range(3, 28))
    ok = fail = 0
    for t in tiers:
        idx = t.get("tier")
        if idx not in want:
            continue
        url = t.get("smallIcon") or ""
        if not url:
            fail += 1
            continue
        dst = os.path.join(OUT, "t%02d.png" % idx)
        subprocess.run(["curl", "-sL", "--retry", "2", "--max-time", "60",
                        "-o", dst, url], check=False)
        size = os.path.getsize(dst) if os.path.exists(dst) else 0
        if size > 1000:
            ok += 1
            print("  t%02d  %6.1f KB" % (idx, size / 1024))
        else:
            fail += 1
            print("  t%02d  失败" % idx)

    print("\n完成：%d 个成功，%d 个失败" % (ok, fail))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
