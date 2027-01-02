"""仅监听回环地址。模型模式只发送非个人化的课堂查询。"""

import re, sys, os, uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from typing import Literal
from source import RES, read
from query import template, parse, rule, prompt, STOP
from model import infer, secret
from database import Graph

app = FastAPI(title="医疗对话图谱", version="1.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
db = key = None


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=64)
    mode: Literal["schema", "rule"] = "rule"


class Disease(BaseModel):
    name: str = Field(pattern=r"^[一-龥a-zA-Z]{1,20}$")


@app.get("/")
def home():
    return FileResponse(RES.parent / "src" / "index.html")


@app.get("/health")
def health():
    return dict(
        nodes=db.query("MATCH (n) RETURN count(n)")[0][0],
        edges=db.query("MATCH ()-[r]->() RETURN count(r)")[0][0],
        model=bool(key),
        graph="medical",
    )


@app.get("/api/records")
def records():
    data = {
        k: read(RES / (k + ".json"))
        for k in [
            "sample",
            "graph",
            "by_relation",
            "comparison",
            "verified",
            "extraction_run",
            "generation_run",
        ]
    }
    runs = read(RES / "runs.json")
    questions = read(RES / "questions.json")
    data["examples"] = [
        dict(q=x["q"], id=x["id"], modes={m: v[i] for m, v in runs.items()})
        for i, x in enumerate(questions)
    ]
    data["prompt"] = prompt()
    data["supplement"] = read(RES / "supplement.json")
    data["extra_usage"] = read(RES / "extra_usage.json")
    return data


def answer(query, q):
    if query == STOP:
        why = (
            "图中没有建立疾病与科室的关系。"
            if "科" in q
            else "当前仅支持查询语料中的症状、药名、检查和关联疾病。"
        )
        return dict(status="范围外", text=why + "本次未访问数据库。", query="", rows=[])
    parsed = parse(query)
    if not parsed:
        return dict(
            status="未通过校验", text="未能生成符合图结构的单跳只读查询。", query="", rows=[]
        )
    k, v, reverse = parsed
    safe = template(*parsed)
    rows = sorted(db.query(safe))
    if not rows:
        return dict(
            status="无记录",
            text="本图未收录符合条件的记录，无法据此判断医学关系。",
            query=safe,
            rows=[],
        )
    names = "、".join(x[0] for x in rows)
    phrases = {
        "S": "记录的症状有",
        "E": "提到的检查有",
        "M": "讨论的药名有",
        "D": "关联的其他疾病有",
    }
    line = (f"提到“{v}”的疾病主题有" if reverse else f"“{v}”问答中" + phrases[k]) + names + "。"
    return dict(status="查询成功", text=line, query=safe, rows=rows)


@app.post("/api/disease/symptoms")
def symptoms(x: Disease):
    return answer(template("S", x.name), x.name)


@app.post("/api/ask")
def ask(x: Question):
    q = x.question.strip()
    if not re.fullmatch("[一-龥A-Za-z ，。？！、“”「」,?！!]{1,64}", q) or re.search(
        "我|先生|女士|姓名|地址|电话|住址|患者叫|邮箱|身份证|微信|密码|密钥", q
    ):
        raise HTTPException(400, "仅接受不含个人信息的简短中文检索问句。")
    if x.mode == "rule":
        return answer(rule(q), q)
    if not key:
        raise HTTPException(503, "未配置 DeepSeek，当前可用规则模式。")
    try:
        query = infer(key, prompt(), [["X", q]])["rows"][0][1]
    except Exception:
        raise HTTPException(502, "生成失败，请稍后再试。") from None
    return answer(query, q)


if __name__ == "__main__":
    if "--rules-only" not in sys.argv:
        key = secret()
    db = Graph()
    uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)
