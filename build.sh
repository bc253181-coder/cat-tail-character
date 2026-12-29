#!/bin/bash
# 底模 -> 网页模型。用法：MH_DIR=<含 ue/out 的目录> bash build.sh [起始步骤 1-5]
cd "$(dirname "$0")"; n=${1:-1}; O="$PWD/build"; mkdir -p "$O"
command -v cygpath >/dev/null && O=$(cygpath -m "$O")
S=${MH_DIR:-$PWD}
run(){ bash bl.sh "$@" | grep -E "Error|line|zmin|折角"; }
[ $n -le 1 ] && run s1_body.py "$S" "$O"
[ $n -le 2 ] && run s2_body.py "$S" "$O"
[ $n -le 3 ] && run s3_cloth.py "$O"
[ $n -le 4 ] && run s4_hair.py "$O"
run s5_prop.py "$O"
python src/rig.py | tail -1; cp build/rig.json docs/rig.json
run export.py "$O/fin" "$O/model.glb"
python src/pack.py
python src/raw.py
