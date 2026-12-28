"""전 / 후 그래프를 같은 조건(전체 노드, 같은 배치 씨앗, 같은 설정)으로 그린다. 새 선은 빨간색.

vis-network(인터넷 필요)를 쓰는 HTML 두 개를 output/ 에 만든다.
"""
import json
from pathlib import Path

from build_graph import NEW_RELATIONS, after, before

OUT = Path(__file__).parent / "output"


def page(triples, title, height="92vh", center=()):
    names = list(dict.fromkeys(x for h, _, t in triples for x in (h, t)))
    nodes = [{"id": n, "label": n, "color": "#ffd166" if n in center else "#a8d8ff"} for n in names]
    edges = [{"from": h, "to": t, "label": r, "arrows": "to", "color": "#e63946" if r in NEW_RELATIONS else "#8d99ae",
              "width": 2 if r in NEW_RELATIONS else 1} for h, r, t in triples]
    data = json.dumps({"nodes": nodes, "edges": edges}, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!doctype html><meta charset="utf-8"><title>{title}</title>
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<body style="margin:0;font-family:sans-serif"><h3 style="margin:8px">{title}</h3><div id="g" style="height:{height}"></div>
<script>new vis.Network(document.getElementById('g'), {data},
{{layout:{{randomSeed:7}},nodes:{{shape:'dot',size:10,font:{{size:13}}}},edges:{{font:{{size:9}},smooth:false}},
physics:{{solver:'forceAtlas2Based',stabilization:{{iterations:300}}}}}});</script>"""


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    (OUT / "graph_before.html").write_text(page(before(), "바꾸기 전 그래프"), encoding="utf-8")
    (OUT / "graph_after.html").write_text(page(after(), "바꾼 뒤 그래프 (빨간 선 = 새 관계)"), encoding="utf-8")
    print("output/graph_before.html, output/graph_after.html")
