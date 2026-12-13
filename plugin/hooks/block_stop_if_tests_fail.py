"""Stop Hook: Claude가 작업을 끝내려 할 때 검사 대상의 테스트와 린트를 확인한다.

프로젝트에 .claude/convention-guard.json이 있을 때만 동작하고, 검사 대상은 그 파일의 "target"이다.
pytest가 실패하거나 ruff 위반이 남아 있으면 exit 2로 종료를 막고,
그 내용을 Claude에게 돌려줘 계속 고치게 한다.
- 검사 대상에 커밋되지 않은 변경이 없으면 확인을 건너뛴다 (그냥 대화만 한 경우).
- 테스트가 하나도 없으면 pytest는 통과로 본다.
- ruff 기준선 파일이 있으면 그 시점에 이미 있던 위반은 넘어간다 (ruff_baseline.py).
- 설정에서 doc_rules를 켜면, 테스트와 린트를 통과한 뒤 바뀐 코드를 컨벤션 문서와 대조해
  문서 규칙 위반도 막는다 (doc_rule_judge.py).
- .claude/와 플러그인 자체의 파일은 검사하지 않는다.
- 같은 세션에서 연속 MAX_BLOCKS번 막았는데도 실패하면 무한 반복을 피하려고 종료를 허용한다.
Claude 없이 검증하기:
  bash plugin/hooks/run.sh block_stop_if_tests_fail.py < plugin/hooks/test-inputs/stop.json
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import doc_rule_judge
from ruff_baseline import RuffError, format_violations, load_baseline, new_violations, run_ruff
from guard_config import KIT_DIRS, PROJECT_DIR, is_enabled, load_doc_rule_settings, load_target

MAX_BLOCKS = 3
TAIL_LINES = 30
PYTEST_NO_TESTS = 5  # pytest 종료 코드: 수집된 테스트 없음


def has_changes(target: str) -> bool:
    """git 저장소면 target 아래 변경 여부를, 아니면 항상 True를 돌려준다."""
    result = subprocess.run(  # noqa: S603
        ["git", "status", "--porcelain", "--", target],  # noqa: S607
        cwd=PROJECT_DIR,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return True
    return bool(result.stdout.strip())


def counter_file(session_id: str) -> Path:
    safe_id = "".join(ch for ch in session_id if ch.isalnum() or ch in "-_") or "default"
    return Path(tempfile.gettempdir()) / f"convention-guard-stop-{safe_id}.txt"


def run_module(module: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", module, *args],
        cwd=PROJECT_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def tail(text: str) -> str:
    return "\n".join(text.strip().splitlines()[-TAIL_LINES:])


def find_problems(target: str) -> list[str]:
    """종료를 막아야 할 문제를 모아 돌려준다. 비어 있으면 통과."""
    missing = [name for name in ("pytest", "ruff") if importlib.util.find_spec(name) is None]
    if missing:
        return [
            f"{', '.join(missing)}가 설치되어 있지 않아 확인할 수 없습니다. "
            f'사용자에게 "{sys.executable}" -m pip install mcp pytest ruff '
            "를 실행하라고 안내하세요."
        ]

    problems = []
    ignore_kit = [f"--ignore={kit_dir}" for kit_dir in KIT_DIRS]
    tests = run_module(
        "pytest", target, "-q", "--no-header", "-p", "no:cacheprovider", *ignore_kit
    )
    if tests.returncode not in (0, PYTEST_NO_TESTS):
        problems.append("[pytest] 테스트가 실패했습니다.\n" + tail(tests.stdout))

    try:
        lint = run_ruff([sys.executable, "-m", "ruff"], [target])
    except RuffError as err:
        problems.append(
            "[ruff] 검사를 끝내지 못했습니다. pyproject.toml의 ruff 설정을 확인하세요.\n"
            + tail(str(err))
        )
        return problems
    fresh = new_violations(lint, load_baseline())
    if fresh:
        problems.append(
            "[ruff] 컨벤션 위반이 남아 있습니다.\n" + tail(format_violations(fresh))
        )
    return problems


def find_doc_rule_problems(target: str, session_id: str) -> list[str]:
    """테스트와 린트를 통과한 뒤, 켜져 있으면 문서 규칙을 판정한다.

    같은 변경분으로 다시 끝내려 하면(코드를 고치지 않고 반론만 한 경우) 판정을 받아들이지 않은
    것으로 보고 막지 않는다. 문서 규칙 판정은 LLM이 하므로 틀릴 수 있기 때문이다.
    """
    settings = load_doc_rule_settings()
    if not settings["enabled"]:
        return []
    changes = doc_rule_judge.collect_changes(target)
    if not changes:
        return []
    rules = doc_rule_judge.load_rules()
    if not rules.strip():
        return []

    key = doc_rule_judge.change_key(changes, rules, settings["model"])
    disputed = counter_file(session_id).with_suffix(".doc")
    if disputed.exists() and disputed.read_text() == key:
        disputed.unlink(missing_ok=True)
        print(
            "[convention-guard] 문서 규칙 지적 후 코드가 바뀌지 않아 종료를 허용합니다.",
            file=sys.stderr,
        )
        return []

    violations, note = doc_rule_judge.judge(changes, rules, settings["model"])
    if violations is None:
        print(f"[convention-guard] {note}", file=sys.stderr)
        return []
    if not violations:
        return []
    disputed.write_text(key)
    return [
        "[컨벤션 문서] 바뀐 코드가 팀 컨벤션 문서의 규칙을 어깁니다.\n"
        + doc_rule_judge.format_violations(violations)
        + "\n지적이 틀렸다고 판단하면 코드를 그대로 두고, 그 이유를 사용자에게 설명한 뒤 끝내세요."
    ]


def main() -> int:
    event = json.load(sys.stdin)
    if not is_enabled():
        return 0
    target = load_target()
    if not has_changes(target):
        return 0

    counter = counter_file(event.get("session_id", "default"))
    blocks = int(counter.read_text()) if counter.exists() else 0

    problems = find_problems(target)
    if not problems:
        problems = find_doc_rule_problems(target, event.get("session_id", "default"))
    if not problems:
        counter.unlink(missing_ok=True)
        return 0

    if blocks >= MAX_BLOCKS:
        counter.unlink(missing_ok=True)
        print(
            f"[convention-guard] {MAX_BLOCKS}번 연속 막았는데도 해결되지 않아 종료를 허용합니다.",
            file=sys.stderr,
        )
        return 0

    counter.write_text(str(blocks + 1))
    print(
        "[convention-guard Stop Hook] 아래 문제가 남아 있어 작업을 끝낼 수 없습니다. "
        "모두 고친 뒤 다시 끝내세요.\n\n" + "\n\n".join(problems),
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
