"""data/data.json 에서 바꾸기 전 / 바꾼 뒤 그래프(삼중항)를 만든다. LLM 없음, 비용 0원.

전: 장소·역·지역·주제·맛집의 선. 쉬는 날과 기간은 글(속성)로만 있다.
후: 전 + 쉬는요일 · 쉬는날 · 휴무예외 · 시작일 · 끝나는날 선 (속성을 노드로 꺼냄).
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
DATA = json.loads((ROOT / "data" / "data.json").read_text(encoding="utf-8"))
WEEKDAYS = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
NEW_RELATIONS = ("쉬는요일", "쉬는날", "휴무예외", "시작일", "끝나는날")
# 생과방 2026년 회차 기간은 자료의 '시간' 글에 있다
EVENT_PERIOD = {"생과방": ("2026-09-02", "2026-10-26")}


def before():
    t = []
    for f in DATA["festivals"]:
        t += [(f["name"], "종류", "축제"), (f["name"], "열리는곳", f["place"]), (f["place"], "가까운역", f["station"]),
              (f["name"], "지역", f["region"]), (f["name"], "주제", f["theme"])]
    for r in DATA["restaurants"]:
        t += [(p, "근처", r["name"]) for p in r["near"]] + [(r["name"], "파는것", r["food"])]
    for p in DATA["places"]:
        t += [(p["name"], "가까운역", p["station"]), (p["name"], "종류", p["kind"]), (p["name"], "지역", p["region"])]
        if p.get("inside"):
            t.append((p["inside"], "안에", p["name"]))
        if p.get("food"):
            t.append((p["name"], "파는것", p["food"]))
    return list(dict.fromkeys(t))


def after():
    t = before()
    for p in DATA["places"]:
        name, closed = p["name"], p["closed"]
        if p["closed_weekday"] is not None:
            t.append((name, "쉬는요일", WEEKDAYS[p["closed_weekday"]]))
        if "화요일" in closed and p["closed_weekday"] is None:
            t.append((name, "쉬는요일", "화요일"))
        if p.get("closed_last_monday"):
            t.append((name, "쉬는날", "매월 마지막 월요일"))
        if "1/1" in closed:
            t.append((name, "쉬는날", "1월 1일"))
        if "설·추석" in closed:
            t += [(name, "쉬는날", "설날"), (name, "쉬는날", "추석")]
        if "공휴일이면 다음 평일" in closed:
            t.append((name, "휴무예외", "공휴일이면 다음 평일"))
        if name in EVENT_PERIOD:
            start, end = EVENT_PERIOD[name]
            t += [(name, "시작일", start), (name, "끝나는날", end)]
    for f in DATA["festivals"]:
        t += [(f["name"], "시작일", f["start"]), (f["name"], "끝나는날", f["end"])]
    return list(dict.fromkeys(t))


def counts(triples):
    nodes = {x for h, _, o in triples for x in (h, o)}
    return {"노드": len(nodes), "엣지": len(triples), **Counter(r for _, r, _ in triples)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a, b = counts(before()), counts(after())
    rows = ["| 항목 | 전 | 후 |", "|---|---|---|"] + [f"| {k} | {a.get(k, 0)} | {b[k]} |" for k in b]
    (ROOT / "output").mkdir(exist_ok=True)
    (ROOT / "output" / "counts.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    for name, triples in (("before", before()), ("after", after())):
        (ROOT / "output" / f"graph_{name}.json").write_text(json.dumps(triples, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(rows))
