"""PostToolUse Hook: 검사 대상 안의 파이썬 파일을 수정할 때마다 ruff로 검사한다.

프로젝트에 .claude/convention-guard.json이 있을 때만 동작하고, 검사 대상은 그 파일의 "target"이다.
.claude/와 플러그인 자체의 파일은 검사하지 않는다.
위반이 있으면 exit 2로 끝내고, stderr에 적은 위반 목록이 Claude에게 전달되어 바로 고치게 한다.
기준선 파일(.claude/convention-guard-baseline.json)이 있으면 그 시점에 이미 있던 위반은 넘어간다.
ruff가 없거나 설정 오류로 검사하지 못하면 exit 2로 알린다.
(exit 0의 stderr는 Claude에게 전달되지 않는다.)
Claude 없이 검증하기:
  bash plugin/hooks/run.sh lint_on_edit.py < plugin/hooks/test-inputs/edit_grades.json
"""

import json
import shutil
import subprocess
import sys

from guard_config import PROJECT_DIR, is_enabled, is_in_target, load_target
from ruff_baseline import RuffError, format_violations, load_baseline, new_violations, run_ruff


def find_ruff() -> list[str] | None:
    """ruff를 파이썬 모듈로 먼저 찾고, 없으면 PATH에서 찾는다."""
    probe = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "ruff", "--version"], capture_output=True, text=True
    )
    if probe.returncode == 0:
        return [sys.executable, "-m", "ruff"]
    ruff_path = shutil.which("ruff")
    return [ruff_path] if ruff_path else None


def main() -> int:
    event = json.load(sys.stdin)
    file_path = event.get("tool_input", {}).get("file_path", "")
    if not is_enabled():
        return 0
    if not file_path.endswith(".py"):
        return 0
    if not is_in_target(PROJECT_DIR / file_path, load_target()):
        return 0

    ruff = find_ruff()
    if ruff is None:
        # exit 0이면 Claude가 이 메시지를 보지 못한다.
        # exit 2로 알려 린트가 조용히 꺼지지 않게 한다.
        print(
            "[convention-guard Lint Hook] ruff가 설치되어 있지 않아 컨벤션 린트를 할 수 없습니다. "
            f'사용자에게 "{sys.executable}" -m pip install mcp pytest ruff '
            "를 실행하라고 안내하세요.",
            file=sys.stderr,
        )
        return 2

    try:
        violations = run_ruff(ruff, [file_path])
    except RuffError as err:
        # 설정 오류로 ruff가 검사를 못 하면 린트가 조용히 꺼진 셈이므로 Claude에게 알린다.
        print(
            "[convention-guard Lint Hook] ruff가 검사를 끝내지 못했습니다. "
            "pyproject.toml의 ruff 설정을 확인하세요.\n" + str(err),
            file=sys.stderr,
        )
        return 2
    violations = new_violations(violations, load_baseline())
    if not violations:
        return 0

    print(
        "[convention-guard Lint Hook] 수정한 파일에서 ruff 위반이 발견되었습니다. "
        "아래 항목을 고친 뒤 작업을 계속하세요.\n" + format_violations(violations),
        file=sys.stderr,
    )
    return 2

if __name__ == "__main__":
    sys.exit(main())
