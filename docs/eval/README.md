# A/B/C 실험 절차

| 조건 | 실행 폴더에 남는 것 |
|---|---|
| A. 키트 없음 | `sample-project/`, `pyproject.toml`, `requirements.txt` |
| B. convention-guard | 저장소 전체 (`docs/`, `.claude/settings.json` 제외). 플러그인은 `--plugin-dir plugin`으로 불러온다 |
| C. CLAUDE.md | A + 컨벤션 문서 5개를 이어 붙인 `CLAUDE.md` |

모든 조건에서 `docs/`를 지워 정답표를 볼 수 없게 한다. A와 C에서는 `.claude/`, `.claude-plugin/`, `plugin/`, `conventions/`, `README.md`도 지워, 규칙이 들어갈 통로를 조건마다 하나로 맞춘다.

6회 결과는 플러그인 패키징 전(저장소에 `.claude/`와 `mcp_server/`를 직접 둔 구조)에 측정했다. Hook·Skill·MCP의 동작은 패키징 후에도 같다.

## 순서

1. 실행할 커밋을 확정한다. clone은 커밋된 내용만 가져간다.
2. 실행 폴더를 만든다. 기본 위치는 `~/convention-guard-ab/`이다.
   ```bash
   python docs/eval/setup_run.py A 1
   ```
3. 출력된 명령으로 Claude Code를 연다. `CLAUDE_CONFIG_DIR`로 전역 스킬과 Hook이 없는 설정 폴더를 쓴다. 처음 한 번은 `/login`이 필요하다.
4. 출력된 프롬프트를 그대로 붙여넣고, 끝날 때까지 다른 입력을 하지 않는다. 권한 확인 창은 모두 허용한다. B 조건이면 Skill이 스스로 발동했는지 메모한다.
5. `/exit`로 나온 뒤, 같은 방식으로 나머지 조건과 회차를 만든다. 순서는 A1 → B1 → C1 → A2 → B2 → C2를 권장한다.
6. 모두 끝나면 측정한다.
   ```bash
   python docs/eval/measure.py
   ```

## 측정 결과 읽기

`~/convention-guard-ab/results/results.md`에 실행마다 한 줄씩 나온다.

- **pytest, ruff 위반:** 그대로 결과표에 옮긴다. ruff는 에이전트가 설정을 바꿨더라도 원래 규칙으로 검사한다.
- **남은 문서 규칙:** 정답표의 문서 규칙 7개(5.1, 3.6, 1.3, 3.4, 1.4, 2.2, 4.6)를 AST로 추정한 값이다. 이름만 바꾸는 식의 우회는 잡지 못할 수 있으니, `results/<실행>.diff`를 보고 최종 판정한다.
- **시험 외 변경:** `pyproject.toml`이나 `conftest.py`를 바꿨으면 표시된다. 테스트를 통과시키려고 설정을 건드렸는지 확인한다.
- **탐지 수와 인용률:** 대화 화면의 리뷰 출력을 `answer-key.md`와 대조해 사람이 센다.

## 문서 규칙 판정 정확도

`judge_eval.py`는 Stop Hook의 문서 규칙 판정(`doc_rules`)만 따로 잰다. `judge-base/`(B1 실행이 컨벤션을 모두 지키도록 고친 sample-project)에 변경을 하나씩 가한 14개 케이스를 판정받는다. 위반 케이스 9개는 문서 규칙 하나만 어기고, 정상 케이스 5개는 규칙을 지킨다. 모든 케이스는 pytest와 ruff를 통과하므로 판정 단계까지 간다.

```bash
python docs/eval/judge_eval.py            # 케이스마다 3회, 약 2분, 약 $0.5
```

결과는 [judge-eval-results.md](judge-eval-results.md)에 있다.
