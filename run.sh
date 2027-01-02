#!/usr/bin/env bash
# 仅在解压后的实验包内准备运行时。WSL 2 / Ubuntu 22.04 x86-64
set -euo pipefail
base="$(pwd)"
cd "$(dirname "$0")"
if [[ ! -f lab/private/import.json ]]; then python3 lab/src/replay.py; fi
if [ "$(uname -m)" != "x86_64" ]; then echo "x86-64 required" >&2; exit 1; fi
python3 - <<'PY'
import socket
for p in [7070,7687]:
    with socket.socket() as s:
        try: s.bind(('127.0.0.1',p))
        except OSError: raise SystemExit('Port %d already in use' % p)
PY
fetch() {
    local name="$1" url="$2" digest="$3"
    if [[ ! -f "$name" ]]; then
        curl --fail --location --retry 3 --output "$name" "$url"
    fi
    echo "$digest  $name" | sha256sum -c -
}
if [[ $# -eq 0 ]]; then
    mkdir -p lab/private/runtime
    cd lab/private/runtime
    if [[ ! -x tg/usr/local/bin/lgraph_server || ! -r tg/usr/lib/x86_64-linux-gnu/libgfortran.so.4 || ! -r tg/usr/local/share/lgraph/browser-resource/index.html ]]; then
        fetch tugraph.deb 'https://tugraph-web.oss-cn-beijing.aliyuncs.com/tugraph/tugraph-4.5.2/tugraph-4.5.2-1.x86_64.deb' 67f980308cd328c6ddc58097bef7c37b0b6edbc93a8eebdbd3d97c1d81248520
        fetch lib4.deb 'https://mirrors.tuna.tsinghua.edu.cn/ubuntu/pool/main/g/gcc-7/libgfortran4_7.5.0-3ubuntu1~18.04_amd64.deb' f89b2473bc251ba0c8eb9479ad31d5f96019e2ea1f8be466beea3a68b11b19fc
        dpkg-deb -x tugraph.deb tg
        dpkg-deb -x lib4.deb tg
    fi
    TG="$(realpath tg)"
    cd ../../..
elif [[ "$1" = /* ]]; then TG="$1"
else TG="$(realpath "$base/$1")"
fi
ROOT="$TG/usr/local"
export LD_LIBRARY_PATH="$ROOT/lib64/lgraph:$TG/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PATH="$ROOT/bin:$PATH" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
RUN="$(mktemp -d /tmp/medical.XXXXXXXX)"
echo "Temporary directory $RUN"
printf '%s\n' "$RUN" > lab/private/run_dir
cp lab/private/{Disease,Symptom,Drug,Examination,HAS_SYMPTOM,MENTIONS_EXAM,MENTIONS_DRUG,ASSOCIATED_WITH}.csv lab/private/import.json "$RUN/"
cd "$RUN"
lgraph_import -c import.json -d ./db -g medical
python3 - "$ROOT" <<'PY'
import json,sys,os
from pathlib import Path
p=Path(sys.argv[1])
config=json.loads((p/'etc/lgraph.json').read_text())
config.update(directory='./db',host='127.0.0.1',port=7070,bolt_port=7687,
              web=os.getenv('LOCAL_BROWSER_STATIC',str(p/'share/lgraph/browser-resource')),
              log_dir='',enable_rpc=False,disable_auth=False)
Path('medical.json').write_text(json.dumps(config,indent=2))
PY
echo $$ > server.pid
echo 'TuGraph Browser http://127.0.0.1:7070   Graph medical'
exec lgraph_server -c medical.json
