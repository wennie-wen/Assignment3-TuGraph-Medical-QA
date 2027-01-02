"""抽取对照、规范化、证据融合与离线 CSV 导出。"""

import csv, re
from collections import Counter, defaultdict
from source import topics, DATA, RES, read, save

LABEL = {"S": "Symptom", "M": "Drug", "E": "Examination", "D": "Disease"}
REL = {"S": "HAS_SYMPTOM", "M": "MENTIONS_DRUG", "E": "MENTIONS_EXAM", "D": "ASSOCIATED_WITH"}
ALIAS = {
    "脑梗": "脑梗死",
    "脑梗塞": "脑梗死",
    "头疼": "头痛",
    "发烧": "发热",
    "肝功": "肝功能",
    "测量血压": "血压测定",
    "测血压": "血压测定",
    "血压仪测定": "血压测定",
    "测定两次血压": "血压测定",
    "血压": "血压测定",
    "睡不好": "睡眠不好",
    "关节疼": "关节痛",
    "VC": "维生素C",
    "维生素c": "维生素C",
    "ogtt实验": "OGTT",
    "B超检查": "B超",
    "脑部ct": "脑部CT",
    "阿斯匹林": "阿司匹林",
    "十二指肠有点溃疡": "十二指肠溃疡",
    "血中尿素氮": "尿素氮",
    "血中的尿素氮": "尿素氮",
    "c反映蛋白": "C反映蛋白",
    "眼皮肿": "眼皮水肿",
    "腹部积水": "腹水",
    "肝腹水": "腹水",
    "腹水症状": "腹水",
    "反胃酸": "反酸",
    "烧心似的感觉": "烧心",
    "脚很痛": "脚痛",
    "全身无力": "浑身无力",
    "浑身乏力": "乏力",
    "咳白痰": "咳嗽白痰",
    "咳": "咳嗽",
    "脑代一弯一弯的疼": "脑袋神经疼",
    "晕倒了": "晕倒",
    "走路不太顺": "走路不稳",
    "化验尿酸": "尿酸测定",
    "疼痛": "疼痛",
    "膝关节有些疼痛": "膝关节痛",
    "膝盖疼": "膝关节痛",
    "乙肝功能五项": "乙肝五项",
    "乙肝功表面抗体": "乙肝表面抗体",
}


def norm(s):
    return "OGTT" if s.casefold() == "ogtt" else ALIAS.get(s, s)


LEX = {
    "D": topics
    + "脑梗塞 脑梗死 肝癌 胃癌 心脏病 冠心病 高血脂 肠炎 肺炎 肾炎 贫血 食管炎 支气管炎 病毒性肝炎 心肌梗塞 十二指肠溃疡".split(),
    "S": "头痛 头疼 头晕 恶心 干呕 呕吐 咳嗽 咳 痰多 白痰 发热 发烧 高烧 腹痛 腹胀 胃痛 腹泻 腹水 胃胀 反酸 烧心 嗳气 便秘 鼻塞 无力 乏力 水肿 失眠 心慌 胸闷 口渴 多饮 多食 多尿 体重减轻 抽搐 呼吸困难 流鼻涕 关节痛 关节疼 肌肉酸痛 疼痛 黄疸 食欲不振 口干 口苦 上腹疼痛".split(),
    "E": "血糖 空腹血糖 糖化血红蛋白 血常规 血压 测血压 测量血压 血压测定 血脂 肝功 肝功能 肾功能 转氨酶 胃镜 肠镜 心电图 脑电图 B超 彩超 CT 磁共振 胸片 乙肝五项 乙肝表面抗体 乙肝核心抗体 乙肝表面抗原 体温 尿酸 血尿酸 OGTT".split(),
    "M": "胰岛素 二甲双胍 硝苯地平 卡托普利 阿司匹林 奥美拉唑 兰索拉唑 雷贝拉唑 阿莫西林 克拉霉素 维生素C 叶酸 苯妥英钠 卡马西平 丙戊酸钠 干扰素 非布司他 秋水仙碱 布洛芬 对乙酰氨基酚 氯沙坦".split(),
}
words = {w.casefold(): k for k, l in LEX.items() for w in l}
pattern = re.compile("|".join(map(re.escape, sorted(words, key=len, reverse=True))), re.I)


def rules(row):
    for f in ["title", "ask", "answer"]:
        s = row[f]
        for m in pattern.finditer(s):
            w = m[0]
            k = words[w.casefold()]
            pre = s[max(0, m.start() - 8) : m.start()]
            if w == "血压" and not re.search("测|量|检|查", pre):
                continue
            neg = re.search(r"(没有|无|未|不会|不伴|可能|假如|担心|会不会)[^,。?、]{0,5}$", pre)
            ok = not neg and (
                k in "ME" or f != "answer" or k == "D" and re.search("合并|并发|发展为|引起", pre)
            )
            yield k, w, int(bool(ok))


def validate(x, items):
    out = {}
    for k, w, flag in items:
        if k not in LABEL or not re.fullmatch("[a-zA-Z一-龥]{1,24}", w) or flag not in (0, 1):
            continue
        if norm(w) == norm(x["topic"]) or k == "D" and x["topic"] in w:
            continue
        for f in ("ask", "title", "answer"):
            m = re.search(("(?<!高)(?<!低)" if w == "血压" else "") + re.escape(w), x[f])
            if not m:
                continue
            name = norm(w)
            value = dict(
                field=f, start=m.start(), surface=w, edge=bool(flag and (k != "S" or f != "answer"))
            )
            if (k, name) not in out or value["edge"]:
                out[k, name] = value
            break
    return out


# 单次文本复核只影响最终入库，两个抽取器的评分在此之前冻结。
EXCLUDE = {
    "M": set(
        "白茶 中药 西药 降糖药 蜂蜜 鱼汤 鱼肉 法莫替 疫苗 维丙肝 半边莲 玉米须 五味子 灵芝 胎盘 氨基酸 苯妥英钠卡 马西平 加黄敏胶囊 阿疏风驱毒胶囊 甘康 感冒药".split()
    ),
    "S": set(
        "疼 乙肝五项 表面抗体是加号 阳性 化疗 复检病毒量都为阴性 脾厚高值 右肝叶有囊肿 门筋脉约 肝副水 在生结节 肝硬化晚期 转氨酶过高 感冒 感冒咳发烧干呕 感冒咳嗽 脑梗的症状不是很严重 症状比较轻微 脑代右侧会一弯一弯的疼 走路的时候都没有办法动".split()
    ),
    "E": set("排片 乙肝二五项 肝功胆碱酯酶 DNA 复检 丙肝HCV 谷丙转氨 化验 C反映蛋白".split()),
    "D": set("乳腺摘除 乳腺癌 慢性丙型肝炎 脾肿大 腹水 大三阳 痛风性关节炎".split()),
}
OMIT = {
    "Q022": ["结肠炎"],
    "Q023": ["胃癌"],
    "Q034": ["肠炎"],
    "Q096": ["高血压"],
    "Q109": ["睡眠不好"],
    "Q116": ["高血压"],
}


def export(edges):
    schema = []
    files = []

    def props(names):
        return [
            dict(name=x, type="INT32" if x == "support" else "STRING", optional=False)
            for x in names
        ]

    def output(l, columns, rows, **kw):
        with (DATA / (l + ".csv")).open("w", newline="", encoding="utf8") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)
        files.append(dict(path=l + ".csv", format="CSV", label=l, header=0, columns=columns, **kw))

    counts = {}
    ids = {}
    for k, l in LABEL.items():
        names = sorted(
            {e["target"] for e in edges if e["type"] == k}
            | ({norm(x) for x in topics} if k == "D" else set())
        )
        ids[k] = {n: k + "%03d" % i for i, n in enumerate(names, 1)}
        fields = ["id", "name", "description"]
        counts[l] = len(names)
        schema.append(dict(label=l, type="VERTEX", primary="id", properties=props(fields)))
        output(l, fields, [[idx, n, "课堂语料"] for n, idx in ids[k].items()])
    for k, r in REL.items():
        fields = ["qa_id", "support", "scope"]
        l = LABEL[k]
        schema.append(
            dict(label=r, type="EDGE", constraints=[["Disease", l]], properties=props(fields))
        )
        rows = [
            [ids["D"][e["topic"]], ids[k][e["target"]], e["qa_id"], e["support"], "case_specific"]
            for e in edges
            if e["type"] == k
        ]
        output(r, ["SRC_ID", "DST_ID"] + fields, rows, SRC_ID="Disease", DST_ID=l)
        counts[r] = len(rows)
    save(DATA / "import.json", dict(schema=schema, files=files))
    return counts


def run():
    dialogs = {x["id"]: x for x in read(DATA / "dialogs.json")}
    raw = read(DATA / "extraction.json")
    pred = {
        m: {i: validate(x, rules(x) if m == "rule" else raw[i]) for i, x in dialogs.items()}
        for m in ["rule", "llm"]
    }
    from annotation import evaluate
    metrics = evaluate(pred,write=True)
    print(metrics["NER"], metrics["RE"])
    evidence = defaultdict(dict)
    kept = removed = 0
    for i, row in pred["llm"].items():
        x = dialogs[i]
        for (k, w), v in row.items():
            if not v["edge"]:
                continue
            if w in EXCLUDE[k] or w in OMIT.get(i, []):
                removed += 1
                continue
            assert x[v["field"]][v["start"] :].startswith(v["surface"])
            evidence[norm(x["topic"]), k, w][i] = v
            kept += 1
    edges = [
        dict(topic=d, type=k, target=w, qa_id="|".join(ids), support=len(ids))
        for (d, k, w), ids in sorted(evidence.items())
    ]
    save(DATA / "spans.json", [evidence[key] for key in sorted(evidence)])
    save(RES / "edges.json", edges)
    counts = export(edges)
    stat = dict(
        counts=counts,
        pre_review=kept + removed,
        removed=removed,
        mentions=kept,
        edges=len(edges),
        covered=len(set().union(*evidence.values())),
        multi=sum(e["support"] > 1 for e in edges),
        max_support=max(e["support"] for e in edges),
        nodes=sum(counts[l] for l in LABEL.values()),
    )
    save(RES / "graph.json", stat)
    print(stat)


if __name__ == "__main__":
    run()
