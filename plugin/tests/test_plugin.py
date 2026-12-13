"""플러그인 Hook과 MCP 서버의 회귀 테스트.

Hook과 서버는 시작할 때 CLAUDE_PROJECT_DIR로 프로젝트를 정하므로, 임시 프로젝트를 만들고
실제 Claude Code처럼 별도 프로세스로 실행해 확인한다.
실행: python -m pytest plugin/tests
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[1]
LINT_HOOK = PLUGIN / "hooks" / "lint_on_edit.py"
SERVER = PLUGIN / "mcp_server" / "server.py"
VIOLATION = "def BadName():\n    return 1\n"


def make_project(tmp_path: Path, ruff_config: str = "") -> Path:
    """convention-guard를 켠 최소 프로젝트를 만든다."""
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "convention-guard.json").write_text('{"target": "."}')
    (tmp_path / "pyproject.toml").write_text(
        '[tool.ruff.lint]\nselect = ["N"]\n' + ruff_config, encoding="utf-8"
    )
    return tmp_path


def project_env(project: Path) -> dict[str, str]:
    """run.sh처럼 입출력을 UTF-8로 맞춘다. 없으면 Windows에서 한글 stderr가 cp949로 나온다."""
    return {
        **os.environ,
        "CLAUDE_PROJECT_DIR": str(project),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
    }


def run_lint_hook(project: Path, file_path: Path) -> subprocess.CompletedProcess:
    event = {"tool_name": "Edit", "tool_input": {"file_path": str(file_path)}}
    return subprocess.run(  # noqa: S603
        [sys.executable, str(LINT_HOOK)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=project_env(project),
        cwd=project,
    )


def get_diff(project: Path, **kwargs: str) -> str:
    code = (
        "import sys, json; sys.argv = ['server']; "
        f"sys.path.insert(0, {str(SERVER.parent)!r}); import server; "
        f"print(server.get_diff(**json.loads({json.dumps(kwargs)!r})))"
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=project_env(project),
        cwd=project,
        check=True,
    )
    return result.stdout


def git(project: Path, *args: str) -> None:
    subprocess.run(  # noqa: S603
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *args],  # noqa: S607
        cwd=project,
        check=True,
        capture_output=True,
    )


def test_lint_hook_blocks_new_violation(tmp_path):
    """새 ruff 위반이 있으면 Lint Hook은 exit 2로 위반을 알린다."""
    project = make_project(tmp_path)
    source = project / "app.py"
    source.write_text(VIOLATION)
    result = run_lint_hook(project, source)
    assert result.returncode == 2
    assert "N802" in result.stderr


def test_lint_hook_reports_broken_ruff_config(tmp_path):
    """ruff 설정이 깨져 검사가 실패하면 통과시키지 않고 exit 2로 알린다."""
    project = make_project(tmp_path)
    (project / "pyproject.toml").write_text('[tool.ruff.lint]\nselect = ["ZZZ999"]\n')
    source = project / "app.py"
    source.write_text("x = 1\n")
    result = run_lint_hook(project, source)
    assert result.returncode == 2
    assert "ruff가 검사를 끝내지 못했습니다" in result.stderr


def test_lint_hook_respects_ruff_exclude(tmp_path):
    """pyproject.toml에서 제외한 폴더의 파일은 직접 수정해도 검사하지 않는다."""
    project = make_project(tmp_path, '[tool.ruff]\nextend-exclude = ["generated"]\n')
    (project / "generated").mkdir()
    source = project / "generated" / "models.py"
    source.write_text(VIOLATION)
    result = run_lint_hook(project, source)
    assert result.returncode == 0, result.stderr


@pytest.fixture
def git_project(tmp_path):
    project = make_project(tmp_path)
    (project / "app.py").write_text("x = 1\n")
    git(project, "init", "-q")
    git(project, "add", ".")
    git(project, "commit", "-q", "-m", "init")
    return project


def test_get_diff_includes_untracked_files(git_project):
    """수정한 파일과 새 파일이 함께 있으면 get_diff는 둘 다 돌려준다."""
    (git_project / "app.py").write_text("x = 2\n")
    (git_project / "new_module.py").write_text("y = 3\n")
    output = get_diff(git_project)
    assert "+x = 2" in output
    assert "new_module.py" in output
    assert "+y = 3" in output


def test_get_diff_rejects_option_as_base(git_project):
    """'-'로 시작하는 base는 git 옵션으로 실행되지 않고 거부된다."""
    output = get_diff(git_project, base="--stat")
    assert "base에는 브랜치 이름이나 커밋 해시만" in output


def test_get_diff_handles_non_utf8_file(git_project):
    """UTF-8이 아닌 파일(cp949)이 바뀌어도 get_diff가 실패하지 않는다."""
    (git_project / "app.py").write_bytes("x = '한글'\n".encode("cp949"))
    output = get_diff(git_project)
    assert "app.py" in output
