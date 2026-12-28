"""규칙이 못 알아들은 질문만 AI가 '해석'한다. 답은 AI가 쓰지 않고 그래프에서 나온다.

키는 .env 의 OPENAI_API_KEY 만 쓴다. 없으면 아무것도 부르지 않는다.
"""
import json
import urllib.request
from pathlib import Path

MODEL = "gpt-4o-mini"


def api_key():
    env = Path(__file__).parent / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "OPENAI_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    return ""  # 컴퓨터에 있는 다른 키는 쓰지 않는다


def interpret(question, today, names):
    """질문 → {intent, name, kind, region, theme, date}. 키가 없으면 None."""
    key = api_key()
    if not key:
        return None
    system = (
        "너는 질문을 분류만 한다. 답하지 말고 JSON만 출력한다. 오늘은 " + today.isoformat() + ".\n"
        'intent: "find"(종류로 갈 곳 찾기) "info"(한 곳의 쉬는 날·기간) "station"(한 곳의 가까운 역) '
        '"food"(한 곳 근처 맛집) "inside"(한 곳 안에 있는 곳) "unknown"(그 밖)\n'
        "name: 다음 중 하나 또는 빈 글: " + ", ".join(names) + "\n"
        "kind: 궁, 박물관, 미술관, 축제 중 하나 또는 빈 글\n"
        "region: 질문에 나온 지역 이름(한글) 또는 빈 글\n"
        "theme: 크리스마스, 얼음낚시, 빛 구경 중 하나 또는 빈 글\n"
        "date: 질문에 날짜·요일·오늘·내일이 있으면 YYYY-MM-DD, 없으면 빈 글"
    )
    body = json.dumps({"model": MODEL, "temperature": 0, "max_tokens": 150, "response_format": {"type": "json_object"},
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": question[:200]}]}).encode()
    request = urllib.request.Request("https://api.openai.com/v1/chat/completions", body,
                                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)["choices"][0]["message"]["content"]
