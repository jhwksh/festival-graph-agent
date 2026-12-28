"""다르게 물어보기. AI 없이(규칙만) 돌리고, AI 연결 코드는 가짜 응답으로만 시험한다. API 호출 0번."""
import json
import sys
from datetime import date
from pathlib import Path

import ai
from agent import ask

ROOT = Path(__file__).parent
TODAY = date(2026, 12, 28)
QUESTIONS = ["월욜에 문 연 궁 어디야", "부산 박물관 알려줘", "제주 박물관 알려줘", "경복궁 쉬는 날 언제야?",
             "광화문 마켓 언제까지 해?", "궁금한데 화장실 어디야?", "Which palace is open on Monday?", "내일 아이랑 어디 갈까?"]

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    lines = ["| 질문 | 규칙만으로 나온 것 |", "|---|---|"]
    for q in QUESTIONS:
        out = ask(q, TODAY)
        got = ", ".join(out["results"]) or ("근거 없음" if out["intent"] != "unknown" else "못 알아들음")
        lines.append(f"| {q} | {got} |")
    (ROOT / "output" / "extra_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    # 가짜 AI로 연결만 확인
    real = ai.interpret
    ai.interpret = lambda *a: json.dumps({"intent": "find", "kind": "궁", "date": "2026-12-28"})
    out = ask("Which palace is open on Monday?", TODAY, use_ai=True)
    assert out["results"] == ["경복궁"] and out["by"] == "AI", out
    ai.interpret = lambda *a: json.dumps({"intent": "info", "kind": "궁", "date": ""})  # 실제 모델이 이렇게 답했다
    assert ask("Which palace is open on Monday?", TODAY, use_ai=True)["results"] == ["경복궁"]
    ai.interpret = lambda *a: json.dumps({"intent": "info", "name": "없는 곳"})
    assert ask("아무 말", TODAY, use_ai=True)["results"] == []
    ai.interpret = lambda *a: "JSON 아님"
    assert "AI 해석 실패" in ask("아무 말", TODAY, use_ai=True)["answer"]
    ai.interpret = real
    print("가짜 AI 연결 시험 4개 통과")
