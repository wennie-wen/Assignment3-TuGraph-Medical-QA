"""读取本次实验统计，绘制系统结构、抽取对照与问答结果。"""

from pathlib import Path
import os, json, csv
import numpy as np
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Circle, Rectangle
from matplotlib import font_manager

here = Path(__file__).resolve().parent
out = here.parents[1] / "images" / "charts"
out.mkdir(exist_ok=True)
ch = next(
    (
        s
        for s in ["Microsoft YaHei", "Noto Sans CJK SC", "Noto Sans CJK JP", "SimHei"]
        if s in {f.name for f in font_manager.fontManager.ttflist}
    ),
    None,
)
if not ch:
    raise RuntimeError("Install Noto Sans CJK SC or Microsoft YaHei")
latin = "Arial" if "Arial" in {f.name for f in font_manager.fontManager.ttflist} else "DejaVu Sans"
mpl.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": [latin, ch, "DejaVu Sans"],
        "pdf.fonttype": 42,
        "svg.fonttype": "none",
        "font.size": 11,
        "axes.linewidth": 0.75,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
    }
)
ink, teal, orange, blue = "#102C43", "#006C65", "#AF4114", "#20548B"
width = 168 / 25.4 * 72


def canvas(h):
    fig = plt.figure(figsize=(width / 72, h / 72), dpi=300, facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(h, 0))
    ax.set_axis_off()
    return fig, ax


def text(x, y, s, c=ink, fs=11, align="center", bold=True):
    s = str(s)
    return ax.text(
        x,
        y,
        s,
        ha=align,
        va="center",
        fontsize=fs,
        color=c,
        fontfamily=latin if s.isascii() else ch,
        zorder=5,
        fontweight="bold" if bold else "normal",
        linespacing=1.2,
    )


def export(name):
    fig.canvas.draw()
    if os.getenv("FIGURE_QA"):
        from audit_panel_alignment import require_matplotlib_panel_alignment

        require_matplotlib_panel_alignment(
            fig, json_out=out / (name + ".alignment.json"), strict=True
        )
        fig.savefig(
            out / (name + ".tiff"),
            dpi=600,
            facecolor="white",
            pil_kwargs={"compression": "tiff_lzw"},
        )
    if os.getenv("FIGURE_QA"):
        fig.savefig(out / (name + ".svg"), facecolor="white")
    if os.getenv("FIGURE_QA"):
        fig.savefig(out / (name + ".pdf"), facecolor="white")
    fig.savefig(out / (name + ".png"), dpi=600, facecolor="white")
    plt.close(fig)


# 数据坐标按印刷点（pt）定义，各子图的文字基线在同一画布上对齐。
import math

navy = "#132E47"
turquoise = "#007969"
amber = "#BD480E"
indigo = "#4855A0"
steel = "#376793"
mild = "#BCD3E4"
edge = "#C5D6E3"


def line(x1, y1, x2, y2, c=navy, lw=1.0, z=1, ls="-"):
    ax.plot([x1, x2], [y1, y2], color=c, lw=lw, solid_capstyle="round", zorder=z, ls=ls)


def circle(x, y, r, c, stroke="white", lw=0.9, z=3):
    ax.add_patch(Circle((x, y), r, facecolor=c, edgecolor=stroke, lw=lw, zorder=z))


def box(x, y, w, h, c, z=2):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=c, ec="none", zorder=z))


from source import RES, read
from matplotlib.patches import FancyBboxPatch


def arrow(x, y, u, v, c=steel):
    ax.add_patch(
        FancyArrowPatch(
            (x, y),
            (u, v),
            color=c,
            arrowstyle="-|>",
            linewidth=1.35,
            mutation_scale=10,
            shrinkA=0,
            shrinkB=0,
            zorder=2,
        )
    )


def node(x, y, w, s, c, light=False):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            29,
            boxstyle="round,pad=0,rounding_size=4",
            facecolor=("white" if light else c),
            edgecolor=c,
            lw=1.15,
        )
    )
    text(x + w / 2, y + 14.5, s, c if light else "white", 10.6)


fig, ax = canvas(178)
for i, (name, items, col) in enumerate(
    [
        ("离线建图", ["脱敏问答", "DeepSeek 抽取", "原文复核", "导入图谱"], teal),
        ("在线问答", ["中文问题", "DeepSeek 生成", "只读校验", "查询图谱"], blue),
    ]
):
    y = 22 + 58 * i
    text(4, y - 10, "0" + str(i + 1), col, 12, "left")
    text(26, y - 10, name, navy, 11.5, "left")
    text(
        114,
        y - 10,
        ["本地保存问答编号、原文位置与标准名称", "返回命中名称和来源编号，按模板组织回答"][i],
        col,
        10.3,
        "left",
        False,
    )
    loc = [4, 115, 251, 367]
    ws = [86, 111, 91, 104]
    for j, (x, w, s) in enumerate(zip(loc, ws, items)):
        node(x, y, w, s, col, j != 1)
        if j:
            arrow(loc[j - 1] + ws[j - 1] + 2, y + 14.5, x - 2, y + 14.5, col)
line(4, 121, 471, 121, edge)
text(4, 137, "本地部署", ink, 10.6, "left")
text(72, 137, "FastAPI 8000", navy, 10, "left")
arrow(148, 137, 173, 137, teal)
text(182, 137, "Python REST 7070", navy, 10, "left")
arrow(281, 137, 306, 137, teal)
text(315, 137, "TuGraph / medical", teal, 10.5, "left")
text(4, 161, "远端方案", ink, 10.6, "left")
text(72, 161, "本地客户端", navy, 10, "left")
arrow(148, 161, 173, 161, blue)
text(182, 161, "SSH 加密隧道", navy, 10, "left")
arrow(281, 161, 306, 161, blue)
text(315, 161, "远端回环地址 7070", blue, 10.5, "left")
export("architecture")

stats = read(RES / "by_relation.json")
methods = [("rule", "词典规则", blue), ("llm", "DeepSeek", orange)]

def legend():
    for (key, name, color),x in zip(methods,[151,264]):
        circle(x,11,4.5,color)
        text(x+10,11,name,color,11,"left")


# 同一范围的百分比轴。数字均在点外，窄间隔也能读出两组差值。
fig, ax = canvas(202)
legend()
for i,(k,title) in enumerate([("NER","实体识别"),("RE","关系抽取")]):
    dx = i*240
    x0 = dx+72
    a = stats[k]
    text(dx+117,37, f"{title}　{a['n']} 项", navy,12)
    for tick in (40,60,80):
        x = x0+(tick-40)*3.15
        line(x,55,x,167,edge,.8)
        text(x,183,f"{tick}%",ink,10)
    for j,(key,label) in enumerate([("P","精确率"),("R","召回率"),("F1","F1")]):
        y=70+j*40
        text(dx+42,y,label,navy,10.8,"right")
        aa,bb=[a[m][key]*100 for m,_,_ in methods]
        xa,xb=[x0+(v-40)*3.15 for v in (aa,bb)]
        line(xa,y,xb,y,steel,1.35)
        for x,v,c,side in [(xa,aa,blue,-1 if aa<bb else 1),(xb,bb,orange,1 if aa<bb else -1)]:
            circle(x,y,4.6,c)
            text(x+side*6.5,y,f"{v:.1f}",c,10.6,"left" if side==1 else "right")
line(235,27,235,193,edge,.8)
export("extraction")

edges = read(RES / "edges.json")
fig, ax = canvas(176)
cols = [("S", "症状", teal), ("E", "检查", blue), ("M", "药名", orange), ("D", "关联疾病", indigo)]
for j, (k, s, c) in enumerate(cols):
    y = 22 + 43 * j
    select = [e for e in edges if e["topic"] == "高血压" and e["type"] == k]
    sel = next(e for e in select if e["target"] == ["头晕", "血压测定", "维生素C", "糖尿病"][j])
    line(85, 88, 119, 88, steel, 1.3)
    line(119, 22, 119, 151, steel, 1.3)
    arrow(119, y, 217, y, c)
    box(130, y - 11, 75, 22, "white", 3)
    text(167, y, s, c, 10.7)
    node(220, y - 14.5, 98, sel["target"], c, True)
    text(332, y - 6, "  ".join(sel["qa_id"].split("|")), c, 10.6, "left")
    text(332, y + 9, f"{sel['support']} 条问答", ink, 9.7, "left", False)
node(4, 73.5, 84, "高血压", navy)
text(46, 60, "疾病主题", navy, 10.6)
export("example")

# 四类关系按同一条零起点坐标轴比较，数字为微平均 F1。
fig,ax=canvas(214)
legend()
x0=105
for v in (0,20,40,60,80,100):
    x=x0+v*3.47
    line(x,31,x,188,edge,.8)
    text(x,202,f"{v}%",ink,10)
for j,(kind,name) in enumerate(zip("SMED",["症状","药品","检查","疾病关联"])):
    y=50+j*39
    s=stats["full"][kind]
    text(95,y,f"{name}（{s['n']}）",navy,10.7,"right")
    for (m,_,c),dy in zip(methods,[-7.5,7.5]):
        val=s[m]["F1"]*100
        end=x0+3.47*val
        box(x0,y+dy-5,end-x0,10,c)
        text(end+5,y+dy,f"{val:.1f}",c,10.2,"left")
export("by_relation")
