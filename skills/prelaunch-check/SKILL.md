---
name: prelaunch-check
description: 앱·게임·웹을 스토어(App Store·Play)·앱인토스에 심사 제출하거나 배포하기 직전에 반드시 돌리는 확인 파이프라인. 테스트 전부(iOS·Android·서버), 스토어 점검(asc validate·개인정보 매니페스트·AAB), 스크린샷·공유 이미지 숫자 검사(까만 화면·해상도·비율·실존 인물 파일), 공유 이미지가 인스타그래머블한지 블라인드 검사까지 한다. "배포 전 확인", "제출 전 점검", "테스트 다 해봐", "인스타그래머블한지", "공유 이미지 괜찮아?", "심사 올리기 전에", "배포직전까지" 같은 말이 나오면, 그리고 store-release로 제출 버튼을 누르기 전에는 말이 없어도 이 스킬을 쓴다.
---

# prelaunch-check — 배포 전 확인

왜 있나
- 2026-12-07 Drape를 테스트 없이 심사 제출했다가, 돌려 보니 iOS 테스트가 컴파일조차 안 됐고 개인정보 매니페스트가 없었다.
- 사용자: "테스트도 다 해보고 인스타그래머블한지도 확인하고 전부 파이프라인화나 스킬화해둬. 그 스킬 잘 써라 배포전에 확인하는거".
- 공유 이미지가 인스타그래머블해야 한다는 건 사용자 결정이다(decisions/hue-match/scope/paid-result-...-instagrammable...).

## 1. 설정 파일
- `configs/<앱>.json`을 만든다(예: `configs/hue-match.json`).
- 키:
  - `repo`, `name`
  - `tests`: `[{name, cwd, cmd, timeout}]`. iOS `xcodebuild test`, Android `./gradlew testDebugUnitTest`, 웹·워커 `npm test`.
  - `asc_app_id`, `ios_dir`, `aab`
  - `screenshots`, `share_images`: glob
  - `banned_names`: 실존 인물 이름. 이 이름이 들어간 파일이 스토어 이미지에 섞이면 FAIL.

## 2. 파이프라인 실행
```
python3 ~/.claude/skills/prelaunch-check/scripts/prelaunch.py ~/.claude/skills/prelaunch-check/configs/<앱>.json --out <scratchpad>/prelaunch
```
- 마지막 줄이 `RESULT: OK`여야 제출한다.
- `store:review_notes`: 심사 메모에 목적·대상, 사용법, 외부 서비스, 지역 차이, 규제 산업, 결제 내용과 실기기 녹화 영상(첨부나 링크)이 있어야 PASS다.
- 심사 이력이 적은 계정은 이게 없으면 2.1 Information Needed로 돌아온다(store-release issues A2, Drape 12/06).
- FAIL이 있으면 고치고 다시 돌린다.
- 이미 심사 중이면 빌드를 바꿔 끼우지 않는다(store-release A4).
- 그때는 다음 빌드에 고쳐 넣고 보고에 적는다.
- `--skip tests,store,images`로 단계를 뺄 수 있다.
- 단계를 뺐으면 보고에 뺐다고 적는다.

## 3. 공유 이미지 만들기
- 앱의 실제 공유 이미지 파일을 쓴다.
- 화면 캡처로 대신하지 않는다.
- Drape iOS: 시뮬레이터에서 아래 인자로 띄우면 4장(Story/Post × face/colors)이 써진다.
  - `-seenIntro YES -demoPhoto <AI 모델 사진 0.85 밝기> -unlocked YES -demoSection "Share your result" -demoShareOut <앱 컨테이너 tmp 폴더>`
- 사진은 AI 모델 사진만 쓴다.
- 실존 인물·연예인 사진은 쓰지 않는다.

## 4. 인스타그래머블 블라인드 검사
- 서브에이전트(model opus)에게 공유 이미지 파일 경로만 준다.
- 무엇을 고쳤는지는 알려 주지 않는다.
- 페르소나: 인스타를 매일 쓰는 20대이고 디자이너가 아니다.
- 이미지마다 아래를 예/아니오로 묻는다.
  1. 1초 안에 눈이 멈추나
  2. "나도 해 봐야지"가 드나
  3. 잘 받는 색과 못 받는 색의 차이가 한눈에 보이나
  4. 작은 글자가 없나
  5. 올려도 창피하지 않나
  6. 앱 이름을 알 수 있나
  7. 스토리 위아래 UI에 가리는 것이 없나
  8. 실제로 올리겠나
- 마지막에 올리고 싶은 한 장과 수정 3개를 받는다.
- 점수는 묻지 않는다.
- '아니오'가 하나라도 있으면 FAIL이다.
- 고쳐서 다시 만들고 다시 묻는다.
- 앱 기능 변경이면 사용자에게 결과부터 보고한다(memory hue-match-report-before-app-change).

## 5. 보고
- 단계별 PASS/FAIL 줄 수
- 고친 것
- 남은 FAIL과 이유
- 인스타 검사의 아니오 항목
- 형식은 짧은 제목과 `- ` 한 줄씩이다.
