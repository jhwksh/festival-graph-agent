"""확인 문항을 전 / 후 에이전트에 넣고 output/check_results.md 로 남긴다. 기준일 2026-12-28(월)."""
import csv
import sys
from datetime import date
from pathlib import Path

from agent import ask

ROOT = Path(__file__).parent
TODAY = date(2026, 12, 28)


def judge(got, expected):
    if set(got) == set(expected):
        return "맞음"
    return "일부 맞음" if set(got) & set(expected) else "틀림"


def run():
    with open(ROOT / "data" / "checks.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            expected = [x for x in row["expected"].split("|") if x]
            outs = {g: ask(row["question"], TODAY, g)["results"] for g in ("before", "after")}
            yield row, expected, outs


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    lines = ["| # | 문항 | 기대 결과 | 전: 나온 것 | 전 | 후: 나온 것 | 후 |", "|---|---|---|---|---|---|---|"]
    score = {"before": 0, "after": 0}
    for row, expected, outs in run():
        marks = {g: judge(outs[g], expected) for g in outs}
        for g in outs:
            score[g] += marks[g] == "맞음"
        show = lambda xs: ", ".join(xs) or "없음"
        lines.append(f"| {row['id']} | {row['question']} | {show(expected)} | {show(outs['before'])} | {marks['before']} | {show(outs['after'])} | {marks['after']} |")
    lines.append(f"\n맞음: 전 {score['before']}/9, 후 {score['after']}/9")
    (ROOT / "output" / "check_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
