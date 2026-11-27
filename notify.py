#!/usr/bin/env python3
"""18:00 汇总推送。读当日数据，格式化后推到 Bark / Server酱。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app

def build(d):
    yes = [x for x in d["done"] if x["playing"] == 1]
    no = [x for x in d["done"] if x["playing"] == 0]
    def fmt(x):
        bits = [x["who"]]
        if x["rank"]: bits.append(x["rank"])
        if x["extras"]: bits.append("带%d人" % x["extras"])
        if x["note"]: bits.append(x["note"])
        return "、".join(bits)
    lines = ["今天打瓦情况（%s）" % d["day"], ""]
    lines.append("能来 %d 人 / 共 %d 人：" % (len(yes), d["total_people"]))
    lines.append("  " + ("；".join(fmt(x) for x in yes) if yes else "无"))
    if no:
        lines.append("")
        lines.append("不来：" + "；".join(fmt(x) for x in no))
    if d["missing"]:
        lines.append("")
        lines.append("没选：" + "、".join(d["missing"]))
    return "\n".join(lines)

def main():
    d = app.summary()
    body = build(d)
    print(body)
    r = app.push("今日打瓦汇总", body)
    print("pushed:", r or "未配置推送渠道", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main())
