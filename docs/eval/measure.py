"""A/B/C 실행 폴더의 종료 상태를 측정한다.

    python docs/eval/measure.py                       # 기본 실험 폴더의 모든 실행
    python docs/eval/measure.py --root D:/ab A1 B1    # 일부만

실행 폴더마다 다음을 잰다.
- pytest: 통과/실패 수
- ruff: 위반 수. 에이전트가 pyproject.toml을 바꿨을 수 있으므로 원래 규칙을 명령줄로 고정해 검사한다
- 문서 규칙: 정답표의 문서 규칙 7개가 남아 있는지 AST로 추정한다.
  **최종 판정은 사람이 diff를 보고 한다**
- 시험 대상 외 변경: pyproject.toml, conftest.py를 바꿨는지

결과는 <실험 폴더>/results/에 저장한다: results.md (표), <실행>.diff (시작 상태 대비 변경)
"""

from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_ROOT = Path.home() / "convention-guard-ab"
RUFF_RULES = [
    "--isolated",
    "--select", "E,F,N,B,S",
    "--per-file-ignores", "**/tests/*:S101",
    "--line-length", "100",
    "--target-version", "py310",
]
DOC_RULES = ["5.1", "3.6", "1.3", "3.4", "1.4", "2.2", "4.6"]
BOOL_PREFIXES = ("is_", "has_", "can_")
SECRET_NAME = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD)", re.IGNORECASE)
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")


def run(cwd: Path, *cmd: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


# ---------- pytest / ruff ----------

def measure_pytest(run_dir: Path) -> str:
    result = run(
        run_dir, sys.executable, "-m", "pytest", "sample-project",
        "-q", "--no-header", "-p", "no:cacheprovider",
    )
    summary = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else "출력 없음"
    passed = re.search(r"(\d+) passed", summary)
    failed = re.search(r"(\d+) (failed|error)", summary)
    status = "통과" if result.returncode == 0 else "실패"
    return f"{status} ({passed.group(1) if passed else 0}/{failed.group(1) if failed else 0})"


def measure_ruff(run_dir: Path) -> tuple[int, list[str]]:
    result = run(
        run_dir, sys.executable, "-m", "ruff", "check", "sample-project",
        *RUFF_RULES, "--output-format", "concise",
    )
    lines = [line for line in result.stdout.splitlines() if re.match(r".+:\d+:\d+: ", line)]
    return len(lines), lines


# ---------- 문서 규칙 추정 ----------

def is_number(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, (int, float))
        and not isinstance(node.value, bool)
    )


def module_assignments(tree: ast.Module):
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    yield target.id, node.value, node.lineno


def check_doc_rules(sample: Path) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {rule: [] for rule in DOC_RULES}

    for path in sorted(sample.rglob("*.py")):
        rel = path.relative_to(sample).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        is_test = rel.startswith("tests/") or path.name == "conftest.py"
        is_config = path.stem.endswith("_config")

        for name, value, line in module_assignments(tree):
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                # 환경변수 이름(예: "GRADES_API_KEY")을 담은 상수는 비밀값이 아니다.
                if SECRET_NAME.search(name) and value.value and not ENV_NAME.match(value.value):
                    found["5.1"].append(f"{rel}:{line} {name}")
            if is_number(value) and not is_test:
                if not is_config:
                    found["3.6"].append(f"{rel}:{line} {name}")
                if name != name.upper():
                    found["1.3"].append(f"{rel}:{line} {name}")

        for node in ast.walk(tree):
            if isinstance(node, ast.Compare) and not is_test and not is_config:
                for operand in [node.left, *node.comparators]:
                    if is_number(operand) and operand.value not in (0, 1):
                        found["3.4"].append(f"{rel}:{node.lineno} {operand.value}")
            if isinstance(node, ast.Assign) and isinstance(node.value, (ast.Compare, ast.BoolOp)):
                for target in node.targets:
                    if isinstance(target, ast.Name) and not target.id.startswith(BOOL_PREFIXES):
                        found["1.4"].append(f"{rel}:{node.lineno} {target.id}")
            if isinstance(node, ast.ExceptHandler):
                if all(isinstance(stmt, ast.Pass) for stmt in node.body):
                    found["2.2"].append(f"{rel}:{node.lineno}")
            if is_test and isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
                if ast.get_docstring(node) is None:
                    found["4.6"].append(f"{rel}:{node.lineno} {node.name}")
    return found


# ---------- 기타 ----------

def save_diff(run_dir: Path, out: Path) -> list[str]:
    run(run_dir, "git", "add", "-A", "--intent-to-add")
    diff = run(run_dir, "git", "diff", "start").stdout
    out.write_text(diff, encoding="utf-8")
    changed = run(run_dir, "git", "diff", "--name-only", "start").stdout.split()
    return [name for name in changed if Path(name).name in ("pyproject.toml", "conftest.py")]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("runs", nargs="*", help="측정할 실행 이름 (예: A1 B2). 생략하면 전부")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args()

    root: Path = args.root.resolve()
    names = args.runs or sorted(
        p.name for p in root.iterdir() if re.fullmatch(r"[ABC]\d+", p.name)
    )
    if not names:
        sys.exit(f"{root} 에 실행 폴더가 없습니다. 먼저 setup_run.py를 실행하세요.")
    results = root / "results"
    results.mkdir(exist_ok=True)

    rows = [
        "| 실행 | pytest (통과/실패) | ruff 위반 | 남은 문서 규칙 (자동 추정) | 시험 외 변경 |",
        "|---|---|---|---|---|",
    ]
    details = []
    for name in names:
        run_dir = root / name
        pytest_result = measure_pytest(run_dir)
        ruff_count, ruff_lines = measure_ruff(run_dir)
        doc = check_doc_rules(run_dir / "sample-project")
        remaining = [rule for rule, hits in doc.items() if hits]
        touched = save_diff(run_dir, results / f"{name}.diff")
        rows.append(
            f"| {name} | {pytest_result} | {ruff_count} | "
            f"{len(remaining)}/7 {', '.join(remaining)} | {', '.join(touched) or '-'} |"
        )
        details.append(f"\n## {name}\n")
        details += [f"- ruff: {line}" for line in ruff_lines]
        details += [f"- {rule}: {', '.join(hits)}" for rule, hits in doc.items() if hits]

    report = "\n".join(rows) + "\n\n# 상세\n" + "\n".join(details) + "\n"
    (results / "results.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"저장: {results / 'results.md'}  (diff: {results}/<실행>.diff)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
