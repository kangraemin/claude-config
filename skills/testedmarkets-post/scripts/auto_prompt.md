testedmarkets.com 자동 발행 회차다. 사람은 없다. 묻지 말고 끝까지 하고, 결과는 파일로 남긴다.

오늘 날짜: {{DAY}}
작업 폴더(여기에만 쓴다): {{WORK}}
레포(읽기만, 고치지 않는다): /Users/ram/programming/vibecoding/수익형블로그

순서
1. `~/.claude/skills/testedmarkets-post/SKILL.md`를 처음부터 끝까지 읽고 1~4단계를 그대로 한다. 5단계(올리기)와 git·배포는 하지 않는다. 셸 스크립트가 한다.
2. 주제: `~/.claude/skills/testedmarkets-post/references/backlog.md` 1순위부터, 아직 발행 안 했고 레포 `src/content/tests/`의 기존 글과 결론이 겹치지 않는 것을 고른다. 원본이 없거나, 재실행이 안 맞거나, 버그 감사에서 숫자를 믿을 수 없으면 그 주제를 건너뛰고 다음 것을 본다. 세 개까지 봐도 없으면 SKIP.
3. 원본 대조·재실행·버그 감사(Agent, model opus)·숫자 대조(claims_check)·독립 퇴고 두 패스(Agent, model opus)를 전부 한다. 퇴고의 사실 오류·과장은 전부 고친다.
4. 글은 `{{WORK}}/<slug>.mdx`. 레포 `src/content/tests/sell-in-may.mdx`와 `buy-the-dip.mdx` 형식을 따른다. `pubDate: {{DAY}}`, `draft` 줄은 넣지 않는다. 이미지 경로는 `/images/tests/<slug>.jpg`.
5. 대표 사진은 `{{WORK}}/<slug>.jpg`(1200×630, CC0·공개 도메인, 라이선스 다시 확인). 잘린 그림을 직접 보고 주제가 보이는지 확인한다.
6. 숫자 대조를 마지막으로 한 번 더 돌린다. 남은 FAIL은 지수 이름(S&P 500)·차트 높이처럼 숫자가 아닌 것만이어야 한다.
7. 끝나면 `{{WORK}}/result.json`을 쓴다:
   {"status":"READY","slug":"...","title":"...","description_len":N,"words":N,"sources":["원본 경로"...],"rerun":"일치|건너뜀(이유)","bug_audit":"요약 한 줄","claims_fail_left":["남은 FAIL과 숫자가 아닌 이유"],"review_fixed":N}
   발행할 글이 없으면 {"status":"SKIP","reason":"..."}.
8. 원본 코드에서 버그를 찾았거나 library 노트가 원본과 다르면 library 규칙대로 기록·커밋한다.

금지
- 레포 파일 수정, git 명령, 배포, 텔레그램 전송.
- 원본에 없는 숫자, 지어낸 연구·인물, 투자 권유.
- Anthropic API 직접 호출, 스크립트 안에서 `claude -p` 호출.
