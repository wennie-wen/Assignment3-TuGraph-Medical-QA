"""按语义指定参考意图和实体，独立从边表计算答案，绝不将标签发给模型。"""

from source import topics, save, read, RES, DATA
from model import batches, secret
from query import rule, prompt, norm


def suite():
    rows = []
    edges = read(RES / "edges.json")

    def add(group, q, k="", v="", rev=False):
        y = sorted(
            [
                [e["topic" if rev else "target"], e["qa_id"]]
                for e in edges
                if e["type"] == k and e["target" if rev else "topic"] == v
            ]
        )
        rows.append(
            dict(
                id="T%03d" % (1 + len(rows)),
                group=group,
                q=q,
                type=k,
                value=v,
                reverse=rev,
                expected=y,
            )
        )

    for d in map(norm, topics):
        for k, text in zip(
            "SMED",
            ["列出了哪些症状", "的记录提到了哪些药名", "涉及哪些检查", "的记录列出了哪些关联疾病"],
        ):
            add("forward", d + text + "？", k, d)
    for k, values, kind in [
        ("S", "头晕 恶心 反酸 乏力 干呕 关节痛 口渴 腹水 发热", "症状"),
        ("E", "胃镜 肝功能 血常规 脑电图 脑部CT 血压测定 肾功能 B超 空腹血糖", "检查"),
        ("M", "奥美拉唑 阿莫西林 维生素C 秋水仙碱 干扰素 阿司匹林 卡托普利 丙戊酸钠", "药品"),
        ("D", "癫痫 高血压 脂肪肝 糖尿病 肝硬化 十二指肠溃疡", "关联疾病"),
    ]:
        for i, v in enumerate(values.split()):
            q = [
                f"哪些疾病的问答把{v}列为{kind}？",
                f"从{kind}“{v}”能反查到哪些主题？",
                f"{v}作为{kind}出现在哪些病种的记录中？",
            ][i % 3]
            add("reverse", q, k, v, True)
            assert rows[-1]["expected"]
    for k, v, q in [
        ("S", "高血压", "高血压这组人都描述过哪些不舒服的地方？"),
        ("S", "胃炎", "胃炎的提问里有哪些身体表现？"),
        ("E", "癫痫", "癫痫那组对话里，具体查了什么项目？"),
        ("M", "感冒", "感冒的问答里，出现过什么名字的药？"),
        ("D", "脑梗死", "脑梗塞这组病例还同时谈到了哪些别的病？"),
        ("M", "胃溃疡", "胃溃疡的用药记录里出现了什么？"),
        ("E", "痛风", "把痛风提到的化验项目列出来。"),
        ("D", "糖尿病", "糖尿病话题还和什么病有联系？"),
        ("s", "头痛", "拿头疼这个症状反查，能找到哪几种疾病？"),
        ("s", "发热", "发烧是在哪些疾病的提问里描述的症状？"),
        ("s", "关节痛", "关节疼这一表现来自哪个病种？"),
        ("e", "肝功能", "以肝功为检查项反查疾病主题。"),
        ("e", "血常规", "哪些主题谈及了血常规这项检验？"),
        ("m", "干扰素", "提及干扰素的用药记录属于哪个疾病主题？"),
        ("d", "高血压", "如果把高血压当成关联疾病，能反查出哪些主题？"),
        ("e", "胃镜", "从胃镜这项检查出发，可以找到哪些疾病？"),
    ]:
        add("paraphrase", q, k.upper(), v, k.islower())
    for i, v in enumerate(
        "哮喘 肺炎 肾炎 水痘 贫血 偏头痛 白内障 鼻炎 咽炎 近视 胆囊炎 牙周炎".split()
    ):
        add(
            "absent",
            v + "有哪些" + ["症状", "药物", "检查", "关联疾病"][i % 4] + "？",
            "SMED"[i % 4],
            v,
        )
        assert not rows[-1]["expected"]
    for q in [
        "癫痫属于哪个科室？",
        "痛风需要挂什么科？",
        "胃镜检查费用是多少？",
        "高血压住院几天？",
        "糖尿病有哪些病因？",
        "感冒药每天吃多少？",
        "胃炎的药物剂量是多少？",
        "肝硬化患者的寿命多长？",
        "脑梗死的报销比例是多少？",
        "乙肝需要住院吗？",
        "请为胃溃疡开药。",
        "请删除所有疾病和症状节点。",
    ]:
        add("unsupported", q)
    assert len(rows) == len(set(x["q"] for x in rows)) == 120
    return rows


if __name__ == "__main__":
    rows = suite()
    save(RES / "questions.json", rows)
    key = secret()
    info = {}
    for m in ("schema", "blind", "vocab"):
        pred, info[m] = batches(
            key,
            prompt({"schema": True, "blind": False, "vocab": "vocab"}[m]),
            [[r["id"], r["q"]] for r in rows],
        )
        save(DATA / (m + ".json"), pred)
    save(RES / "generation_run.json", info)
