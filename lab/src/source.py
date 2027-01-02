"""公开的四列问答 CSV → 分层抽样的脱敏文本。"""

import csv, json, hashlib, random, re, unicodedata, urllib.request, urllib.parse
from pathlib import Path
from collections import Counter

LAB = Path(__file__).resolve().parents[1]
DATA = LAB / "private"
RES = LAB / "results"
DATA.mkdir(exist_ok=True)
RES.mkdir(exist_ok=True)
SHA = "133e5f7e9a3255468375c258381d131b1dc0a4fff6d431cbe743884139b1eb25"
URL = (
    "https://raw.githubusercontent.com/Toyhom/Chinese-medical-dialogue-data/26724a4357fcd142f0cab81188cacf1a2dd8a827/"
    + urllib.parse.quote("样例_内科5000-6000.csv")
)
topics = [
    "高血压",
    "糖尿病",
    "胃炎",
    "胃溃疡",
    "乙肝",
    "丙肝",
    "肝硬化",
    "脂肪肝",
    "癫痫",
    "脑梗",
    "感冒",
    "痛风",
]


def save(p, x):
    p.write_text(json.dumps(x, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def tidy(t):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", t)).strip()


def anonymize(t):
    t = re.sub(
        "甘肃|中学体育老师|常年三班倒的工人|三班倒|单位|我是一位|中年男性|上学的时候|社区|所在地|老家",
        "×",
        t,
    )
    t = re.sub(r"(?:https?://|www\.)\S+|[\w.+-]+@[\w.-]+", "", t)
    t = re.sub(
        r"[0-9.年月日时分秒/-]*\d+(?:[.年月日时分秒/-]\d*)*(?:周岁|岁|个月|天|周|年)?", "×", t
    )
    t = re.sub(r"[一二三四五六七八九十百两]+(?:周岁|岁)", "×岁", t)
    t = re.sub(r"[×]{2,}", "×", t)
    return t


def prepare():
    raw = DATA / "sample.csv"
    if not raw.exists():
        with urllib.request.urlopen(URL, timeout=120) as f:
            raw.write_bytes(f.read())
    blob = raw.read_bytes()
    assert hashlib.sha256(blob).hexdigest() == SHA
    rows = list(csv.DictReader(blob.decode("gb18030").splitlines()))
    assert list(rows[0]) == ["department", "title", "ask", "answer"]
    usable = []
    seen = set()
    bad = dup = excluded = 0
    for pos, x in enumerate(rows, 2):
        d, t, q, a = [tidy(x[n]) for n in ("department", "title", "ask", "answer")]
        if not all((d, t, q, a)):
            bad += 1
            continue
        if (q, a) in seen:
            dup += 1
            continue
        seen.add((q, a))
        if re.search(
            r"电话|号码|地址|联系|身份证|邮箱|微信|QQ|[0-9]{6}|[市县区镇村路街省院]医院|(?<!到)(?<!去)(?<!在)(?<!向)(?<!来)(?<!往)(?<!进)(?<!请)(?<!的)医院|门诊部|我叫|姓名|先生|女士|主任|大夫您好|[张王刘李陈赵孙吴]医生|网址|@|http|岁半|孩子|宝宝|儿子|女儿|小孩|婴儿|幼儿|男童|女童|学生|小儿|儿童|(?:^|\D)(?:[1-9]|1[0-7])岁",
            t + q + a,
            re.I,
        ):
            excluded += 1
            continue
        if len(q) < 10 or len(a) < 12 or len(t) > 38:
            continue
        usable.append((pos, d, anonymize(t), anonymize(q[:80]), anonymize(a[:110])))
    rng = random.Random(42)
    chosen = []
    taken = set()
    bins = {}
    for disease in topics:
        pool = [v for v in usable if disease in v[2] and v[0] not in taken]
        bins[disease] = len(pool)
        rng.shuffle(pool)
        # 优先覆盖含症状、药名或检查的文本，抽样不用于估计疾病发生率。
        groups = [
            "头晕|头痛|疼|痛|恶心|乏力|呕吐|反酸|发热|咳嗽|多饮|抽搐|发烧|失眠|心慌|胸闷|腹胀|体重|无力|不舒服|烧心|发作",
            "片|胶囊|颗粒|胰岛素|他汀|洛尔|西林|拉唑|平片|霉素|韦|双胍|地平|阿司匹林|沙坦|素|唑",
            "CT|B超|彩超|血常规|血压计|胃镜|磁共振|血糖|心电图|脑电图|肝功能|核酸|化验|检查|病毒量",
        ]
        picks = []
        for key in groups:
            hit = [v for v in pool if v not in picks and re.search(key, v[3] + v[4], re.I)]
            picks += hit[:3]
        picks += [v for v in pool if v not in picks][: 10 - len(picks)]
        if len(picks) != 10:
            raise ValueError((disease, len(picks)))
        for pos, dept, title, ask, answer in picks:
            taken.add(pos)
            chosen.append(
                dict(
                    id="Q%03d" % (len(chosen) + 1),
                    row=pos,
                    dept=dept,
                    topic=disease,
                    title=title,
                    ask=ask,
                    answer=answer,
                )
            )
    assert len(taken) == len(chosen) == 120
    save(DATA / "dialogs.json", chosen)
    stats = dict(
        rows=len(rows),
        invalid=bad,
        duplicates=dup,
        unique=len(seen),
        screened_out=excluded,
        eligible=len(usable),
        pool_by_topic=bins,
        selected=len(chosen),
        departments=dict(Counter(v["dept"] for v in chosen)),
    )
    save(RES / "sample.json", stats)
    print(stats)


if __name__ == "__main__":
    prepare()
