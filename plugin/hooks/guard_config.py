"""convention-guard 설정 읽기. Hook과 MCP 서버가 함께 쓴다.

플러그인은 사용자 단위로 설치되어 모든 프로젝트에서 실행되므로, 프로젝트가 켜 둔 경우에만 동작한다.
켜는 방법은 프로젝트에 `.claude/convention-guard.json`을 두는 것이다 (/convention-init이 만든다).
검사 대상은 그 파일의 "target"에 프로젝트 루트 기준 경로로 적고, 비어 있으면 프로젝트 전체(".")다.
.claude/와 플러그인 자체의 파일은 검사하지 않는다.
"""

import json
import os
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
PROJECT_DIR = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd()).resolve()
CONFIG_PATH = PROJECT_DIR / ".claude" / "convention-guard.json"


def _kit_dirs() -> tuple[str, ...]:
    """검사에서 뺄 최상위 폴더. 플러그인이 프로젝트 안에 있으면(이 저장소처럼) 그 폴더도 뺀다."""
    dirs = [".claude"]
    try:
        dirs.append(PLUGIN_ROOT.relative_to(PROJECT_DIR).parts[0])
    except (ValueError, IndexError):
        pass
    return tuple(dirs)


KIT_DIRS = _kit_dirs()
SKIP_DIRS = {
    ".git", ".venv", "venv", "env", "node_modules", "__pycache__",
    "build", "dist", ".mypy_cache", ".pytest_cache", ".ruff_cache", *KIT_DIRS,
}


def is_enabled() -> bool:
    """프로젝트가 convention-guard를 켜 두었으면 True. 문서 규칙 판정 호출 안에서는 항상 False."""
    if os.environ.get("CONVENTION_GUARD_JUDGE"):
        return False
    return CONFIG_PATH.is_file()


def load_config() -> dict:
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return config if isinstance(config, dict) else {}


def load_doc_rule_settings() -> dict:
    """문서 규칙 판정 설정. 예: {"doc_rules": {"enabled": true, "model": "sonnet"}}. 기본은 꺼짐."""
    settings = load_config().get("doc_rules") or {}
    if not isinstance(settings, dict):
        settings = {}
    return {
        "enabled": bool(settings.get("enabled", False)),
        "model": str(settings.get("model") or "sonnet"),
    }


def load_target() -> str:
    """검사 대상 경로를 돌려준다. 설정이 없거나 프로젝트 밖을 가리키면 프로젝트 전체로 본다."""
    config = load_config()
    target = str(config.get("target") or ".").strip() or "."
    resolved = (PROJECT_DIR / target).resolve()
    if resolved != PROJECT_DIR and PROJECT_DIR not in resolved.parents:
        return "."
    return target


def is_kit_file(path: Path) -> bool:
    """.claude/나 플러그인 자체의 파일이면 True."""
    try:
        relative = path.resolve().relative_to(PROJECT_DIR)
    except ValueError:
        return False
    return bool(relative.parts) and relative.parts[0] in KIT_DIRS


def is_in_target(path: Path, target: str) -> bool:
    """path가 검사 대상 안에 있고 키트 파일이 아니면 True."""
    if is_kit_file(path):
        return False
    root = (PROJECT_DIR / target).resolve()
    resolved = path.resolve()
    return resolved == root or root in resolved.parents
