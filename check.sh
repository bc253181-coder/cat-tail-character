#!/bin/bash
# 穿模检查（先跑过 build.sh）。用法：bash check.sh [参数文件.json]，不给就查默认体型的全部动作
cd "$(dirname "$0")"; O="$PWD/build"; command -v cygpath >/dev/null && O=$(cygpath -m "$O")
if [ -z "$1" ]; then echo '{"default":{}}' > build/default.json; set -- build/default.json; fi
N=$(python -c "import json,sys;print(' '.join(json.load(open(sys.argv[1]))))" "$1" | tr -d '\r')
node src/vary.mjs "$1" 0.45 && python src/vary.py $N || exit 1
echo $N | tr ' ' '\n' | xargs -P ${P:-4} -I{} bash -c 'bash bl.sh check.py "'"$O"'/var/{}" idle walk hip wave walkfast > build/var/{}.txt'
for n in $N; do echo "$n: 合格 $(grep -c ✓ build/var/$n.txt) 不合格 $(grep -c ✗ build/var/$n.txt)"; grep -hE "✗|Error|Traceback" build/var/$n.txt | sort | uniq | cut -c1-170; done
