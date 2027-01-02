"""补充的反向查询和边界测试。固定原图，不修改原有 120 题。"""
import re
from source import DATA, RES, read, save
from query import rule, parse, prompt, STOP, template
from build import norm


def aligned(q):
    # 使用原来三组模型提示词中的别名表。完整术语优先，避免重复替换。
    return re.sub("脑梗死|脑梗塞|脑梗|头疼|发烧|肝功能|肝功|关节疼", lambda m: norm(m[0]), q)


def extra():
    specs = [
        ("S", "口苦", "把口苦列为症状的问答都归在哪些疾病下面？"),
        ("S", "腹痛", "提到腹痛的症状记录对应哪个病种？"),
        ("S", "烧心", "以烧心为表现的记录来自哪些主题？"),
        ("S", "四肢抽搐", "从四肢抽搐这一症状回查疾病名称。"),
        ("M", "氯沙坦", "哪些疾病的用药记录里有氯沙坦？"),
        ("M", "卡马西平", "卡马西平这个药名是在哪一类疾病的问答里出现的？"),
        ("M", "护肝片", "提到护肝片这种药品的有哪些主题？"),
        ("M", "双黄连胶囊", "双黄连胶囊在哪个病种的用药记录里出现过？"),
        ("E", "OGTT", "检查项目里有OGTT的问答属于哪些疾病？"),
        ("E", "胸片", "查一下提过胸片这项检查的疾病主题。"),
        ("E", "肝胆B超", "哪些主题的检查记录出现过肝胆B超？"),
        ("D", "浅表性胃炎", "把浅表性胃炎列为关联疾病的有哪些主题？"),
        ("S", "耳鸣", "哪些疾病的症状记录提到了耳鸣？"),
        ("S", "皮疹", "皮疹这一表现出自什么疾病的问答？"),
        ("M", "布洛芬", "哪些疾病的药品清单中有布洛芬？"),
        ("M", "二甲双胍", "在用药记录中提到二甲双胍的是哪些主题？"),
        ("E", "心电图", "哪些疾病的检查项目中有心电图？"),
        ("D", "贫血", "哪些主题将贫血列为关联疾病？"),
        ("", "", "哪些医生回复过胃炎的问题？"),
        ("", "", "这些问答最早是哪一年发出来的？"),
        ("", "", "把讨论痛风的问答按浏览量排序。"),
        ("", "", "哪家医院收到过脑梗死的提问？"),
        ("", "", "高血压问答中的提问者分别多大年纪？"),
        ("", "", "按就诊城市列出提过胃镜的问答。"),
    ]
    edges = read(RES/"edges.json")
    old = read(RES/"questions.json")
    rows = []
    for n, (k, v, q) in enumerate(specs, 1):
        assert not any(o["q"] == q or (k and (o["type"],o["value"],o["reverse"]) == (k,v,True)) for o in old)
        expected = sorted([e["topic"],e["qa_id"]] for e in edges if e["type"] == k and e["target"] == v)
        assert bool(expected) == (n <= 12), (n,v)
        rows.append(dict(id=f"B{n:03d}", group="present" if expected else "absent" if k else "unsupported",
                         q=q, type=k, value=v, reverse=bool(k), expected=expected))
    return rows


def run(db=None):
    edges = read(RES/"edges.json")
    data = read(RES/"extra_predictions.json")
    original = read(RES/"questions.json")
    runs = read(RES/"runs.json")
    def mark(q,s):
        p = parse(s)
        actual = []
        if p:
            k,v,rev = p
            actual = sorted([e["topic" if rev else "target"],e["qa_id"]] for e in edges
                            if e["type"]==k and e["target" if rev else "topic"]==v)
            if db:
                assert sorted(db.query(template(*p))) == actual
        state = ("hit" if actual else "empty") if p else ("reject" if s==STOP else "blocked")
        intent = p == (q["type"],q["value"],q["reverse"]) if q["type"] else state=="reject"
        return dict(id=q["id"],query=s,state=state,correct=bool(intent and actual==q["expected"]),actual=actual)
    out = {}
    for name,seq in [("original", original),("extra",extra())]:
        modes = {}
        for m in ("rule","aligned","vocab","schema"):
            checks = []
            for i,q in enumerate(seq):
                if m in ("rule","aligned"):
                    s = rule(aligned(q["q"]) if m=="aligned" else q["q"])
                elif name=="original":
                    s = runs[m][i]["query"]
                else:
                    s = data[m][q["id"]]
                a = mark(q,s)
                if name=="original" and m!="aligned":
                    assert a["correct"]==runs[m][i]["strict"]
                checks.append(a)
            modes[m]=checks
            print(name, m, sum(a["correct"] for a in checks), [a["id"] for a in checks if not a["correct"]])
        out[name] = modes
    return dict(questions=extra(), aligned=out["original"]["aligned"], results=out["extra"])


if __name__=="__main__":
    import sys
    if "--generate" in sys.argv:
        from model import secret,batches
        key=secret()
        req=[[r["id"],r["q"]] for r in extra()]
        info={}
        predictions={}
        for m in ("vocab","schema"):
            predictions[m],info[m]=batches(key,prompt(m if m=="vocab" else True),req)
        save(RES/"extra_predictions.json",predictions)
        save(RES/"extra_usage.json",info)
    db=None
    if "--db" in sys.argv:
        from database import Graph
        db=Graph()
    report=run(db)
    if "--save" in sys.argv:
        save(RES/"supplement.json",report)
    else:
        assert report==read(RES/"supplement.json")
