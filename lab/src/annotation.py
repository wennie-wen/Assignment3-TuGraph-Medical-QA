"""按相同的别名、短语划分和去重规则复算实体与关系指标。"""
import csv
import sys
from collections import Counter
from pathlib import Path
from build import norm
from source import read, save, RES

# 标签是类型前缀和文本拼接。先合并通用异写，再处理仅在本句成立的共指。
ALIAS = {
    "S头还会疼": "S头痛", "S头就剧烈的疼": "S头痛", "S站都站不住": "S站立不稳",
    "S胃疼": "S胃痛", "S胃部痛": "S胃痛", "S腹部很痛": "S腹痛", "S腹部有时有点痛": "S腹痛",
    "S腰很酸": "S腰酸", "S背很痛": "S背痛", "S后背疼": "S背痛", "S很胀": "S胀",
    "S总是咳": "S咳嗽", "S吐了白沫": "S口吐白沫", "S嗓子不舒服": "S咽部不适",
    "S脚腕非常的疼": "S脚腕痛", "S走路的时候都没有办法动": "S行走受限",
    "S起不来床": "S起床困难", "S瘦了许多": "S体重减轻", "S胖了": "S体重增加",
    "S情绪很萎靡": "S情绪萎靡", "S全身都是冷汗": "S出冷汗", "S骨关节疼痛难以忍受": "S骨关节疼痛",
    "S特别冷": "S感觉冷", "S睡不着": "S入睡困难", "S上楼喘": "S上楼气喘",
    "S头里面跳": "S头部跳动感", "S肝部一直不舒服": "S肝部不适", "S特别痛": "S疼痛",
    "S没月经": "S无月经", "S嗓子老有痰": "S咽部有痰", "S上腹疼痛": "S上腹痛",
    "E胆红素指标": "E胆红素", "E尿酸": "E尿酸测定", "Ect": "ECT", "E肝功胆碱酯酶": "E胆碱酯酶",
    "E幽门螺旋杆菌感染": "E幽门螺旋杆菌检测", "EHP": "EHP检测",
}
LOCAL = {
    "Q006": {"M胰岛素": "M甘舒林R"},
    "Q011": {"S黏黏的": "S尿液黏稠", "S稠稠": "S尿液黏稠"},
    "Q029": {"S隐疼": "S上腹隐痛", "S上腹饱胀隐疼": "S上腹饱胀 S上腹隐痛"},
    "Q031": {"S餐后半小时疼痛": "S腹痛"},
    "Q036": {"S肚胀": "S上腹胀", "S上腹还是胀": "S上腹胀"},
    "Q056": {"M益肝灵": "M水飞蓟素片"},
    "Q081": {"S剧烈的疼": "S头痛", "S深部的胀痛": "S头痛", "S胀痛": "S头痛", "S爆裂样痛": "S头痛"},
    "Q095": {"S脑代右侧会一弯一弯的疼": "S脑袋神经疼"},
    "Q099": {"S答话老是说不清楚": "S语言障碍"},
    "Q101": {"S咳嗽白痰": "S咳嗽 S白痰"},
    "Q109": {"S全身头痛": "S头痛"},
}

def canonical(qid, items):
    names = set()
    for label in items:
        assert label[0] in 'SMED' and len(label) > 1
        key = label[0] + norm(label[1:])
        key = ALIAS.get(key, key)
        names.update(LOCAL.get(qid, {}).get(key, key).split())
    return names

def fmt(names):
    return " ".join(sorted(names))

def score(ref, pred):
    tp = len(ref & pred)
    p = tp / len(pred) if pred else 0
    r = tp / len(ref) if ref else 0
    return dict(tp=tp, fp=len(pred-ref), fn=len(ref-pred), P=p, R=r,
                F1=2*tp/(len(ref)+len(pred)) if ref or pred else 0)

def labels(row, key, entity=False, adjust=True):
    tags = set(row[key].split())
    if entity:
        tags |= set(row[{"selected":"unlinked","rule":"rule_other","model":"model_other"}[key]].split())
    return canonical(row["id"], tags) if adjust else tags

def align(row):
    ref = labels(row,"selected")
    a,b = (labels(row,k) for k in ("first","second"))
    if row["first"] == row["second"]:
        return "一致" if a == ref else "一致后修订"
    if a == b == ref:
        return "规范后相同"
    if ref == a:
        return "采用第一轮"
    if ref == b:
        return "采用第二轮"
    return "另行修订"

def summary(rows, key="selected", entity=False, adjust=True):
    def collect(column):
        return {(r["id"],w) for r in rows for w in labels(r,column,entity,adjust)}
    gold,rule,model = (collect(col) for col in (key,"rule","model"))
    stats = {}
    for k in ['all','S','M','E','D']:
        def sub(a):
            return {pair for pair in a if k=='all' or pair[1][0]==k}
        a,b,c = map(sub,(gold,rule,model))
        stats[k] = dict(n=len(a),rule=score(a,b),llm=score(a,c),
                        overlap=dict(both=len(a&b&c),rule_only=len((a&b)-c),
                                     llm_only=len((a&c)-b),neither=len(a-(b|c))))
    return stats

def run():
    with (RES/'annotation.csv').open(encoding='utf8',newline='') as f:
        rows = list(csv.DictReader(f))
    assert [r["id"] for r in rows] == [f"Q{x:03d}" for x in range(1,121)]
    prior = {}
    for line in Path(__file__).with_name('reference.txt').read_text(encoding='utf8').splitlines():
        q,*tags = line.split()
        prior[q] = fmt(t[0]+norm(t[1:]) for t in tags if not t.startswith('-'))
    for r in rows:
        assert (r['sample']=='original') == (r['id'] in prior)
        assert r['note'] and r['reference']==fmt(labels(r,'selected'))
        assert r['mention_only']==fmt(labels(r,'selected',True)-labels(r,'selected'))
    orig = [dict(r,initial=prior[r['id']]) for r in rows if r['id'] in prior]
    added = [r for r in rows if r['id'] not in prior]
    disputes = [r for r in rows if r['first']!=r['second']]
    assert (len(orig),len(added),len(disputes)) == (36,84,68)
    baseline = summary(orig,"initial",adjust=False)
    full = summary(rows)
    ner = summary(rows,entity=True)
    counts = Counter(align(r) for r in disputes)
    return dict(n=len(rows), agreement=len(rows)-len(disputes), disputes=len(disputes),
                same_normalized=sum(labels(r,'first')==labels(r,'second') for r in rows),
                decisions=dict(counts), changes=[r["id"] for r in rows if align(r)=="一致后修订"],
                original=baseline, rechecked=summary(orig), added=summary(added),
                sensitivity={k:summary(rows,k)["all"] for k in ("first","second")},
                full=full, entities=ner, RE=full['all'], NER=ner['all'],
                disputed=summary(disputes)['all'], other=summary([r for r in rows if r not in disputes])['all'])

def predictions(rows, pred):
    """沿用已固定的文本标签，替换两种方法的预测以便重新抽取。"""
    assert set(pred["llm"]) == set(pred["rule"]) == {r["id"] for r in rows}
    for r in rows:
        for k,col in [("rule","rule"),("llm","model")]:
            items = pred[k][r["id"]]
            for flag, suffix in [(True,""),(False,"_other")]:
                r[col+suffix] = fmt(k+w for (k,w),v in items.items() if v["edge"] == flag)


def evaluate(pred=None, write=False):
    path = RES/'annotation.csv'
    with path.open(encoding='utf8',newline='') as f:
        rows = list(csv.DictReader(f))
    if pred is not None:
        assert write
        predictions(rows,pred)
        with path.open("w",encoding="utf8",newline="") as f:
            w = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    result = run()
    metrics = {"n":len(rows)}
    errors = {}
    for task in ["NER","RE"]:
        def collect(key):
            return {(r["id"],tag[0],tag[1:]) for r in rows for tag in labels(r,key,task=="NER")}
        # 第二次从公布的规范词列独立取参考集，检查与原词归并结果的一致性。
        gold = {(r["id"],v[0],v[1:]) for r in rows for k in
                (["reference","mention_only"] if task=="NER" else ["reference"]) for v in r[k].split()}
        assert gold == collect("selected")
        errors[task],metrics[task] = {},{}
        for method,col in [("rule","rule"),("llm","model")]:
            found = collect(col)
            errors[task][method] = dict(extra=sorted(map(list,found-gold)),missed=sorted(map(list,gold-found)))
            values = score(gold,found)
            assert values == result[task][method]
            metrics[task][method] = values
    for name, data in [("by_relation", result),("metrics",metrics),("errors",errors)]:
        target = RES/(name+".json")
        if write:
            save(target,data)
        else:
            assert read(target)==data, name
    return result


if __name__=="__main__":
    result = evaluate(write="--save" in sys.argv)
    print('Disputes',result["disputes"],result["decisions"])
    for name in ('NER','RE'):
        print(name,result[name])
    for key, stats in result["sensitivity"].items():
        print(key, stats["n"], [(stats[m]["tp"], round(100*stats[m]["F1"], 1)) for m in ("rule", "llm")])
    for name in ('original','rechecked','added','full'):
        s=result[name]
        for k,a in s.items():
            print(name,k,a['n'],[(a[m]['tp'],round(100*a[m]['F1'],1)) for m in ('rule','llm')])
