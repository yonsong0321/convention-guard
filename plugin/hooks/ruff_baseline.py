"""ruff 위반 기준선: 도입 시점에 이미 있던 위반은 막지 않고, 새로 생긴 위반만 막는다.

기존 코드베이스에 convention-guard를 켜면 오래된 위반 수백 개 때문에 작업이 끝나지 않는다.
기준선 파일(.claude/convention-guard-baseline.json)에 그 시점의 위반을 적어 두면,
두 Hook은 기준선에 없는 위반만 에이전트에게 돌려준다.

위반은 (파일, 규칙 코드, 그 줄의 내용)으로 구분한다.
줄 번호는 위에 코드를 추가하면 바뀌므로 쓰지 않는다.
같은 줄 내용의 같은 위반이 여러 번 있으면 개수로 센다.
기준선에 있던 줄을 고친 뒤 같은 위반으로 되돌려도 기준선 개수까지만 허용된다.

기준선 만들기:  python plugin/hooks/ruff_baseline.py   (또는 MCP 도구 save_baseline)
"""

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from guard_config import KIT_DIRS, PROJECT_DIR, load_target

BASELINE_PATH = PROJECT_DIR / ".claude" / "convention-guard-baseline.json"


class RuffError(Exception):
    """ruff가 검사를 끝내지 못했다 (설정 오류, 잘못된 규칙 코드 등). 메시지는 ruff의 stderr다."""


def run_ruff(ruff: list[str], paths: list[str]) -> list[dict]:
    """ruff를 JSON 출력으로 실행해 위반 목록을 돌려준다.

    ruff는 위반이 없으면 0, 있으면 1로 끝난다. 그 밖의 종료 코드는 검사 자체가 실패한 것이므로
    "위반 없음"으로 넘기지 않고 RuffError를 낸다.
    그래야 설정이 깨졌을 때 Hook이 조용히 통과하지 않는다.
    --force-exclude는 경로를 직접 넘겨도 pyproject.toml의 exclude를 따르게 한다.
    """
    result = subprocess.run(  # noqa: S603
        [*ruff, "check", "--output-format", "json", "--force-exclude",
         "--extend-exclude", ",".join(KIT_DIRS), *paths],
        cwd=PROJECT_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode not in (0, 1):
        raise RuffError(result.stderr.strip() or f"ruff 종료 코드 {result.returncode}")
    try:
        raw = json.loads(result.stdout or "[]")
    except ValueError as err:
        raise RuffError(f"ruff 출력을 읽지 못했습니다: {result.stdout[:200]}") from err
    violations = []
    lines_cache: dict[Path, list[str]] = {}
    for item in raw:
        path = Path(item["filename"]).resolve()
        try:
            relative = path.relative_to(PROJECT_DIR).as_posix()
        except ValueError:
            relative = path.as_posix()
        if path not in lines_cache:
            try:
                lines_cache[path] = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                lines_cache[path] = []
        row = item["location"]["row"]
        lines = lines_cache[path]
        text = lines[row - 1].strip() if 0 < row <= len(lines) else ""
        violations.append({
            "file": relative,
            "row": row,
            "col": item["location"]["column"],
            "code": item.get("code") or "?",
            "message": item.get("message", ""),
            "text": text,
        })
    return violations


def fingerprint(violation: dict) -> str:
    return f"{violation['file']}|{violation['code']}|{violation['text']}"


def load_baseline() -> Counter | None:
    """기준선 개수표. 기준선 파일이 없으면 None."""
    try:
        data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return Counter(data.get("violations", {}))


def new_violations(violations: list[dict], baseline: Counter | None) -> list[dict]:
    """기준선에 없는 위반만 돌려준다. 기준선이 없으면 모두 새 위반이다."""
    if baseline is None:
        return violations
    remaining = Counter(baseline)
    fresh = []
    for violation in violations:
        key = fingerprint(violation)
        if remaining[key] > 0:
            remaining[key] -= 1
        else:
            fresh.append(violation)
    return fresh


def format_violations(violations: list[dict]) -> str:
    lines = [
        f"{v['file']}:{v['row']}:{v['col']}: {v['code']} {v['message']}" for v in violations
    ]
    return "\n".join(lines) + f"\nFound {len(violations)} error(s)."


def save_baseline(ruff: list[str]) -> str:
    """검사 대상의 현재 ruff 위반을 기준선으로 저장하고 요약을 돌려준다."""
    try:
        violations = run_ruff(ruff, [load_target()])
    except RuffError as err:
        return f"ruff를 실행하지 못해 기준선을 만들지 못했습니다.\n{err}"
    counts = Counter(fingerprint(v) for v in violations)
    BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BASELINE_PATH.write_text(
        json.dumps({"target": load_target(), "violations": dict(sorted(counts.items()))},
                   ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    by_code = Counter(v["code"] for v in violations)
    summary = ", ".join(f"{code} {count}개" for code, count in by_code.most_common(10))
    return (
        f"기준선을 저장했습니다: {BASELINE_PATH.relative_to(PROJECT_DIR).as_posix()} "
        f"(위반 {len(violations)}개{': ' + summary if summary else ''}). "
        "이제 이 위반들은 막지 않고, 새로 생긴 위반만 막습니다."
    )


if __name__ == "__main__":
    print(save_baseline([sys.executable, "-m", "ruff"]))
