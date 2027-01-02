"""复核已发表的脱敏快照，不请求 API，也不下载问答。"""

import sys, json
from collections import Counter
from build import export
from annotation import evaluate as measure
from query import parse, template, STOP, rule
from source import read, save, DATA, RES
from suite import suite


def replay():
    evaluation = measure()
    assert evaluation == read(RES / "by_relation.json")
    print("Reference relations", evaluation["RE"]["n"], evaluation["RE"]["overlap"])
    graph = read(RES / "graph.json")
    v = read(RES / "verified.json")
    edges = read(RES / "edges.json")
    assert len(edges) == v["edges"] == len(set((e["topic"], e["type"], e["target"]) for e in edges))
    assert all(len(set(e["qa_id"].split("|"))) == e["support"] for e in edges)
    assert sum(e["support"] for e in edges) == v["traced"]
    assert len(set(i for e in edges for i in e["qa_id"].split("|"))) == v["coverage"]
    assert export(edges) == graph["counts"] == v["types"]
    assert read(RES / "questions.json") == suite()
    print("Snapshot OK:", v["nodes"], "vertices,", v["edges"], "edges.")
    db = None
    if "--db" in sys.argv:
        from database import Graph

        db = Graph()
    runs = read(RES / "runs.json")
    c = read(RES / "comparison.json")
    qs = read(RES / "questions.json")
    for mode, rows in runs.items():
        assert len(qs) == len(rows)
        for q, r in zip(qs, rows):
            assert q["id"] == r["id"]
            s = r["query"]
            p = parse(s)
            if mode == "rule":
                assert s == rule(q["q"])
            if p:
                k, w, rev = p
                actual = sorted(
                    [
                        [e["topic" if rev else "target"], e["qa_id"]]
                        for e in edges
                        if e["type"] == k and e["target" if rev else "topic"] == w
                    ]
                )
                if db:
                    assert sorted(db.query(template(*p))) == actual
                state = "hit" if actual else "empty"
            else:
                actual = []
                state = "reject" if s == STOP else "blocked"
            ok = (bool(p) and actual == q["expected"]) if q["type"] else state == "reject"
            strict = ok and (not q["type"] or p == (q["type"], q["value"], q["reverse"]))
            assert (r["actual"], r["state"], r["ok"], r["strict"]) == (actual, state, ok, strict)
        for group, record in c[mode].items():
            selected = [r for q, r in zip(qs, rows) if group == "all" or q["group"] == group]
            assert record == dict(
                n=len(selected),
                correct=sum(r["ok"] for r in selected),
                strict=sum(r["strict"] for r in selected),
                **Counter(r["state"] for r in selected)
            )
        print(mode, c[mode]["all"])
        if mode == "rule":
            for rev in (False, True):
                pairs = [(q, r) for q, r in zip(qs, rows)
                         if q["group"] == "paraphrase" and q["reverse"] == rev]
                missed = [q["id"] for q, r in pairs if not r["ok"]]
                print("Paraphrases", "reverse" if rev else "forward", len(pairs), "missed", missed)
    # 只替换 T090 的症状别名，单独复查规则法，不改动 120 道题的原始分数。
    q = next(q for q in qs if q["id"] == "T090")
    changed = q["q"].replace("发烧", "发热")
    k, w, rev = parse(rule(changed))
    assert rule(q["q"]) == STOP and (k, w, rev) == (q["type"], q["value"], True)
    found = sorted([e["topic"], e["qa_id"]] for e in edges if e["type"] == k and e["target"] == w)
    assert found == q["expected"]
    print("T090", changed, found)
    t = evaluation["RE"]["llm"]
    # 结构、原文定位、同类去重及来源检查由 evaluate.verify 全量断言。
    ok = v["checked"]
    quality = {
        "S": ok["S"] / v["edges"],
        "C": ok["C"] / graph["mentions"],
        "N": ok["N"] / v["nodes"],
        "R": t["tp"] / (t["tp"] + t["fp"]),
        "T": ok["T"] / v["edges"],
        "V": v["coverage"] / v["total"],
    }
    weights = dict(S=0.15, C=0.15, N=0.20, R=0.25, T=0.15, V=0.10)
    score = sum(weights[k] * quality[k] for k in weights)
    print("Course score %.2f/100" % (score * 100))
    save(RES / "quality.json", dict(quality=quality, weights=weights, Q=score))
    assert not parse("MATCH (d:Disease) DELETE d")
    assert not parse(template("S", "头晕", True) + "; MATCH (n) RETURN n")
    assert not parse(template("M", "名称").replace("Drug", "Disease"))


if __name__ == "__main__":
    replay()
