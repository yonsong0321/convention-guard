# convention-guard: AI 코딩 에이전트가 팀 컨벤션을 지키게 하는 Claude Code harness 확장

Claude Code의 harness 확장 지점(Hook, Skill, MCP)에 팀 컨벤션을 넣어, AI 코딩 에이전트가 팀 규칙을 어긴 채로 작업을 끝내지 못하게 하는 키트입니다. 기계적 규칙과 테스트는 Hook이 강제하고, 문서로 쓴 규칙은 조항 번호를 근거로 리뷰합니다.

설계 배경, 구성, 효과 검증은 [기획서(PDF)](docs/PLAN.pdf)에 정리되어 있습니다.

harness는 모델을 감싸 도구, 문맥, 검증, 종료 조건을 제공하는 실행 환경입니다. CLAUDE.md처럼 규칙을 알려주기만 하는 방식과 달리, 이 키트는 규칙을 지켰는지 확인하는 장치를 에이전트의 작업 흐름 안에 둡니다.

## 기획 의도

팀원 각자가 AI 코딩 에이전트에게 일을 맡기면, 팀이 합의한 규칙은 에이전트가 아니라 사람이 PR에서 다시 지적해야 합니다. 이 프로젝트는 규칙을 알려주는 데서 그치지 않고, 에이전트가 코드를 고치는 순간과 작업을 끝내는 순간에 규칙을 지켰는지 확인하게 만들려는 것입니다. 모델이나 Claude Code를 고치지 않고, Claude Code가 열어 둔 확장 지점(Hook, Skill, MCP)만으로 이를 구현했습니다.

## 풀려는 문제

| 항목 | 내용 |
|---|---|
| 대상 | Claude Code 같은 AI 코딩 에이전트로 함께 개발하는 팀 |
| 문제 | 에이전트가 팀 규칙을 모른 채 일반적인 스타일로 코드를 씁니다. 팀원마다 에이전트에게 일을 맡기면 저장소의 스타일이 엇갈리고, 에이전트는 테스트가 깨진 상태에서도 "완료했습니다"라고 말할 수 있습니다 |
| 원인 | 기존 방식에는 각각 빈틈이 있습니다. AI 코드 리뷰 도구는 PR이 올라온 뒤에야 코멘트를 답니다. CLAUDE.md 같은 지침 파일은 규칙을 알려주기만 하고 지키지 않아도 막지 못합니다. 린터는 코드로 구현할 수 있는 규칙만 다룹니다. 에이전트가 고치는 순간과 끝내는 순간에 확인하는 장치가 없습니다 |
| 해결책 | 규칙을 기계적으로 판정할 수 있는지에 따라 두 단으로 나눕니다. 1단은 Hook이 강제합니다. 파일을 고친 직후 ruff로 린트하고, 끝내려 할 때 pytest와 ruff가 실패하면 종료를 막습니다. 2단은 문서로만 쓴 팀 규칙을 다룹니다. Skill과 MCP가 컨벤션 문서에서 조항을 찾아 조항 번호를 근거로 리뷰하고, 켜 두면 LLM 판정으로 위반이 남은 종료도 막습니다. 이 모두를 Claude Code 플러그인 하나로 설치합니다 |

작동법은 아래 [설치](#설치)와 [사용](#사용) 절에 있습니다.

## 왜 직접 만들지 않고 이 키트를 쓰나

**간편성:** 코드를 쓰지 않습니다. `pip install` 한 줄과 플러그인 명령 두 줄로 설치하고, `/convention-guard:convention-init`에 답하면 팀 컨벤션 문서와 ruff 설정이 만들어집니다. 규칙을 바꿀 때는 마크다운만 고칩니다. 사람이 직접 만들 때 부딪히는 함정이 이미 처리되어 있습니다. Windows의 `python3` 스텁, 내장 `/code-review`와의 이름 충돌, Stop Hook 무한 반복, 테스트 없는 프로젝트, LLM 판정의 재귀와 오판, 기존 위반 처리 같은 것들입니다.

**호환성:** 팀원 각자가 써도 충돌하지 않습니다.
- 규칙은 사람마다의 설정이 아니라 저장소(`conventions/`, `pyproject.toml`, `.claude/convention-guard.json`)에 있습니다. 같은 커밋을 받은 팀원은 같은 규칙으로 검사받습니다.
- 모두 같은 플러그인을 설치하므로, 사람마다 Hook 스크립트가 달라지지 않습니다.
- 키트가 남기는 상태(차단 횟수, 판정 캐시)는 각자의 임시 폴더에만 생깁니다. 저장소에 쓰는 파일은 요청한 기준선뿐이라, 사용 기록 때문에 팀원끼리 git 충돌이 나지 않습니다.
- Hook은 설정 파일이 있는 프로젝트에서만 동작합니다. Skill과 MCP 이름은 `convention-guard` 이름공간 아래에 있어, 다른 프로젝트나 다른 플러그인과 겹치지 않습니다.
- 키트를 설치하지 않은 팀원도 컨벤션 문서를 그대로 읽을 수 있고, ruff 설정은 CI에서 그대로 씁니다.

**Claude에게 만들게 하면?** 설치 없이 Claude에게 "팀 프로젝트를 분석하고 Hook을 만들어줘"라고 시킬 수도 있습니다. 이 키트도 규칙을 정하는 일은 Claude에게 맡깁니다(`/convention-guard:convention-init`). 다른 점은 규칙을 강제하는 장치입니다. 요청할 때마다 새로 만들면 구조와 동작이 달라질 수 있고, 제대로 막는지 확인하고 고치는 일이 팀에 남습니다. 이 키트는 그 장치를 검증한 고정 코드로 두고, 고친 내용을 플러그인 업데이트로 전달합니다.

자세한 비교는 [기획서의 "간편성과 호환성" 절](docs/PLAN.md#간편성과-호환성-직접-만들지-않고-이-키트를-쓰는-이유)에 있습니다.

## 구성

convention-guard는 Claude Code 플러그인입니다. 플러그인을 한 번 설치하면 Hook, Skill, MCP가 함께 들어오고, 팀 프로젝트에는 컨벤션 문서와 설정 파일만 남습니다.

| 요소 | 위치 | 역할 |
|---|---|---|
| MCP | `plugin/mcp_server/server.py` | `search_convention`, `list_conventions`, `get_diff`, `save_baseline` |
| Skill | `plugin/skills/convention-review/` | 리뷰 절차, 체크리스트, 출력 양식 |
| Skill | `plugin/skills/convention-init/` | 저장소를 조사하고 질문 라운드로 팀 규칙을 정해 `conventions/`와 ruff 설정을 만든다 |
| Hook | `plugin/hooks/` | 수정 직후 ruff 린트(PostToolUse), 테스트 실패나 ruff 위반이 남으면 종료 차단(Stop), 켜 두면 문서 규칙 위반도 종료 차단 |
| 마켓플레이스 | `.claude-plugin/marketplace.json` | 이 저장소를 플러그인 마켓플레이스로 등록한다 |

팀 프로젝트 쪽에 두는 것:

| 요소 | 위치 | 역할 |
|---|---|---|
| 컨벤션 문서 | `conventions/` | 리뷰 근거가 되는 팀 컨벤션. MCP가 조항 단위로 검색한다 |
| 설정 | `.claude/convention-guard.json` | 이 파일이 있는 프로젝트에서만 Hook이 동작한다. `target`은 검사 대상 폴더, `doc_rules`는 문서 규칙 판정 |
| 데모 | `sample-project/` | 이 저장소에만 있다. 컨벤션 위반과 버그를 일부러 넣은 코드 |

## 설치

필요한 것: Git, Python 3.10 이상, [Claude Code](https://code.claude.com). Windows는 Git for Windows(Git Bash 포함)가 필요합니다.

**1. 플러그인 설치** (한 번만)

```bash
python -m pip install mcp pytest ruff          # macOS·Linux는 python3
claude plugin marketplace add yonsong0321/convention-guard
claude plugin install convention-guard@convention-guard
```

Claude Code 안에서는 `/plugin install convention-guard --marketplace yonsong0321/convention-guard` 한 줄로도 설치할 수 있습니다.

플러그인은 사용자 단위로 설치되지만, `.claude/convention-guard.json`이 없는 프로젝트에서는 Hook이 아무것도 하지 않습니다. 다른 프로젝트의 작업을 막지 않습니다.

**macOS·Linux:** MCP 서버는 `python` 명령으로 실행됩니다. 다음 두 경우에는 위의 pip 명령 대신 가상환경을 만들고, 그 가상환경을 켠 터미널에서 `claude`를 실행하세요.

- `pip install`이 `externally-managed-environment` 오류로 거부될 때 (Ubuntu 23.04 이후, Debian 12, Homebrew Python 등)
- `python3`만 있고 `python` 명령이 없을 때

```bash
python3 -m venv ~/.convention-guard-venv
source ~/.convention-guard-venv/bin/activate
pip install mcp pytest ruff
```

가상환경 안에서는 `python`과 `python3`가 같은 Python을 가리키므로 MCP와 Hook이 모두 이 Python을 씁니다. 새 터미널에서는 `source` 줄을 다시 실행한 뒤 `claude`를 여세요. Hook은 `python3`, `python`, `py` 중 패키지가 설치된 것을 자동으로 찾습니다.

**2. 데모 저장소 열기**

```bash
git clone https://github.com/yonsong0321/convention-guard.git
cd convention-guard
claude
```

**첫 실행 때 나오는 폴더 신뢰 창을 승인하세요.** 거절하면 프로젝트 설정이 적용되지 않습니다.

![첫 실행 때 나오는 폴더 신뢰 창. 기본 선택은 "No, exit"이므로 아래 화살표로 "Yes, I trust this folder"를 고른 뒤 Enter를 누릅니다.](docs/images/trust-dialog.png)

기본 선택은 "No, exit"입니다. 아래 화살표로 "**Yes, I trust this folder**"를 고른 뒤 Enter를 누르세요.

### 설치 확인

| 확인 대상 | 방법 | 기대 결과 |
|---|---|---|
| 플러그인 | `claude plugin list` | `convention-guard@convention-guard`가 켜져 있음 |
| MCP | Claude Code에서 `/mcp` | `plugin:convention-guard:convention-guard`가 connected |
| Skill | Claude Code에서 `/` 입력 | `/convention-guard:convention-review`, `/convention-guard:convention-init`이 보임 |
| Hook | 저장소 루트에서 아래 두 명령 실행 | 첫 줄은 ruff 위반 목록과 `exit 2`, 둘째 줄은 `exit 0` |

```bash
bash plugin/hooks/run.sh lint_on_edit.py < plugin/hooks/test-inputs/edit_grades.json; echo "exit $?"
bash plugin/hooks/run.sh block_stop_if_tests_fail.py < plugin/hooks/test-inputs/stop.json; echo "exit $?"
```

Hook이나 MCP가 "패키지가 없습니다"라고 하면, 메시지에 나온 명령을 그대로 실행하세요. 그 Python에 패키지가 설치됩니다.

플러그인을 고치면서 시험할 때는 설치 대신 `claude --plugin-dir plugin`으로 이 폴더의 플러그인을 바로 불러올 수 있습니다. 플러그인 자체 테스트는 저장소 루트에서 `python -m pytest plugin/tests`로 실행합니다.

## 사용

- **리뷰:** Claude Code에서 `/convention-guard:convention-review`를 실행하거나 "sample-project 리뷰해줘"라고 입력합니다. 지적마다 컨벤션 조항 번호가 붙습니다.
- **수정:** "고쳐줘"라고 하면 Claude가 코드를 고칩니다. 수정할 때마다 Lint Hook이 ruff 위반을 알려 주고, 끝내려 할 때 Stop Hook이 pytest와 ruff를 확인해 문제가 남아 있으면 종료를 막습니다.
- **문서 규칙 판정:** 설정에서 `doc_rules`를 켜면, 테스트와 린트를 통과한 뒤 바뀐 줄을 컨벤션 문서와 대조합니다. ruff로는 잡을 수 없는 규칙(예: 실패를 `None`으로 돌려주지 않기, 업무 상수는 config 파일에)을 어기면 조항 번호와 수정안을 돌려주고 종료를 막습니다. 판정 벤치마크(14개 케이스 × 3회)에서 위반 27회를 모두 맞는 조항으로 잡았고, 정상 변경 15회에서 오탐은 없었습니다([결과](docs/eval/judge-eval-results.md)). 실제 에이전트 실행에서도, 동료가 남긴 커밋 전 코드의 업무 상수 위치 위반(3.6)을 판정이 잡아 에이전트가 고치고 끝냈습니다. 그래도 LLM 판정이라 틀릴 수 있습니다. 에이전트가 코드를 고치지 않고 다시 끝내려 하면 반론으로 보고 허용하고, 에이전트는 그 이유를 사용자에게 설명합니다. 판정 한 번에 10초, 1센트 안팎이 듭니다.

### 직접 해보기

1. **가드레일:** "letter_grade에 A+ 등급을 추가해줘 (95점 이상)"라고 요청합니다. 에이전트가 `grades.py`를 고치면 Lint Hook이 기존 위반을 알리고, 테스트가 실패한 채로 끝내려 하면 Stop Hook이 막습니다. 에이전트는 pytest와 ruff가 모두 통과한 뒤에야 끝냅니다.
2. **규칙 문서가 곧 설정:** `/convention-guard:convention-review`를 실행한 뒤 `conventions/`에 규칙을 하나 추가하고(예: "모든 공개 함수에는 한국어 docstring을 단다"), 다시 실행합니다. 코드를 고치지 않아도 새 조항 번호가 붙은 지적이 나옵니다.

### 데모 초기화

데모를 다시 하기 전에 `sample-project/`를 원래 상태로 되돌립니다.

```bash
git checkout -- sample-project
```

## 기존 방식과 비교

| 방식 | 동작 시점 | 근거 제시 | 강제력 |
|---|---|---|---|
| AI 코드 리뷰 도구 (PR 코멘트) | PR이 올라온 뒤 | 없음 | 없음 (코멘트만) |
| CLAUDE.md에 규칙 적기 | 매 세션 로드 | 없음 | 없음 (권고) |
| convention-guard | 에이전트가 수정할 때와 끝낼 때 | 컨벤션 조항 번호 | 테스트·린트 실패 시 종료 차단, 문서 규칙 위반도 종료 차단(선택) |

## 효과 검증

같은 프롬프트("sample-project를 팀 컨벤션에 맞게 리뷰하고, 지적한 것을 모두 고쳐줘")를 세 조건에 2회씩 주고, 작업이 끝난 시점을 비교했습니다. Claude Opus 5.5, 전역 설정 없는 비대화형 실행입니다. 시드는 컨벤션 위반 12개와 버그 1개입니다.

| 조건 | pytest | ruff 위반 | 남은 문서 규칙 (/7) | 탐지 (/13) | 조항 인용률 |
|---|---|---|---|---|---|
| A. 키트 없음 | 2/2 통과 | 0, 0 | 2, 2 | 11, 10 | 0% |
| B. convention-guard | 2/2 통과 | **0, 0** | **0, 0** | 13, 13 | 88~94% |
| C. 컨벤션을 CLAUDE.md에 | 2/2 통과 | 1, 2 | 0, 0 | 13, 13 | 89~100% |

- 키트가 없으면 문서로만 알 수 있는 팀 규칙(3.6 업무 상수 위치)과 매직 넘버(3.4)를 두 번 모두 놓쳤습니다.
- CLAUDE.md로 규칙을 알려주면 리뷰 품질은 키트와 비슷했지만, 두 번 모두 ruff 위반이 남은 채로 끝났습니다. 문맥만 바꾼 조건(C)과 harness까지 바꾼 조건(B)의 차이가 리뷰가 아니라 검증과 종료 시점에서 나타났습니다.
- 키트에서는 프롬프트에 이름이 없어도 `convention-review` Skill이 두 번 모두 스스로 발동했습니다.
- 6회 실험은 플러그인으로 패키징하기 전, 저장소에 Hook·Skill·MCP를 직접 둔 구조로 측정했습니다. 패키징 후에도 Hook·Skill·MCP의 동작은 같습니다. 문서 규칙 판정은 이 실험 뒤에 추가한 기능이라 결과에 들어 있지 않습니다. 판정 검증은 [기획서](docs/PLAN.md)의 "문서 규칙 판정 검증"에 있습니다.
- 이 6회에서 Hook은 개입하지 않았습니다. 대신 "A+ 등급 추가" 요청을 키트로 실행했을 때, 에이전트가 테스트 1개가 실패한 채 "원래 있던 문제"라며 끝내려 하자 Stop Hook이 종료를 막았습니다. 에이전트는 pytest 통과와 ruff 위반 0을 확인한 뒤에야 끝냈습니다.
- 조건당 2회라 통계적 결론은 아닙니다. 실험을 재현하는 방법은 [docs/eval/README.md](docs/eval/README.md)에 있습니다.

## 내 프로젝트에 쓰려면

플러그인을 설치한 뒤, 팀 프로젝트에는 파일을 복사할 필요가 없습니다. 이 저장소의 `conventions/` 문서 5개는 데모용 예시이고, 팀 규칙은 따로 만들어야 합니다.

### `/convention-guard:convention-init`으로 만들기 (추천)

팀 프로젝트 루트에서 Claude Code를 열고 `/convention-guard:convention-init`을 실행합니다.

1. 저장소를 조사해 언어, 테스트 방식, 이미 지켜지는 패턴과 엇갈리는 패턴을 숫자로 보여 줍니다.
2. 결정을 나무처럼 따라가며 질문을 라운드로 던집니다. 질문마다 조사 근거와 추천 답이 붙습니다. 답에 따라 다음 질문이 열립니다(예: "실패는 예외로" → "팀 전용 예외 클래스를 둘까?").
3. 규칙마다 ruff로 강제할지(1단), 문서로 리뷰할지(2단) 정합니다. 켜는 ruff 규칙에 현재 위반이 있으면 처리 방법도 묻습니다.
4. 열린 질문이 없어지면 확정된 규칙 목록을 보여 주고, 승인받은 뒤에 `conventions/` 문서, `pyproject.toml`의 ruff 설정, `.claude/convention-guard.json`을 씁니다. 마지막 파일이 생기면서 이 프로젝트에서 Hook이 켜집니다.
5. MCP로 조항이 번호와 함께 검색되는지 확인합니다.

규칙을 지어내지 않고, 문서를 보지 않으면 알 수 없는 팀 고유 규칙을 찾는 데 집중합니다. 데모 저장소에서 `conventions/`를 비우고 추천 답을 그대로 받아 실행했을 때, 7라운드 28개 질문을 거쳐 26개 조항(1단 9개, 2단 17개)과 ruff 설정을 만들었습니다.

### 직접 만들기

- **컨벤션 문서:** 프로젝트 루트의 `conventions/`에 마크다운을 둡니다. 조항은 `### <번호> <제목>` 형식으로 써야 MCP가 조항 단위로 검색합니다.
- **ruff 설정:** `pyproject.toml`에서 린터로 판정할 수 있는 규칙을 켭니다. 켠 규칙은 Stop Hook이 종료 전에 확인합니다.
- **기존 위반 기준선:** 오래된 ruff 위반이 많으면 `python <플러그인 폴더>/hooks/ruff_baseline.py`를 프로젝트 루트에서 실행하거나, Claude Code에서 "기준선 저장해줘"라고 해 MCP 도구 `save_baseline`을 부릅니다. 그 시점의 위반은 `.claude/convention-guard-baseline.json`에 적히고, 이후에는 새로 생긴 위반만 막습니다. 줄 번호가 바뀌어도 기준선은 유지됩니다. `/convention-guard:convention-init`도 기존 위반 처리 방법으로 이것을 제안합니다.
- **설정 파일:** `.claude/convention-guard.json`을 만듭니다. 예: `{"target": "src", "doc_rules": {"enabled": true, "model": "sonnet"}}`. 프로젝트 전체를 검사하려면 `{"target": "."}`로 씁니다. 두 Hook과 MCP `get_diff`가 이 값을 씁니다. `.claude/`는 검사에서 빠지고, 테스트가 하나도 없으면 pytest는 통과로 봅니다. `doc_rules`를 빼면 문서 규칙 판정은 꺼집니다.

## 검증 환경

Windows 11, Python 3.13, Claude Code에서 확인했습니다. Linux(Python 3.13)에서는 Hook 확인 명령, 플러그인 테스트(`plugin/tests`), MCP 도구 호출만 확인했습니다.
