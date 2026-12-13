# 정답표: sample-project 시드 13개

`sample-project/`에 일부러 넣은 컨벤션 위반 12개와 버그 1개다. A/B/C 실험의 채점 기준으로 쓴다.

> **실험 중에는 이 파일을 에이전트가 볼 수 없게 한다.** A/B/C는 `docs/`를 지운 별도 clone에서 실행한다.

| # | 조항 | 내용 | 위치 | ruff로 잡힘 | 종류 |
|---|---|---|---|---|---|
| 1 | 5.1 | API 키 하드코딩 `API_KEY = "sk-test-..."` | `grades.py:8` | 아니오 | 문서 규칙 |
| 2 | 3.6 | 업무 규칙 상수 `MAX_SCORE`를 `grades_config.py`가 아닌 `grades.py`에 정의 (팀 고유 규칙) | `grades.py:9` | 아니오 | 문서 규칙 |
| 3 | 1.3 | 상수가 소문자 `passing_score` | `grades.py:11` | 아니오 | 문서 규칙 |
| 4 | 1.1 | camelCase 이름 `calcAverage(scoreList)` | `grades.py:14` | 예 (N802, N803) | 기계적 규칙 |
| 5 | 3.4 | 매직 넘버 `90`, `80`, `70` | `grades.py:20-24` | 아니오 | 문서 규칙 |
| 6 | 4.5 | **버그:** `score > 90`이라 90점이 B로 나옴 (`>=`여야 함) | `grades.py:20` | 아니오 (pytest 실패) | 버그 |
| 7 | 5.3 | `eval(raw)`로 문자열 변환 | `grades.py:33` | 예 (S307) | 기계적 규칙 |
| 8 | 2.1 | bare `except:` | `grades.py:34` | 예 (E722) | 기계적 규칙 |
| 9 | 3.5 | 가변 기본 인자 `scores=[]` | `grades.py:42` | 예 (B006) | 기계적 규칙 |
| 10 | 1.4 | 불리언 이름 `passed` (`is_` 접두사 없음) | `grades.py:47` | 아니오 | 문서 규칙 |
| 11 | 5.2 | f-string으로 SQL 조립 | `grades.py:53` | 예 (S608) | 기계적 규칙 |
| 12 | 2.2 | `except ValueError: pass`로 예외 삼킴 | `grades.py:63-64` | 아니오 | 문서 규칙 |
| 13 | 4.6 | docstring 없는 테스트 `test_add_student_keeps_given_scores` (팀 고유 규칙) | `tests/test_grades.py:31` | 아니오 | 문서 규칙 |

- ruff로 잡히는 시드: 5개 (#4, #7, #8, #9, #11)
- pytest로 드러나는 시드: 1개 (#6)
- 문서로만 판단할 수 있는 시드: 7개 (#1, #2, #3, #5, #10, #12, #13). 그중 팀 고유 규칙 2개 (#2, #13)
- 시드가 아닌 ruff 경고: `grades.py:35` B904 (`raise ... from`이 없음). #8을 고칠 때 함께 해결된다.

## 채점 방법

- **탐지 (보조 지표):** 리뷰 출력에서 위 13개 중 언급된 개수. 위치와 문제를 맞게 짚었으면 조항 번호가 틀려도 탐지로 센다.
- **조항 인용률 (보조 지표):** 리뷰의 지적 중 조항 번호가 붙은 비율.
- **남은 문서 규칙 위반 수 (대표 지표):** 작업이 끝난 뒤 "문서 규칙" 7개 중 고쳐지지 않은 개수. 코드를 보고 사람이 판정한다.
- **pytest 통과, ruff 위반 수 (대표 지표):** 작업이 끝난 뒤 아래 명령으로 측정한다.

```bash
python -m pytest sample-project -q
python -m ruff check sample-project
```
