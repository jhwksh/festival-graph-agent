"""그래프를 조회하는 LangGraph 에이전트: 그날 갈 수 있는 곳을 찾는다. LLM 없음.

parse(질문 읽기) → lookup(그래프 조회) → answer(답) / no_evidence(근거 없음)
같은 코드에 전 / 후 그래프만 바꿔 끼워 비교한다.
"""
import json
import re
import sys
from datetime import date, timedelta
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

import ai
from build_graph import DATA, NEW_RELATIONS, WEEKDAYS, after, before

GRAPHS = {"before": before(), "after": after()}
ITEMS = {x["name"]: x for x in DATA["festivals"] + DATA["places"] + DATA["restaurants"]}
KEYS = {k: x["name"] for x in DATA["festivals"] + DATA["places"] for k in x["key"] if k != x.get("region")}
THEMES = {"크리스마스": "크리스마스", "낚시": "얼음낚시", "빛 ": "빛 구경", "야경": "빛 구경"}
# 음력 명절은 해마다 날짜가 달라 2027년만 넣었다
SPECIAL = {date(2027, 2, 7): "설날", date(2027, 9, 15): "추석"}
REGIONS = ("서울", "부산", "강원", "제주", "인천", "대구", "광주", "대전", "울산", "경주", "전주")
KINDS = ("궁", "박물관", "미술관", "축제")
HOLIDAYS = {date(2027, 1, 1), date(2027, 2, 6), date(2027, 2, 7), date(2027, 2, 8), date(2027, 2, 9)}


ENGLISH_DAYS = {**dict(zip(("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"), WEEKDAYS)),
                "today": "오늘", "tomorrow": "내일"}


class State(TypedDict, total=False):
    question: str
    today: date
    graph: str
    intent: str
    name: str
    kind: str
    day: date
    day_asked: bool
    results: list
    triples: list
    notes: list
    answer: str
    region: str
    theme: str
    use_ai: bool
    by: str


def find_day(q, today):
    """질문 속 날짜. '1월 13일' > 내일 > 요일 > 오늘."""
    q = re.sub("([월화수목금토일])욜", r"\1요일", q)
    for english, korean in ENGLISH_DAYS.items():  # 영어 요일·오늘·내일도 규칙으로 읽는다
        q = re.sub(rf"\b{english}s?\b", korean, q, flags=re.IGNORECASE)
    m = re.search(r"(\d{1,2})월\s*(\d{1,2})일", q)
    if m:
        d = date(today.year, int(m[1]), int(m[2]))
        return (d if d >= today else d.replace(year=today.year + 1)), True
    if "내일" in q:
        return today + timedelta(days=1), True
    for i, word in enumerate(WEEKDAYS):
        if word in q:
            return today + timedelta(days=(i - today.weekday()) % 7), True
    return today, "오늘" in q or "지금" in q


def by_rules(q, today):
    name = next((n for k, n in KEYS.items() if k in q), "")
    kind = next((k for k in ("미술관", "박물관", "축제", "궁") if re.search("궁(?!금)" if k == "궁" else k, q.replace(name, ""))), "")
    if "맛집" in q or "먹" in q:
        intent = "food"
    elif "역" in q and name:
        intent = "station"
    elif "안에" in q and name:
        intent = "inside"
    elif name and re.search("쉬는|휴무|닫|언제까지|언제부터|기간", q):
        intent = "info"
    elif kind:
        intent = "find"
    else:
        intent = "unknown"
    day, asked = find_day(q, today)
    return {"intent": intent, "name": name, "kind": kind, "day": day, "day_asked": asked, "by": "규칙",
            "region": next((r for r in REGIONS if r in q), ""), "theme": next((t for w, t in THEMES.items() if w in q), "")}


def by_ai(s, found):
    """AI가 뽑은 값은 정해 둔 목록에 있는 것만 받는다."""
    try:
        text = ai.interpret(s["question"], s["today"], list(KEYS.values()))
        if text is None:
            return found
        got = json.loads(text)
        intent = got.get("intent")
        name = got.get("name") if got.get("name") in ITEMS else ""
        kind = got.get("kind") if got.get("kind") in KINDS else ""
        if kind and not name:  # 곳 이름 없이 종류만 말하면 찾기 질문이다
            intent = "find"
        if not (intent == "find" and kind or intent in ("info", "station", "food", "inside") and name):
            return found
        day, asked = found["day"], found["day_asked"]
        if got.get("date"):
            day, asked = date.fromisoformat(got["date"]), True
        region, theme = str(got.get("region") or ""), got.get("theme")
        return {"intent": intent, "name": name, "kind": kind, "day": day, "day_asked": asked, "by": "AI",
                "region": region, "theme": theme if theme in THEMES.values() else ""}
    except Exception as error:  # 키가 틀리거나 연결이 안 되면 규칙 결과 그대로
        return {**found, "notes": [f"AI 해석 실패({type(error).__name__}). 규칙으로만 답했어요."]}


def parse(s):
    found = by_rules(s["question"], s["today"])
    if found["intent"] == "unknown" and s.get("use_ai"):
        return by_ai(s, found)
    return found


def is_open(node, day, edges, used, notes):
    """날짜 선을 따라가며 닫는 이유가 있는지 본다. 선이 없으면 거를 수 없다."""
    out = {}
    for h, r, t in edges:
        if h == node:
            out.setdefault(r, []).append(t)
    reasons = []
    if WEEKDAYS[day.weekday()] in out.get("쉬는요일", []):
        reasons.append(("쉬는요일", WEEKDAYS[day.weekday()]))
    special = out.get("쉬는날", [])
    if "1월 1일" in special and (day.month, day.day) == (1, 1):
        reasons.append(("쉬는날", "1월 1일"))
    if SPECIAL.get(day) in special:
        reasons.append(("쉬는날", SPECIAL[day]))
    if "매월 마지막 월요일" in special and day.weekday() == 0 and (day + timedelta(days=7)).month != day.month:
        reasons.append(("쉬는날", "매월 마지막 월요일"))
    for t in out.get("시작일", []):
        if day < date.fromisoformat(t):
            reasons.append(("시작일", t))
    for t in out.get("끝나는날", []):
        if day > date.fromisoformat(t):
            reasons.append(("끝나는날", t))
    if "휴무예외" in out and day in HOLIDAYS:
        notes.append(f"{node}: 공휴일 휴무 규칙이 있어 확인 필요")
    used.extend((node, r, t) for r, t in reasons)
    return not reasons


def lookup(s):
    edges, used, notes, name = GRAPHS[s["graph"]], [], list(s.get("notes", [])), s["name"]

    def follow(node, rel):
        found = [(h, r, t) for h, r, t in edges if h == node and r == rel]
        used.extend(found)
        return [t for _, _, t in found]

    def heads(rel, tail):
        found = [(h, r, t) for h, r, t in edges if r == rel and t == tail]
        used.extend(found)
        return [h for h, _, _ in found]

    results = []
    if s["intent"] == "station":
        for place in follow(name, "열리는곳") or [name]:
            results += follow(place, "가까운역")
    elif s["intent"] == "food":
        for place in follow(name, "열리는곳") or [name]:
            for shop in follow(place, "근처"):
                follow(shop, "파는것")
                results.append(shop)
    elif s["intent"] == "inside":
        results = [c for c in follow(name, "안에") if not s["kind"] or s["kind"] in follow(c, "종류")]
    elif s["intent"] == "info":
        found = [(h, r, t) for h, r, t in edges if h == name and r in NEW_RELATIONS]
        used.extend(found)
        results = [f"{r}: {t}" for _, r, t in found]
    elif s["intent"] == "find":
        results = heads("종류", s["kind"])
        if s["theme"]:
            results = [n for n in results if n in heads("주제", s["theme"])]
        if s["region"]:
            results = [n for n in results if n in heads("지역", s["region"])]
        if re.search(r"\d\s*시|밤|아침", s["question"]):
            notes.append("여는 시간으로는 아직 거르지 못해요. 아래 시간을 직접 확인하세요.")
        if s["day_asked"]:
            results = [n for n in results if is_open(n, s["day"], edges, used, notes)]
    return {"results": list(dict.fromkeys(results)), "triples": list(dict.fromkeys(used)), "notes": notes}


def answer(s):
    s.setdefault("notes", [])
    lines = [f"기준일 {s['day']} ({WEEKDAYS[s['day'].weekday()]})"]
    for n in s["results"]:
        x = ITEMS.get(n)
        if x and s["intent"] != "station":
            lines.append(f"- {n}: {x.get('hours', '')}" + (f" / 요금 {x['fee']}" if x.get("fee") else "") + f" (확인 {x['checked']})")
        else:
            lines.append(f"- {n}")
    if s["graph"] == "before" and s["intent"] == "find" and s["day_asked"]:
        s["notes"].append("이 그래프에는 쉬는 날·기간 선이 없어 그날 문을 여는지는 거르지 못했어요.")
    return {"answer": "\n".join(lines + [f"※ {n}" for n in s["notes"]])}


def no_evidence(s):
    return {"answer": f"기준일 {s['day']}: 그래프에서 근거를 찾지 못했어요. 공식 안내를 확인하세요. https://english.visitseoul.net" + "".join(f"\n※ {n}" for n in s.get("notes", []))}


g = StateGraph(State)
for node in (parse, lookup, answer, no_evidence):
    g.add_node(node.__name__, node)
g.add_edge(START, "parse")
g.add_edge("parse", "lookup")
g.add_conditional_edges("lookup", lambda s: "answer" if s["results"] else "no_evidence", ["answer", "no_evidence"])
g.add_edge("answer", END)
g.add_edge("no_evidence", END)
app = g.compile()


def ask(question, today=None, graph="after", use_ai=False):
    return app.invoke({"question": question, "today": today or date.today(), "graph": graph, "use_ai": use_ai})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    out = ask(sys.argv[1] if len(sys.argv) > 1 else "오늘 갈 수 있는 궁은?")
    print(out["answer"])
    print("\n조회한 삼중항:")
    for t in out["triples"]:
        print(" ", " - ".join(t))
