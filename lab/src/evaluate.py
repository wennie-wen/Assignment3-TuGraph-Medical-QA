import csv
from collections import Counter
from source import DATA, RES, read, save
from query import parse, rule, template, STOP, LABEL, REL
from database import Graph


def verify(db):
    counts = {}
    for k, l in LABEL.items():
        for label, q in [
            (l, f"MATCH (n:{l}) RETURN n.id,n.name,n.description"),
            (
                REL[k],
                f"MATCH (d:Disease)-[r:{REL[k]}]->(t:{l}) RETURN d.id,t.id,r.qa_id,r.support,r.scope",
            ),
        ]:
            with (DATA / (label + ".csv")).open(encoding="utf8", newline="") as f:
                expected = list(csv.reader(f))
            got = db.query(q)
            assert sorted([list(map(str, row)) for row in got]) == sorted(expected), label
            assert all(all(str(x).strip() for x in row) for row in got)
            assert (
                len({x[1] for x in got}) == len(got)
                if label == l
                else len({tuple(x[:2]) for x in got}) == len(got)
            )
            counts[label] = len(got)
    edges = read(RES / "edges.json")
    n = db.query("MATCH (n) RETURN count(n)")[0][0]
    m = db.query("MATCH ()-[r]->() RETURN count(r)")[0][0]
    assert (
        counts == read(RES / "graph.json")["counts"]
        and n == sum(counts[l] for l in LABEL.values())
        and m == len(edges)
    )
    rows = {x["id"]: x for x in read(DATA / "dialogs.json")}
    spans = read(DATA / "spans.json")
    used = set()
    traced = 0
    from build import norm

    assert len(spans) == len(edges)
    for e, span in zip(edges, spans):
        ids = e["qa_id"].split("|")
        assert set(span) == set(ids)
        assert len(ids) == len(set(ids)) == e["support"]
        for i in ids:
            x = rows[i]
            assert norm(x["topic"]) == e["topic"] and x["topic"] in x["title"]
            v = span[i]
            assert norm(v["surface"]) == e["target"]
            assert x[v["field"]].startswith(v["surface"], v["start"])
            used.add(i)
            traced += 1
    stat = dict(
        nodes=n,
        edges=m,
        properties="PASS",
        types=counts,
        traced=traced,
        coverage=len(used),
        total=len(rows),
        checked=dict(
            S=sum(counts[r] for r in REL.values()),
            C=traced,
            N=sum(counts[l] for l in LABEL.values()),
            T=len(spans),
        ),
    )
    save(RES / "verified.json", stat)
    print(stat, flush=True)


def run(db):
    questions = read(RES / "questions.json")
    results = {}
    stats = {}
    for mode in ["rule", "blind", "vocab", "schema"]:
        pred = {} if mode == "rule" else read(DATA / (mode + ".json"))
        results[mode] = []
        stats[mode] = {}
        for row in questions:
            s = rule(row["q"]) if mode == "rule" else pred[row["id"]]
            parsed = parse(s)
            state = "reject" if s == STOP else "blocked"
            actual = []
            if parsed:
                actual = sorted(db.query(template(*parsed)))
                state = "hit" if actual else "empty"
            ok = (bool(parsed) and row["expected"] == actual) if row["type"] else state == "reject"
            strict = ok and (
                not row["type"] or parsed == (row["type"], row["value"], row["reverse"])
            )
            results[mode].append(
                dict(id=row["id"], query=s, state=state, actual=actual, ok=ok, strict=strict)
            )
        for group in ["all", "forward", "reverse", "paraphrase", "absent", "unsupported"]:
            vals = [r for x, r in zip(questions, results[mode]) if group in ("all", x["group"])]
            stats[mode][group] = dict(
                n=len(vals),
                correct=sum(r["ok"] for r in vals),
                strict=sum(r["strict"] for r in vals),
                **Counter(r["state"] for r in vals),
            )
        print(mode, stats[mode]["all"])
    save(RES / "runs.json", results)
    save(RES / "comparison.json", stats)


if __name__ == "__main__":
    db = Graph()
    verify(db)
    run(db)
