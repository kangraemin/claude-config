---
name: disk-cleanup
description: 맥 저장공간을 비운다. 다시 만들 수 있는 것(다 쓴 에이전트 worktree, npm·uv·bun·pip·gradle·Xcode 캐시, .next·__pycache__·android build 같은 빌드 결과물, Unity Logs, 테스트 녹화, 지난 세션 /private/tmp 임시 폴더)만 지운다. "저장공간 비워", "디스크 꽉 찼어", "용량 정리", "캐시 지워", "빌드 캐시 정리", "ENOSPC", "No space left" 같은 말이 나오면 직접 rm 하지 말고 이 스킬을 쓴다.
---

# disk-cleanup

```
bash ~/.claude/skills/disk-cleanup/scripts/cleanup.sh          # 미리보기
bash ~/.claude/skills/disk-cleanup/scripts/cleanup.sh --apply  # 실제로 지움
```
- 미리보기로 목록을 훑고, 지울 게 맞으면 바로 `--apply`까지 한다(묻지 않는다).
- 마지막 줄에 지운 양과 남은 공간이 나온다.

## 지우는 것
- 에이전트 worktree(`*/.claude/worktrees/agent-*`) 중 `git status`가 깨끗하고 2일 지난 것. `git worktree remove`로 지워 브랜치는 남는다.
- 패키지 캐시: npm, bun, pip, node-gyp, Homebrew, gradle daemon·transforms·build-cache, Xcode DerivedData, `uv cache clean`(다른 uv가 쓰는 중이면 10초 뒤 건너뜀).
- 빌드 결과물: `.next`, `.open-next`, `.turbo`, `__pycache__`, `.pytest_cache`, `test-results`, `playwright-report`, Unity 프로젝트의 `Logs`, `android/app/build`. 하루 안에 바뀐 건 건너뛴다.
- 테스트 녹화: `~/.maestro/tests`, Playwright `test-results`.
- `/private/tmp/claude-*/<프로젝트>/<세션>` 중 3일 넘게 아무 파일도 안 바뀐 것, 휴지통.

- 코덱스 sqlite(`~/.codex/*.sqlite`): 빈 페이지가 많으면 `VACUUM` + `wal_checkpoint(TRUNCATE)`로 회수한다. 데이터는 안 지워진다(thread_history 5.2GB → 480MB, 11/28). 잠겨 있으면(코덱스 실행 중) 건너뛴다.

## 지우지 않는 것
- Downloads·Movies·Pictures 개인 파일(결혼식 영상 등). 크면 목록만 알려 준다.
- `~/.claude/projects`(세션 기록, library가 읽음), `~/.codex` 세션 기록 자체(삭제 금지, 아래 sqlite 회수만).
- `node_modules`, `.venv`, Unity `Library`(다시 받기·재임포트가 오래 걸림). 큰 것 5개만 참고로 보여 준다.
- 변경이 남은 worktree, Chrome 프로필·캐시, Playwright 브라우저(`ms-playwright`, 스크립트가 씀).

## 더 필요하면
- 위로 모자라면 `du -sh ~/* ~/.[a-zA-Z]* | sort -hr | head`로 큰 곳을 찾고, 다시 만들 수 있는지 확인한 것만 지운다.
- 손댄 worktree(`git status`가 지저분한 것)는 지우지 않고 목록만 보고한다.
- 스크립트(3일 기준)가 0.3GB만 지우면 더 짧은 기준으로 지운다(12/13 약 17GB 확보): `/private/tmp/claude-502/s/<세션>/` 중 24~48시간 안 바뀐 폴더 약 16GB, `~/.cache/plan-clips`(고르기 사이트 영상 캐시) 1~2일 지난 파일 약 2GB, `~/.cache/shorts-gate`(gate.py 장면·판정 캐시) 12시간 지난 파일 약 2GB. 모두 다시 받거나 다시 만들어진다.
- `uv cache prune`은 상주하는 claude-library MCP uvx 프로세스가 잠금을 쥐어 늘 '사용 중'으로 막힌다. `--force`는 다른 세션 도구를 깰 수 있어 쓰지 않는다.
- 쇼츠 `make_watch.py`의 `MIN_FREE`는 20GiB(21.47e9바이트)라 df가 '20Gi'로 보여도 모자랄 수 있다. 21GB 이상 확보한다.
- 디스크 여유가 몇 분 만에 22->18GB로 줄면 큰 파일이 아니라 스왑이다(`/System/Volumes/VM` 스왑파일 13GB, `sysctl vm.swapusage`). 동시 claude 세션이 많을수록 스왑이 디스크를 먹는다.
- 쇼츠 레포는 `episodes/work/<편>` 중간 작업 폴더(48시간 안 바뀐 140개, 약 8GB)와 `media/out/_skillopt`(스킬 시험 렌더 약 4GB)를 지운다. `media/out` 본 렌더는 고르기 사이트(done_info.py)가 읽어서 지우지 않는다.
