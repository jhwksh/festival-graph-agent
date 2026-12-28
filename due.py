"""다시 확인할 곳 목록. python due.py [YYYY-MM-DD] → output/due.md

자동으로 고치지 않는다. 알려주기만 하고, 사람이 공식에서 확인한 뒤 data/data.json 을 고친다.
기한: 축제 7일(시작·끝이 3일 안이면 1일), 궁·박물관 30일, 맛집 90일.
"""
import sys
from datetime import date
from pathlib import Path

from build_graph import DATA

ROOT = Path(__file__).parent
FIELDS = {"hours": "시간", "fee": "요금", "closed": "쉬는 날", "last_bus": "막차", "walk_min": "걷는 시간", "status": "상태"}


def check(item, today, limit):
    """(급한 정도, 이유들). 급한 정도 0=지금, 1=빈칸, None=할 일 없음."""
    end = item.get("end")
    if end and today > date.fromisoformat(end):
        return 0, [f"{end}에 끝남 → 다음 회차 확인"]
    days = [(date.fromisoformat(d) - today).days for d in (item.get("start"), end) if d]
    if any(0 <= d <= 3 for d in days):
        limit = 1
    now = []
    age = (today - date.fromisoformat(item["checked"])).days
    if age > limit:
        now.append(f"확인한 지 {age}일(기한 {limit}일)")
    empty = [label for key, label in FIELDS.items() if any(w in str(item.get(key, "")) for w in ("확인 필요", "미정"))]
    if empty:
        now.append("빈칸: " + ", ".join(empty))
    return (0 if age > limit else 1 if empty else None), now


def report(today):
    rows = []
    for group, limit in (("festivals", 7), ("places", 30), ("restaurants", 90)):
        for item in DATA[group]:
            level, reasons = check(item, today, limit)
            if level is not None:
                rows.append((level, item["name"], " / ".join(reasons), item["source"].split(" , ")[0]))
    lines = [f"# 다시 확인할 곳 (기준일 {today})", "", "| 언제 | 곳 | 이유 | 확인할 곳 |", "|---|---|---|---|"]
    lines += [f"| {'지금' if level == 0 else '시간 날 때'} | {name} | {why} | [공식/출처]({url}) |" for level, name, why, url in sorted(rows)]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    text = report(date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today())
    (ROOT / "output" / "due.md").write_text(text, encoding="utf-8")
    print(text)
