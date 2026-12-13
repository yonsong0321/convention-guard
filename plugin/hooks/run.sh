#!/usr/bin/env bash
# Hook 런처: 실제로 실행되는 Python을 찾아 Hook 스크립트를 실행한다.
#
# Windows에서는 python3가 Microsoft Store 바로가기(실행되지 않는 스텁)를 가리키는 경우가 있어서,
# 이름이 있는지가 아니라 "실행되고 pytest·ruff가 import되는지"로 고른다.
# 쓰는 법: run.sh <hooks 폴더 안의 스크립트 이름>   (Hook 입력 JSON은 stdin으로 그대로 넘긴다)

script="$(dirname "$0")/$1"

# Windows의 Python은 stderr를 시스템 코드페이지(cp949 등)로 내보내 한글이 깨진 채 Claude에게 전달된다.
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1
candidates="python3 python py"

for py in $candidates; do
  if "$py" -c "import pytest, ruff" >/dev/null 2>&1; then
    exec "$py" "$script"
  fi
done

# 패키지가 설치된 Python이 없으면, 실행만 되는 Python으로 Hook을 돌린다.
# Hook 스크립트가 무엇이 빠졌는지와 설치 명령을 Claude에게 알려 준다.
for py in $candidates; do
  if "$py" -c "import sys" >/dev/null 2>&1; then
    exec "$py" "$script"
  fi
done

echo "[convention-guard] 실행 가능한 Python을 찾지 못했습니다 (python3, python, py 모두 실패). Python 3.10 이상을 설치하세요." >&2
exit 1
