"""仅使用 DeepSeek 官方 API。凭据只在进程内读取。"""

import time, os, getpass, json, hashlib, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from source import DATA, read, save

MODEL = "deepseek-flash"
URL = "https://api.deepseek.com/chat/completions"


def secret():
    return (
        os.environ.get("DEEPSEEK_API_KEY") or getpass.getpass("API credential (hidden): ").strip()
    )


def infer(key, sys, examples, cache=False):
    req = dict(
        model=MODEL,
        thinking={"type": "disabled"},
        temperature=0,
        max_tokens=3600,
        messages=[
            {"role": "system", "content": sys},
            {"role": "user", "content": json.dumps(examples, ensure_ascii=False)},
        ],
        response_format={"type": "json_object"},
    )
    data = json.dumps(req, ensure_ascii=False).encode()
    path = DATA / ("batch-" + hashlib.sha256(data).hexdigest() + ".json")
    if cache and path.exists():
        return read(path)
    for attempt in range(3):
        try:
            r = urllib.request.Request(
                URL,
                data=data,
                headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
            )
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                r, timeout=95
            ) as f:
                res = json.load(f)
            rows = json.loads(res["choices"][0]["message"]["content"])["rows"]
            assert sorted(i[0] for i in rows) == sorted(i[0] for i in examples)
            out = dict(rows=rows, tokens=res["usage"]["total_tokens"], model=res["model"])
            if cache:
                save(path, out)
            return out
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 402, 403, 404):
                raise RuntimeError("DeepSeek HTTP " + str(e.code)) from None
        except (ValueError, KeyError, IndexError, AssertionError, TimeoutError, OSError):
            pass
        time.sleep(2**attempt)
    raise RuntimeError("DeepSeek batch failed. Rerun to retry uncached batches.")


def batches(key, prompt, rows, n=8):
    chunks = [rows[i : i + n] for i in range(0, len(rows), n)]
    with ThreadPoolExecutor(4) as pool:
        out = list(pool.map(lambda chunk: infer(key, prompt, chunk, True), chunks))
    info = dict(
        model=sorted({x["model"] for x in out}),
        batches=len(out),
        tokens=sum(x["tokens"] for x in out),
    )
    print(info, flush=True)
    return dict(row for part in out for row in part["rows"]), info
