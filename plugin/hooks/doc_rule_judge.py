"""문서 규칙 판정: 바뀐 코드를 conventions/ 문서와 대조해 위반을 찾는다. Stop Hook이 쓴다.

ruff로 잡을 수 없는 규칙(상수 위치, 매직 넘버, 예외 삼키기 등)은 문서로만 존재한다.
종료 직전에 변경분(git diff)과 컨벤션 문서를 Claude Code(`claude -p`)에 보내 판정받는다.
- 도구, MCP, 설정, 슬래시 명령을 모두 끈 한 번짜리 호출이다.
  사용자의 Claude Code 로그인을 그대로 쓴다.
- 판정 호출 안에서는 convention-guard Hook이 다시 돌지 않는다 (JUDGE_ENV).
- 같은 변경분은 한 번만 판정한다 (결과를 임시 폴더에 캐시).
- 판정이 실패하면(claude 없음, 시간 초과, 응답 오류) 막지 않고 넘어간다.
"""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from guard_config import KIT_DIRS, PROJECT_DIR

JUDGE_ENV = "CONVENTION_GUARD_JUDGE"
JUDGE_TIMEOUT = 150
MAX_DIFF_CHARS = 40000
MAX_RULE_CHARS = 40000
MAX_NEW_FILE_CHARS = 8000

SYSTEM_PROMPT = """너는 팀 코딩 컨벤션 판정기다. 주어진 컨벤션 문서와 git diff만 근거로 판단한다.
- diff에서 새로 추가되거나 바뀐 줄('+'로 시작하는 줄)에 있는 위반만 보고한다.
  지워진 줄과 바뀌지 않은 줄은 보지 않는다.
- 컨벤션 문서에 실제로 있는 조항만 근거로 쓰고, rule에는 그 조항 번호(예: "3.6")를 그대로 적는다.
  문서에 없는 일반 모범 사례는 보고하지 않는다.
- 확실한 위반만 보고한다. 애매하면 보고하지 않는다.
- 이름 규칙(상수 대문자, 불리언 접두사 등)도 문서에 있으면 판정 대상이다. 린터 검사는 이미 통과했다.
- 위반이 없으면 violations를 빈 배열로 돌려준다."""

SCHEMA = {
    "type": "object",
    "properties": {
        "violations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "rule": {"type": "string"},
                    "file": {"type": "string"},
                    "line": {"type": "integer"},
                    "problem": {"type": "string"},
                    "fix": {"type": "string"},
                },
                "required": ["rule", "file", "problem", "fix"],
            },
        }
    },
    "required": ["violations"],
}


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=PROJECT_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def collect_changes(target: str) -> str | None:
    """target 아래의 변경분(수정 diff + 새 파일 내용)을 돌려준다. git 저장소가 아니면 None."""
    exclude = [f":(exclude){kit_dir}" for kit_dir in KIT_DIRS]
    diff = _git("diff", "HEAD", "--", target, *exclude)
    if diff.returncode != 0:
        return None
    parts = [diff.stdout]
    untracked = _git("ls-files", "--others", "--exclude-standard", "--", target, *exclude)
    for name in untracked.stdout.splitlines():
        path = PROJECT_DIR / name
        try:
            text = path.read_text(encoding="utf-8")[:MAX_NEW_FILE_CHARS]
        except (OSError, UnicodeDecodeError):
            continue
        added = "\n".join("+" + line for line in text.splitlines())
        parts.append(f"diff --git a/{name} b/{name}\nnew file\n+++ b/{name}\n{added}")
    return "\n".join(part for part in parts if part.strip())[:MAX_DIFF_CHARS]


def load_rules() -> str:
    docs = sorted((PROJECT_DIR / "conventions").glob("*.md"))
    text = "\n\n".join(f"<<{doc.name}>>\n{doc.read_text(encoding='utf-8')}" for doc in docs)
    return text[:MAX_RULE_CHARS]


def _cache_file(key: str) -> Path:
    return Path(tempfile.gettempdir()) / f"convention-guard-judge-{key[:24]}.json"


def change_key(changes: str, rules: str, model: str) -> str:
    return hashlib.sha256(f"{model}\n{rules}\n{changes}".encode()).hexdigest()


def judge(changes: str, rules: str, model: str) -> tuple[list[dict] | None, str]:
    """(위반 목록, 메모)를 돌려준다. 판정할 수 없으면 목록 대신 None."""
    key = change_key(changes, rules, model)
    cache = _cache_file(key)
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8")), "캐시"

    claude = shutil.which("claude")
    if claude is None:
        return None, "claude 명령을 찾지 못해 문서 규칙 판정을 건너뜁니다."
    prompt = (
        "# 팀 컨벤션 문서\n\n" + rules + "\n\n# 판정할 변경분 (git diff)\n\n" + changes
    )
    command = [
        claude, "-p", "--model", model, "--tools", "", "--strict-mcp-config",
        "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
        "--system-prompt", SYSTEM_PROMPT, "--output-format", "json",
        "--json-schema", json.dumps(SCHEMA),
    ]
    try:
        result = subprocess.run(  # noqa: S603
            command,
            input=prompt,
            cwd=PROJECT_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=JUDGE_TIMEOUT,
            env={**os.environ, JUDGE_ENV: "1"},
        )
        output = json.loads(result.stdout)
        violations = output["structured_output"]["violations"]
    except subprocess.TimeoutExpired:
        return None, f"문서 규칙 판정이 {JUDGE_TIMEOUT}초 안에 끝나지 않아 건너뜁니다."
    except (ValueError, KeyError, TypeError):
        return None, "문서 규칙 판정 응답을 읽지 못해 건너뜁니다."
    cache.write_text(json.dumps(violations, ensure_ascii=False), encoding="utf-8")
    return violations, f"판정 비용 ${output.get('total_cost_usd', 0):.3f}"


def format_violations(violations: list[dict]) -> str:
    lines = []
    for item in violations:
        where = item.get("file", "?")
        if item.get("line"):
            where += f":{item['line']}"
        lines.append(
            f"- {where} · 컨벤션 {item.get('rule', '?')}: {item.get('problem', '')}\n"
            f"  수정안: {item.get('fix', '')}"
        )
    return "\n".join(lines)
