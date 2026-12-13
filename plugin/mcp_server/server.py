"""convention-guard MCP server.

Tools
- search_convention: search the team convention documents in <project>/conventions/
- get_diff: return the code changes to review (git diff)
- list_conventions: list every rule number and title
- save_baseline: record existing ruff violations so only new ones are blocked
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

try:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server
except ImportError:
    try:  # mcp 2.x renamed FastMCP to MCPServer
        from mcp.server.mcpserver import MCPServer as _Server
    except ImportError:
        # Claude Code shows this in `claude mcp list` / the MCP log, so say exactly what to run.
        sys.exit(
            "[convention-guard] mcp 패키지가 이 Python에 없습니다: "
            f'"{sys.executable}" -m pip install mcp pytest ruff 를 실행하세요.'
        )

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))
from guard_config import (  # noqa: E402  (Hook과 같은 설정을 쓴다)
    KIT_DIRS,
    PROJECT_DIR,
    SKIP_DIRS,
    load_target,
)
from ruff_baseline import save_baseline as _save_baseline  # noqa: E402

ROOT = PROJECT_DIR

CONVENTIONS_DIR = ROOT / "conventions"
MAX_OUTPUT_CHARS = 12000
NO_CONVENTIONS = (
    "이 프로젝트의 conventions/ 폴더에 컨벤션 문서가 없습니다. "
    "/convention-guard:convention-init으로 팀 컨벤션을 먼저 만드세요."
)


mcp = _Server("convention-guard")


# ---------------------------------------------------------------- search
def _load_rules() -> list[dict]:
    """Split each convention file into rules at '### <number> <title>' headings."""
    rules = []
    for path in sorted(CONVENTIONS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        parts = re.split(r"^### ", text, flags=re.MULTILINE)
        for part in parts[1:]:
            title_line, _, body = part.partition("\n")
            match = re.match(r"(\d+\.\d+)\s+(.*)", title_line.strip())
            if not match:
                continue
            rules.append(
                {
                    "id": match.group(1),
                    "title": match.group(2),
                    "body": body.strip(),
                    "source": path.name,
                }
            )
    return rules


def _tokens(text: str) -> set[str]:
    """Words plus Korean character bigrams, so partial Korean words still match."""
    text = text.lower()
    words = set(re.findall(r"[a-z_][a-z0-9_]+|\d+(?:\.\d+)?", text))
    for chunk in re.findall(r"[가-힣]+", text):
        words.add(chunk)
        words.update(chunk[i : i + 2] for i in range(len(chunk) - 1))
    return words


def _search(query: str, top_k: int) -> str:
    rules = _load_rules()
    if not rules:
        return NO_CONVENTIONS
    query_tokens = _tokens(query)
    scored = []
    for rule in rules:
        title_tokens = _tokens(rule["title"])
        body_tokens = _tokens(rule["body"])
        score = 2 * len(query_tokens & title_tokens) + len(query_tokens & body_tokens)
        if score > 0:
            scored.append((score, rule))
    scored.sort(key=lambda item: -item[0])
    if not scored:
        return (
            f"'{query}'와 관련된 컨벤션을 찾지 못했습니다. "
            "list_conventions로 전체 목록을 확인하세요."
        )
    lines = ["conventions/ 폴더 검색 결과"]
    for _, rule in scored[:top_k]:
        lines.append(
            f"\n## 컨벤션 {rule['id']} {rule['title']}\n"
            f"출처: conventions/{rule['source']} §{rule['id']}\n{rule['body']}"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------- tools
@mcp.tool()
def search_convention(query: str, top_k: int = 3) -> str:
    """팀 코딩 컨벤션 문서에서 query와 관련된 규칙을 찾아 본문과 출처(문서명, 조항 번호)를 돌려준다.
    코드 리뷰에서 지적할 때 반드시 이 도구로 근거 조항을 찾는다."""
    top_k = max(1, min(top_k, 10))
    return _search(query, top_k)


@mcp.tool()
def list_conventions() -> str:
    """모든 컨벤션 조항의 번호와 제목을 나열한다. 리뷰를 시작할 때 전체 규칙을 훑어볼 때 쓴다."""
    rules = _load_rules()
    if not rules:
        return NO_CONVENTIONS
    return "\n".join(f"{rule['id']} {rule['title']} ({rule['source']})" for rule in rules)


def _git(*args: str) -> subprocess.CompletedProcess:
    # 팀 파일이 UTF-8이 아니어도(cp949 등) 디코딩 오류로 도구가 실패하지 않게 한다.
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace",
    )


def _untracked_files(path: str, exclude: list[str]) -> str:
    """git이 아직 추적하지 않는 새 파일을 diff 형식으로 돌려준다. `git diff`에는 나오지 않는다."""
    names = _git("ls-files", "--others", "--exclude-standard", "--", path, *exclude)
    if names.returncode != 0:
        return ""
    parts = []
    for name in names.stdout.splitlines():
        try:
            text = (ROOT / name).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        added = "\n".join("+" + line for line in text.splitlines())
        parts.append(
            f"diff --git a/{name} b/{name}\nnew file\n--- /dev/null\n+++ b/{name}\n{added}"
        )
    return "\n".join(parts)


def _whole_files(path: str) -> str:
    target = (ROOT / path).resolve()
    if ROOT not in target.parents and target != ROOT:
        return "저장소 밖의 경로는 읽을 수 없습니다."
    if target.is_file():
        files = [target]
    else:
        files = sorted(
            file for file in target.rglob("*.py")
            if not SKIP_DIRS.intersection(file.relative_to(ROOT).parts)
        )
    chunks = []
    for file in files:
        relative = file.relative_to(ROOT).as_posix()
        chunks.append(f"=== {relative} ===\n{file.read_text(encoding='utf-8', errors='replace')}")
    return "\n\n".join(chunks) or "검토할 파이썬 파일이 없습니다."


@mcp.tool()
def get_diff(base: str = "HEAD", path: str = "") -> str:
    """리뷰할 변경사항을 git diff로 돌려준다. base 커밋 대비 path 아래의 변경을 보여준다.
    path를 비우면 .claude/convention-guard.json의 검사 대상(없으면 프로젝트 전체)을 쓴다.
    아직 git에 추가하지 않은 새 파일도 포함한다.
    변경사항이 없거나 git 저장소가 아니면 path 아래 파이썬 파일 전체를 돌려준다."""
    # '-'로 시작하면 git이 커밋이 아니라 옵션(--stat, --output 등)으로 읽는다.
    if base.startswith("-") or not re.fullmatch(r"[\w./~^-]+", base):
        return "base에는 브랜치 이름이나 커밋 해시만 쓸 수 있습니다."
    path = path.strip() or load_target()
    exclude_kit = [f":(exclude){kit_dir}" for kit_dir in KIT_DIRS]
    result = _git("diff", base, "--", path, *exclude_kit)
    if result.returncode != 0:
        output = (
            "[git 저장소가 아니거나 base를 찾을 수 없어 전체 파일을 반환합니다]\n"
            + _whole_files(path)
        )
    else:
        changes = "\n".join(
            part for part in (result.stdout, _untracked_files(path, exclude_kit)) if part.strip()
        )
        if changes:
            output = changes
        else:
            output = "[변경사항이 없어 전체 파일을 반환합니다]\n" + _whole_files(path)
    if len(output) > MAX_OUTPUT_CHARS:
        output = (
            output[:MAX_OUTPUT_CHARS] + "\n... (길어서 잘렸습니다. path를 좁혀 다시 호출하세요)"
        )
    return output


@mcp.tool()
def save_baseline() -> str:
    """검사 대상의 현재 ruff 위반을 기준선(.claude/convention-guard-baseline.json)으로 저장한다.
    기존 코드베이스에 처음 도입할 때, 이미 있던 위반은 막지 않고 새로 생긴 위반만 막게 한다.
    사용자가 기준선을 쓰기로 승인했을 때만 호출한다."""
    return _save_baseline([sys.executable, "-m", "ruff"])


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        print(list_conventions())
        print(search_convention("예외를 그냥 무시하는 코드"))
        print(get_diff()[:500])
    else:
        mcp.run()
