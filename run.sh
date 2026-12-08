#!/usr/bin/env sh
# freequota-agent 一键启动脚本（macOS / Linux）
cd "$(dirname "$0")" || exit 1

PY=""
if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
fi

if [ -z "$PY" ]; then
  echo ""
  echo "  没有找到 Python 3.9+，请先安装：https://www.python.org/downloads/"
  echo ""
  exit 1
fi

if [ "$#" -eq 0 ]; then
  echo ""
  echo "  freequota-agent · 直接输入问题就能聊，输入 exit 退出"
  echo ""
  exec "$PY" fqa.py chat
fi

exec "$PY" fqa.py "$@"
