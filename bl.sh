#!/bin/bash
# bl.sh 脚本 参数… ：无界面跑 Blender（环境变量 BLENDER 指定可执行文件）
S="$1"; shift; P="$(cd "$(dirname "$0")" && pwd)/src/$S"
command -v cygpath >/dev/null && P=$(cygpath -w "$P")
"${BLENDER:-blender}" -b --factory-startup -P "$P" -- "$@" 2>&1 | grep -vE "^$|^Blender|^Saved|^Fra|TBB|FBX v" | cut -c1-900
