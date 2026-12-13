---
name: convention-review
description: 팀 컨벤션에 맞는지 코드 리뷰, 변경사항 검토, PR 올리기 전 점검, "코드 봐줘", "리뷰해줘" 요청을 받으면 사용한다. 팀 컨벤션 문서를 근거로 조항 번호를 붙여 지적하고 수정안을 제시한다.
allowed-tools: mcp__plugin_convention-guard_convention-guard__get_diff, mcp__plugin_convention-guard_convention-guard__search_convention, mcp__plugin_convention-guard_convention-guard__list_conventions, Read, Edit
disallowed-tools: Bash
---

# 팀 컨벤션 기반 코드 리뷰

모든 지적에는 팀 컨벤션 조항 번호를 근거로 붙인다. 근거를 찾지 못한 지적은 "컨벤션 외 제안"으로 따로 분류한다.

## 절차

1. **변경사항 확인**: `get_diff`를 호출한다. 사용자가 브랜치나 경로를 말했으면 `base`, `path`에 넣는다.
2. **규칙 훑기**: `list_conventions`로 전체 조항 목록을 본다.
3. **체크리스트 점검**: [checklist.md](checklist.md)의 항목을 하나씩 코드에 대조한다.
4. **근거 찾기**: 의심되는 곳마다 `search_convention`으로 관련 조항을 검색하고, 검색 결과의 조항 번호와 출처를 그대로 인용한다. 검색 결과에 없는 조항 번호를 지어내지 않는다.
5. **결과 출력**: [review-template.md](review-template.md) 양식대로 출력한다. 심각도 순(🔴 → 🟡 → 🟢)으로 정렬한다.
6. **수정은 승인 후**: 리뷰만 요청받았으면 코드를 고치지 않는다. 사용자가 "고쳐줘"라고 하면 그때 수정한다.

## 수정할 때 지킬 것

- 함수 이름을 바꾸면 그 함수를 쓰는 테스트와 호출부도 함께 고친다.
- 버그를 고치면 회귀 테스트를 추가한다. 팀 컨벤션에 관련 조항이 있으면 그 번호를 인용한다.
- 수정 후 Lint Hook이나 Stop Hook이 오류를 돌려주면, 그 내용을 읽고 끝까지 해결한다.
- 테스트와 린트는 직접 실행하지 않는다. 작업을 끝내려 할 때 Stop Hook이 pytest와 ruff로 확인한다.
