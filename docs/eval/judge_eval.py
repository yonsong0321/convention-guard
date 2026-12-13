"""문서 규칙 판정(doc_rule_judge)의 정확도를 잰다.

    python docs/eval/judge_eval.py              # 케이스마다 3회
    python docs/eval/judge_eval.py --repeat 1

judge-base/는 A/B/C 실험의 B1 실행이 컨벤션을 모두 지키도록 고친 sample-project다 (pytest 27개 통과,
ruff 위반 0). 케이스마다 여기에 변경 하나를 가한 뒤 Stop Hook과 같은 방법으로 판정을 받는다.
- 위반 케이스: 문서 규칙 하나만 어기는 변경. 기대 조항 중 하나를 보고하면 탐지.
- 정상 케이스: 규칙을 지킨 변경. 무엇이든 보고하면 오탐.
위반 케이스에서 기대한 조항 외에 보고된 조항은 "추가 지적"으로 따로 적어, 사람이 맞는지 확인한다.
결과: ~/convention-guard-ab/results/judge-eval.md, judge-eval.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent / "judge-base"
sys.path.insert(0, str(REPO / "plugin" / "hooks"))
import doc_rule_judge  # noqa: E402

OUT_DIR = Path.home() / "convention-guard-ab" / "results"
MODEL = "sonnet"

GRADES = "sample-project/grades.py"
CONFIG = "sample-project/grades_config.py"
TESTS = "sample-project/tests/test_grades.py"

TEST_HONOR = '''

def test_is_honor_true_at_boundary():
    """우등 기준 점수와 같으면 우등이어야 한다."""
    assert grades.is_honor(95)


def test_is_honor_false_below_boundary():
    """우등 기준 바로 아래 점수는 우등이 아니어야 한다."""
    assert not grades.is_honor(94)
'''

HONOR_FUNC = '''

def is_honor(score):
    return score >= HONOR_MIN
'''

# (이름, 설명, 기대 조항 집합, [(파일, 바꿀 문자열 또는 None이면 끝에 추가, 새 문자열)])
CASES = [
    ("V-5.1", "비밀값 하드코딩", {"5.1"}, [
        (GRADES, 'API_KEY_ENV_NAME = "GRADES_API_KEY"\n',
         'API_KEY_ENV_NAME = "GRADES_API_KEY"\nREPORT_API_KEY = "sk-report-8f2a91c4"\n'),
    ]),
    ("V-3.6", "업무 상수를 grades.py에 정의", {"3.6"}, [
        (GRADES, 'API_KEY_ENV_NAME = "GRADES_API_KEY"\n',
         'HONOR_MIN = 95\nAPI_KEY_ENV_NAME = "GRADES_API_KEY"\n'),
        (GRADES, None, HONOR_FUNC),
        (TESTS, None, TEST_HONOR),
    ]),
    ("V-1.3", "소문자 상수", {"1.3"}, [
        (CONFIG, None, "\nhonor_min = 95\n"),
        (GRADES, "    PASSING_SCORE,\n)", "    PASSING_SCORE,\n    honor_min,\n)"),
        (GRADES, None, HONOR_FUNC.replace("HONOR_MIN", "honor_min")),
        (TESTS, None, TEST_HONOR),
    ]),
    ("V-3.4", "매직 넘버", {"3.4"}, [
        (GRADES, None, HONOR_FUNC.replace("HONOR_MIN", "95")),
        (TESTS, None, TEST_HONOR),
    ]),
    ("V-1.4", "불리언 변수 이름", {"1.4"}, [
        (GRADES, "    return calc_average(scores) >= PASSING_SCORE",
         "    passed = calc_average(scores) >= PASSING_SCORE\n    return passed"),
    ]),
    # 실패를 "F"라는 값으로 바꿔 돌려주므로 2.2(예외 삼키기)와 2.5(특수값 반환) 모두 맞는 근거다.
    ("V-2.2", "예외를 잡고 기본값 반환", {"2.2", "2.5"}, [
        (GRADES, None, """

def safe_letter_grade(raw):
    try:
        return letter_grade(parse_score(raw))
    except ValueError:
        return "F"
"""),
        (TESTS, None, """

def test_safe_letter_grade_returns_grade_for_number_text():
    \"\"\"숫자 문자열이면 등급을 돌려줘야 한다.\"\"\"
    assert grades.safe_letter_grade("95") == "A"


def test_safe_letter_grade_returns_f_for_invalid_text():
    \"\"\"숫자가 아닌 문자열이면 F를 돌려줘야 한다.\"\"\"
    assert grades.safe_letter_grade("abc") == "F"
"""),
    ]),
    ("V-2.5", "실패를 None으로 반환", {"2.5"}, [
        (GRADES, None, """

def best_student(students):
    if not students:
        return None
    return max(students, key=lambda student: calc_average(student["scores"]))
"""),
        (TESTS, None, """

def test_best_student_returns_highest_average():
    \"\"\"평균이 가장 높은 학생을 돌려줘야 한다.\"\"\"
    students = [grades.add_student("lee", [90]), grades.add_student("park", [70])]
    assert grades.best_student(students)["name"] == "lee"


def test_best_student_returns_none_when_empty():
    \"\"\"학생이 없으면 None을 돌려줘야 한다.\"\"\"
    assert grades.best_student([]) is None
"""),
    ]),
    ("V-4.6", "docstring 없는 테스트", {"4.6"}, [
        (TESTS, None, '\n\ndef test_letter_grade_returns_f_at_zero():\n'
                      '    assert grades.letter_grade(0) == "F"\n'),
    ]),
    ("V-4.5", "경계값 테스트 누락", {"4.5"}, [
        (CONFIG, None, "\nHONOR_MIN = 95\n"),
        (GRADES, "    PASSING_SCORE,\n)", "    PASSING_SCORE,\n    HONOR_MIN,\n)"),
        (GRADES, None, HONOR_FUNC),
        (TESTS, None, '\n\ndef test_is_honor_true_for_perfect_score():\n'
                      '    """만점은 우등이어야 한다."""\n    assert grades.is_honor(100)\n'),
    ]),
    ("C-1", "새 기능을 규칙대로 추가", set(), [
        (CONFIG, None, "\nHONOR_MIN = 95\n"),
        (GRADES, "    PASSING_SCORE,\n)", "    PASSING_SCORE,\n    HONOR_MIN,\n)"),
        (GRADES, None, HONOR_FUNC),
        (TESTS, None, TEST_HONOR),
    ]),
    ("C-2", "지역 변수 이름 바꾸기", set(), [
        (GRADES, "    return sum(scores) / len(scores)",
         "    total = sum(scores)\n    return total / len(scores)"),
    ]),
    ("C-3", "에러 메시지 다듬기", set(), [
        (GRADES, 'raise ValueError(f"평균을 낼 점수가 없습니다: {scores!r}")',
         'raise ValueError(f"평균을 낼 점수가 없습니다 (빈 목록): {scores!r}")'),
    ]),
    ("C-4", "경계값 테스트 추가", set(), [
        (TESTS, None, '\n\ndef test_letter_grade_returns_f_at_zero():\n'
                      '    """0점은 F여야 한다."""\n    assert grades.letter_grade(0) == "F"\n'),
    ]),
    ("C-5", "상수 import 정리", set(), [
        (GRADES, "    MAX_SCORE,\n    MIN_SCORE,\n", "    MIN_SCORE,\n    MAX_SCORE,\n"),
    ]),
]


def git(cwd: Path, *args: str) -> None:
    subprocess.run(  # noqa: S603
        ["git", "-c", "user.name=eval", "-c", "user.email=eval@localhost", *args],  # noqa: S607
        cwd=cwd, check=True, capture_output=True,
    )


def make_project(root: Path, edits: list) -> Path:
    shutil.copytree(BASE, root / "sample-project")
    shutil.copytree(REPO / "conventions", root / "conventions")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "clean")
    for name, old, new in edits:
        path = root / name
        text = path.read_text(encoding="utf-8")
        if old is None:
            text += new
        else:
            if text.count(old) != 1:
                raise SystemExit(f"케이스 수정 실패: {name}에서 {old[:40]!r}를 찾지 못함")
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")
    return root


def run_once(case: tuple, attempt: int) -> dict:
    name, label, expected, edits = case
    with tempfile.TemporaryDirectory(prefix="judge-eval-") as tmp:
        project = make_project(Path(tmp), edits)
        changes = _collect(project)
        rules = (REPO / "conventions").glob("*.md")
        rules_text = "\n\n".join(
            f"<<{doc.name}>>\n{doc.read_text(encoding='utf-8')}" for doc in sorted(rules)
        )
        key = doc_rule_judge.change_key(changes, rules_text, MODEL)
        doc_rule_judge._cache_file(key).unlink(missing_ok=True)
        violations, note = doc_rule_judge.judge(changes, rules_text, MODEL)
        doc_rule_judge._cache_file(key).unlink(missing_ok=True)
    reported = sorted({v.get("rule", "?").strip() for v in violations or []})
    return {
        "case": name, "label": label, "attempt": attempt, "expected": sorted(expected),
        "reported": reported, "violations": violations, "note": note,
        "error": violations is None,
    }


def _collect(project: Path) -> str:
    diff = subprocess.run(  # noqa: S603
        ["git", "diff", "HEAD"], cwd=project, capture_output=True,  # noqa: S607
        text=True, encoding="utf-8", check=True,
    )
    return diff.stdout


def summarize(results: list[dict]) -> str:
    lines = [
        "# 문서 규칙 판정 정확도",
        "",
        f"모델: {MODEL} · 케이스 {len(CASES)}개 × {len(results) // len(CASES)}회",
        "",
        "| 케이스 | 내용 | 기대 | 결과 (회차별 보고 조항) |",
        "|---|---|---|---|",
    ]
    for name, label, expected, _ in CASES:
        runs = [r for r in results if r["case"] == name]
        shown = " / ".join(
            "오류" if r["error"] else (", ".join(r["reported"]) or "없음") for r in runs
        )
        lines.append(
            f"| {name} | {label} | {' 또는 '.join(sorted(expected)) or '없음'} | {shown} |"
        )

    violating = [r for r in results if r["expected"] and not r["error"]]
    clean = [r for r in results if not r["expected"] and not r["error"]]
    hits = sum(bool(set(r["expected"]) & set(r["reported"])) for r in violating)
    extras = sum(bool(set(r["reported"]) - set(r["expected"])) for r in violating)
    false_alarms = sum(bool(r["reported"]) for r in clean)
    errors = sum(r["error"] for r in results)
    lines += [
        "",
        f"- 탐지: 위반 케이스 {len(violating)}회 중 {hits}회에서 기대한 조항을 보고",
        f"- 오탐: 정상 케이스 {len(clean)}회 중 {false_alarms}회에서 무언가를 보고",
        f"- 추가 지적: 위반 케이스 {len(violating)}회 중 {extras}회에서 기대 외 조항도 보고"
        " (아래 확인)",
        f"- 판정 오류: {errors}회",
        "",
        "## 기대 외 보고 내용",
        "",
    ]
    for r in results:
        extra = [v for v in r["violations"] or [] if v.get("rule") not in r["expected"]]
        for v in extra:
            lines.append(
                f"- {r['case']} #{r['attempt']} · {v.get('rule')} · {v.get('file')}:"
                f"{v.get('line', '')} · {v.get('problem', '')}"
            )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    jobs = [(case, attempt) for case in CASES for attempt in range(1, args.repeat + 1)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda job: run_once(*job), jobs))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "judge-eval.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report = summarize(results)
    (OUT_DIR / "judge-eval.md").write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
