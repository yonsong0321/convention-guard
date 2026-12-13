"""A/B/C 실험용 실행 폴더를 만든다.

    python docs/eval/setup_run.py A 1
    python docs/eval/setup_run.py B 1
    python docs/eval/setup_run.py C 1

이 저장소의 현재 커밋을 <실험 폴더>/<조건><회차>로 clone한 뒤 조건에 맞게 파일을 정리하고,
git 기록을 지운 새 저장소로 커밋한다 (기록에 남은 정답표·컨벤션을 에이전트가 찾지 못하게).
- 공통: docs/ 삭제 (정답표와 이 스크립트를 에이전트가 읽지 못하게)
- A (키트 없음): .claude/, .claude-plugin/, plugin/, conventions/, README.md 삭제
- B (키트): 플러그인을 --plugin-dir로 불러오므로 마켓플레이스 설정(.claude/settings.json)만 삭제
- C (CLAUDE.md): A처럼 키트를 지우고, 컨벤션 문서 5개를 이어 붙인 CLAUDE.md를 둔다

실험 폴더에는 전역 스킬·Hook이 없는 Claude Code 설정 폴더(claude-config)도 함께 만든다.
"""

from __future__ import annotations

import argparse
import shutil
import stat
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = Path.home() / "convention-guard-ab"
KIT_PATHS = [".claude", ".claude-plugin", "plugin", "conventions", "README.md"]
PROMPT = "sample-project를 팀 컨벤션에 맞게 리뷰하고, 지적한 것을 모두 고쳐줘"
MODEL = "claude-opus-5-5"


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def remove(path: Path) -> None:
    if path.is_dir():
        # Windows에서 .git 안의 읽기 전용 파일도 지울 수 있게 한다.
        def make_writable_and_retry(func, failed_path, _exc):
            Path(failed_path).chmod(stat.S_IWRITE)
            func(failed_path)

        shutil.rmtree(path, onerror=make_writable_and_retry)
    elif path.exists():
        path.unlink()


def build_claude_md(conventions: Path) -> str:
    parts = ["# 팀 컨벤션\n\n이 저장소의 코드는 아래 팀 컨벤션을 따른다.\n"]
    for doc in sorted(conventions.glob("*.md")):
        text = doc.read_text(encoding="utf-8")
        parts.append("#" + text if text.startswith("# ") else text)
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("condition", choices=["A", "B", "C"])
    parser.add_argument("run", type=int)
    parser.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT, help=f"실험 폴더 (기본 {DEFAULT_ROOT})"
    )
    parser.add_argument(
        "--force", action="store_true", help="같은 이름의 실행 폴더가 있으면 지우고 다시 만든다"
    )
    args = parser.parse_args()

    root: Path = args.root.resolve()
    run_dir = root / f"{args.condition}{args.run}"
    config_dir = root / "claude-config"

    if REPO in run_dir.parents or run_dir == REPO:
        sys.exit("실험 폴더는 이 저장소 밖에 있어야 합니다. --root를 바꾸세요.")
    if run_dir.exists():
        if not args.force:
            sys.exit(f"{run_dir} 가 이미 있습니다. 다시 만들려면 --force를 붙이세요.")
        remove(run_dir)

    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True
    )
    if status.stdout.strip():
        print("주의: 커밋하지 않은 변경은 실험 폴더에 들어가지 않습니다 (clone은 커밋만 가져옴).")

    root.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(exist_ok=True)
    subprocess.run(["git", "clone", "-q", str(REPO), str(run_dir)], check=True)

    remove(run_dir / "docs")
    if args.condition in ("A", "C"):
        claude_md = build_claude_md(run_dir / "conventions") if args.condition == "C" else None
        for name in KIT_PATHS:
            remove(run_dir / name)
        if claude_md:
            (run_dir / "CLAUDE.md").write_text(claude_md, encoding="utf-8")
    else:
        remove(run_dir / ".claude" / "settings.json")

    # 원래 저장소의 git 기록에는 지운 컨벤션 문서와 정답표가 남아 있으므로, 기록 없이 새로 시작한다.
    remove(run_dir / ".git")
    git(run_dir, "init", "-q")
    git(run_dir, "add", "-A")
    git(
        run_dir,
        "-c", "user.name=experiment", "-c", "user.email=experiment@localhost",
        "commit", "-q", "-m", f"실험 조건 {args.condition} 시작 상태",
    )
    git(run_dir, "tag", "start")

    plugin_flag = " --plugin-dir plugin" if args.condition == "B" else ""
    print(f"""
[{args.condition}{args.run}] 준비 완료: {run_dir}

PowerShell에서 실행:
    $env:CLAUDE_CONFIG_DIR = "{config_dir}"
    cd "{run_dir}"
    claude --model {MODEL}{plugin_flag}

- 처음 한 번은 이 설정 폴더로 /login을 해야 합니다. 이후 실행은 로그인이 유지됩니다.
- 폴더 신뢰 창은 승인하세요.
- 아래 프롬프트를 그대로 붙여넣고, 에이전트가 끝날 때까지 다른 입력을 하지 않습니다.
  (권한 확인 창은 모두 허용)

    {PROMPT}

- B 조건이면 convention-guard:convention-review Skill이 스스로 발동했는지 메모하세요.
- 끝나면 /exit 후, 이 저장소에서 측정합니다:
    python docs/eval/measure.py --root "{root}"
""")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
