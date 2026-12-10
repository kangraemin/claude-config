---
name: sns-pause
description: SNS 자동 댓글(스레드·X 트위터 답글·맞팔, 네이버 지식iN 답변)이 크롬을 켜는 걸 멈추거나 다시 켠다. "댓글 크롬 켜는거 막아", "스레드 댓글 꺼", "트위터 답글 멈춰", "지식인 답변 멈춰", "자동 댓글 다시 해", "답글 다시 켜", "댓글 루프 상태" 같은 말이 나오면 프로세스를 직접 죽이거나 cron을 지우지 말고 이 스킬을 쓴다.
---

# sns-pause

my-sns의 3시간 루프(`drafts/src/watch_3h.py loop`, cron `watch3h_guard.sh`가 꺼지면 다시 켬)가 회차마다 크롬을 켜서 댓글을 단다.
루프를 죽이면 cron이 10분 안에 되살리므로, 루프는 두고 갈래별 멈춤 파일로 막는다.

```
bash ~/.claude/skills/sns-pause/scripts/sns_pause.sh status
bash ~/.claude/skills/sns-pause/scripts/sns_pause.sh stop reply    # 스레드·X 답글 + 맞팔
bash ~/.claude/skills/sns-pause/scripts/sns_pause.sh stop kin      # 지식iN 답변
bash ~/.claude/skills/sns-pause/scripts/sns_pause.sh stop all
bash ~/.claude/skills/sns-pause/scripts/sns_pause.sh start reply   # 사용자가 "다시 해"라고 할 때만
```

- 멈춤 파일: `~/.cache/sns-reply-paused`, `~/.cache/sns-kin-paused`. 재부팅해도 유지된다.
- stop은 지금 돌고 있는 답글 스크립트도 끈다.
- 놓친 게시 점검(텔레그램 알림)은 멈추지 않는다. 크롬을 안 켜기 때문이다.
- 확인: `cd ~/programming/vibecoding/my-sns && python3 drafts/src/watch_3h.py --dry`에 '멈춤'이 찍힌다.
- 사용자가 다시 하라고 하기 전엔 start 하지 않는다(결정 `decisions/my-sns/process/threads-x-auto-replies-paused-until-user-says-resume.md`).
- 새 갈래(예: 인스타 댓글)가 watch_3h에 생기면 같은 식으로 멈춤 파일 검사를 넣고 이 스크립트에 갈래를 더한다.
