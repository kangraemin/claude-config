# 매일 학습 절차

사용자 요청(2026-12-01): "유튜브 쇼츠 하루에 10개씩 보고 조회수 잘 나오는 거 위주로 보고 스킬 다시 재학습시키고 쇼츠 다시 만들어 보고 스킬 수정해, 매일."
목표는 우리만의 반복 포맷을 찾아 조회수를 올리는 것이다. 10편 요약 보고서가 목적이 아니다.

## 1. 보기 (trend/<날짜>/)
- `index.md`를 읽고, 편마다 `<id>_sheet.jpg`(0.5초 간격 장면 60칸)를 Read로 본다.
- `<id>_audio.txt`로 원본 소리·음악·내레이션을 가른다(대사는 화면 자막이나 아래 받아쓰기로 읽는다).
- 편마다 적는다:
  - 첫 1~3초에 무엇으로 붙잡는가(질문·결과 먼저·이상한 장면·숫자)
  - 반복 틀(편마다 그대로인 것: 화면 배치, 자막 모양, 순위 숫자, 고정 문구, 끝맺음)
  - 편마다 바뀌는 것(소재)
  - 끝이 처음으로 이어지는가(반복 재생 유도)
  - 효과음: 몇 개, 무슨 화면 사건에 붙었는가
  - 하루 조회수와 그 이유 한 줄(웃김만이 아니라 슬픔·감동·놀라움·귀여움 중 무엇 때문인지, 사용자 12/02)

## 1-2. 틱톡 채널별 후보 읽기 (12/08 사용자 "틱톡에서 각 채널별로 올릴 만한 컨텐츠 중 조회수 높은 애들 매일 보라고")
- `trend/<날짜>/tiktok/index.md`를 연다(`tiktok_daily.py`가 모델 없이 만든다). 채널 10곳(웃음배달·놀람민국·Viral in Asia·Tiny Wild Ones·Idol Unscripted·일본·요즘 뭐봄·오늘의 동물·きょうのどうぶつ·Hola Perrito!)별 조회수 상위 표다.
- 아침 학습 시작 때 `python3 scripts/tiktok_picker_pull.py`(쇼츠 레포)를 돌려 `clips/picks.json`을 읽는다. 사용자가 폰 페이지(tiktok-picker)에서 고른 결과다. `go`(올리자) 영상부터 만들고, `no`(말자)는 쓰지 않으며, 각 항목 `memo`는 사용자 지시로 따른다. 후보는 daily_learn.sh가 push로 올려 둔다.
- 묶음 요청(`picks.json`의 `combos`, 상태 `대기`)은 그 영상들을 합쳐 한 편으로 만들고 `memo`를 지시로 따른다. 시작하면 `python3 scripts/tiktok_picker_pull.py --combo-status <id> making`, 끝나면 `... done`으로 바꾼다.
- 채널마다 '다운로드 허용'이 `허용`인 위쪽 후보를 본다. 쓸 만한 것은 그날 편 후보로 넘긴다: `clip_catalog.py find <낱말>`로 목록에서 찾아 편 JSON이나 3단계 새 쇼츠 소재로 쓴다(허용만 쓴다).
- 소재의 틱톡 주제 페이지가 없으면 재업로드 편 설명의 @계정을 찾아 `yt-dlp --flat-playlist https://www.tiktok.com/@계정`으로 원본 계정을 훑는다(12/12 주머니쥐 카슨 원본 8편을 이렇게 찾음).
- 그날 보고 고른 것과 이유 한 줄을 `learned.md`에 `## 틱톡 후보` 절로 적는다. 후보가 비었거나 건너뜀(보안문자)이 많으면 그 사실만 적고 넘어간다.

## 2. 배우기
- `trend/<날짜>/learned.md`에 위 표를 남긴다(이 파일이 있으면 그날은 끝난 것으로 본다).
- `references/format-bank.md`에 새로 본 반복 틀을 더한다. 이미 있는 틀이면 본 횟수와 하루 조회수 근거를 늘린다.
- 3일 이상 반복해 보이는 규칙만 SKILL.md나 장르 규칙에 올린다. 한 편만 보고 규칙을 바꾸지 않는다.
- 바꾼 규칙은 `references/changelog.md`에 날짜·근거 영상 링크·바꾼 줄로 적는다.

## 3. 다시 만들기
- 오늘 배운 것을 우리 포맷(`references/our-format.md`) 1편에 적용해 새 쇼츠 1편을 만든다(장르는 날마다 돌린다: kp → dr → an).
- 12/08 사용자 지시(새 편은 기획안 먼저)에 따라 먼저 `scripts/plan_push.py`로 기획안을 올린다(형식 쇼츠 레포 `docs/기획안-형식.md`). 사용자가 '제작'을 누른 뒤에 아래 만들기·보내기를 한다(12/09 반영).
- SKILL.md 순서대로 원본을 찾고, 편집하고, `scripts/qa_short.py`로 검사한다. 실패면 고쳐 다시 렌더한다.
- 텔레그램으로 보낸다: `./tg_send_video.sh <파일> "매일 학습 <날짜>: <제목> / 오늘 배운 것 한 줄"`.

## 4. 스킬 고치기
- 만들다가 막힌 곳, 검사에서 반복해 걸린 곳을 SKILL.md나 스크립트에 고친다.
- 쇼츠 레포는 설정 JSON·스크립트만 커밋한다. 스킬 폴더 변경은 changelog로 남긴다.
- 끝나면 `python3 ~/.claude/scripts/sns_tg.py done --msg "..."` 대신 위 텔레그램 영상 캡션으로 끝낸다(게시가 아니므로 SNS 봇 아님).

## 받아쓰기 (12/03 확인)
- 실행: `uv run -q --no-project --with mlx-whisper python <스크립트>`, 모델 `mlx-community/whisper-large-v3-turbo`(내려받아 둠), `language="ko"`.
- 노래가 깔린 장면은 `uv run -q --no-project --with demucs --with torchcodec --with soundfile demucs --two-stems vocals`로 목소리를 나눠 한 번 더 듣는다.
- 두 번 결과가 다른 대사는 자막을 달지 않고 그 구간을 뺀다(추측 번역 금지).
- 이 ffmpeg에는 drawtext 필터가 없다.
