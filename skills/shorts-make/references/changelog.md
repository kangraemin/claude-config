# 스킬 변경 기록

## 2026-12-13 한국 가족·아기·부부 쇼츠 찾기
- 근거: 사용자 "이런영상우리는왜못찾지"(Vm5Jz30ibOk 468만, xat6fsQjrls 2,460만, EmrUi3q53Cs 1,996만). 세 채널·영상이 catalog·scanned·moments·trend에 0건이었다.
- daily_trend.py: fam 장르(몫 3)를 더했다. 지켜보는 채널(쇼츠 레포 trend/watch_channels.json)을 인기순으로 읽고 총 조회수로 줄 세운다. 다른 장르는 하루 조회수라 4~8개월 된 영상이 밀렸다.
- daily_trend.py: 태그에서 100만 넘는 한국어 영상을 찾으면 그 채널을 목록에 더한다(최대 40곳, 하루 5곳씩 돌아가며 봄).
- daily_trend.py: 상세 조회 합계가 안 늘게 다른 장르 후보를 몫의 4배에서 3배로 줄였다.
- fam만 임시 폴더로 돌린 시험: 3편 다 받아졌고 xat6fsQjrls가 뽑혔다. 전체 장르 수집은 아직 안 돌려 봤다.
- tiktok_daily.py: 한국어 가족 낱말 9개를 열어 보니 2개는 없는 주제였고 100만 넘는 카드는 '아기' 1개뿐이라 '아기'만 넣었다.

## 2026-12-13 매일 학습
- 근거: 쇼츠 레포 `trend/2026-12-13/learned.md`(https://youtube.com/shorts/A8OIBybcGbA , https://youtube.com/shorts/muaFx1hKg_o , https://youtube.com/shorts/eLAn3sdwhws 등 10편).
- format-bank: 기존 틀 5개 횟수를 늘렸다(반복+어긋남 36, 반응 얼굴 25, 고정 문구 25, 끝 해골 10, 결과 먼저 3).
- format-bank: 새 틀 5개(같은 대신 컷, Level 순위 이름, 첫 장면 빨간 화살표, 한 낱말 자막, 거꾸로 당함)를 하루 관찰로 넣었다.
- our-format.md '3일 연속 확인된 틀': 네 틀 편수를 갱신하고 "결과를 첫 2초에 먼저"를 올렸다(12/02·03·13, 순위 편 제외).
- daily_trend.py: 장르마다 목록·상세 시도·상세 실패·장르 맞음 수를 찍는다.
- daily_trend.py: 상세 조회가 112건이라 90건쯤부터 유튜브가 로그인 요구로 막았다. 그래서 맨 뒤 meme·prank가 0편이 되고 영상 받기도 실패했다(시험에서 상세 실패 meme 10/16, prank 16/16).
- daily_trend.py: 상세 조회를 장르 몫의 8배에서 4배로 줄여 56건으로 했다.
- 56건 시험 결과: 6개 장르 14편이 다 골라졌다. 하지만 상세 50건쯤부터 다시 막혀 영상 받기는 14편 중 9편이 실패했다. 줄이기만으로는 안 되고 다시 받기가 있어야 한다.
- 막힘은 10분 뒤엔 그대로였고 20분 뒤엔 풀려 있었다. 그래서 다시 받기 간격을 25분으로 했다. 25분 간격으로 9편이 다 받아지는지는 내일 실행에서 본다.
- daily_learn.sh: 틱톡 수집 뒤 빠진 편이 있으면 25분 간격으로 최대 두 번 `--refetch`한다. 실패 편 1개를 넣은 임시 폴더로 돌려 다시 받아지는 것을 확인했다.
- 3단계: 기획안 2026-12-13-idol-illit-zombie-kiss-escape 를 올렸다(Idol Unscripted, 원본 ILLIT 공식 oT_XbuY8pGk).
- 막힌 곳: eLAn3sdwhws 그네 장면의 공식 원본은 못 찾아 틀만 가져왔다.

## 2026-12-12 매일 학습
- 근거: 쇼츠 레포 `trend/2026-12-12/learned.md`(https://youtube.com/shorts/XcRshwH4CHY , https://youtube.com/shorts/VHOem7s8kR8 , https://youtube.com/shorts/iPxxn86eLq8 등 13편).
- format-bank: 기존 틀 6개 횟수를 늘렸다(반복+어긋남 33, 반응 얼굴 23, 고정 문구 23, 처음 구도로 끝 8, 틀 다시 찍기 7, 전후 변신 2).
- format-bank: 새 틀 4개(가짜 상처 들킴, 실제 ↔ 선화, 몰래 반칙하는 동물, 젤리로 바뀜)를 하루 관찰로 넣었다.
- our-format.md '3일 연속 확인된 틀': 세 틀 편수를 갱신하고 "같은 틀로 소재만 바꿔 다시 만들기"를 올렸다(12/06·10·11·12).
- daily_trend.py: 오늘 13편이 전부 download failed로 끝나 있었다. 받기를 3번까지 다시 하고 오류 글을 남기며, `--refetch`로 실패한 편만 다시 받는다. 다시 받아 13편 모두 성공했다.
- daily_trend.py: 처음 실패한 원인은 로그에 없어 모른다. 전체 수집 경로는 고친 뒤 아직 안 돌려 봤다.
- 3단계: 기획안 2026-12-12-animal-carson-opossum-dies-daily 를 올렸다(Tiny Wild Ones, 원본 @forfoxsakewildlife 3편).
- 막힌 곳: 첫 소재(꾀병 고양이와 물떼새)는 plan_overlap.py에서 고양이·새가 채널에 이미 2개씩이라 걸려 소재를 바꿨다.
- 배운 것: 틱톡 주제 페이지가 없으면 재업로드 편 설명의 @계정을 찾아 `yt-dlp --flat-playlist`로 원본 계정을 훑는다(daily-learn.md 1-2에 적음).

## 2026-12-11 머리 위 순위 목록·원본 한글은 경고로
- 사용자 12/11 원문: "순위목록이 사람머리덮는거누크게상관업ㄱ어 원본 한글자막 남아있는것도 상관없고".
- gate.py: '글자 상자가 머리 위'(cover_face)와 '영상에 원본 한글이 보임'(hangul_fail)을 실패 목록에서 빼고 '경고(실패 아님)' 줄로 찍는다(WARN_ONLY·WARNS).
- 자막 얼굴 위(sub_face)·화면 가림(box_cover)·UI 자리 등 다른 글자 검사는 실패 그대로다.
- test_gate.py: 경고 2종과 실패 유지 2종 예를 더함, 전부 통과.

## 2026-12-10 (밤) skillopt 2차 — 표준 방식·전후 측정·재발 방지
- 사용자 12/10 "ffmpeg 고수들이 제일 많이 쓰는 방법 도입해", "전 후 비교효과확실히측정해", "내가지적한것들두번다시발생안하는지 확인해", "테스트코드도 존나써".
- std_av.py 새로 만듦: 2-pass loudnorm 마감(-14 LUFS·-1.5 dBTP), sidechaincompress 덕킹, blur pad, 2초 미만 컷 자동 보정(장면 경계 안), 끝 말 늘리기(demucs 목소리), scdet·PySceneDetect·black/freeze/silencedetect·SSIM/VMAF 측정.
- make_short.py: 표준 마감을 소리 맞춤(level_out)·end_fade 뒤 맨 끝으로 옮김(앞에 두면 다시 인코딩돼 -14.7 LUFS·faststart 풀림).
- std_av.detect: 파일 끝까지 이어진 멈춤·무음을 세지 않던 버그를 고침.
- qa_short: 연예인 순위 컷 평균 상한 3.2초(12/01 참고)를 하한 2초로 바꿈(사용자 12/10 "컷단위가 짧아", "최소 2초"). our-format·variations의 짧게 쪼개기 규칙도 고침.
- req_checks: key_moment_fail(원본 설정·반전 순간 빠짐, 50 undercover), bgm_want_fail(편에 지정한 곡, 17 cm6), context의 대사 편 판정(사전형 자막 style), sub_items 사전형 4번째 칸.
- 시험: test_gate 364개, test_std_av 48개, test_video_checks 25개(lavfi 합성 영상) 전부 통과.
- 공식 문서 링크: references/std-methods.md.
- 전후 측정 중 찾아 고친 것(12/11 새벽):
  - std_av.loudnorm_2pass: 피크 때문에 linear가 dynamic으로 떨어져 nm22가 -16.0 LUFS로 나옴 → alimiter로 피크를 먼저 누르고 다시 잰 뒤 linear(최대 3번). nm22 -16.0 → -14.7.
  - req_checks.BGM_NONE: 사용자가 배경음악을 빼라고 한 편(46 mwobom-rescue "bgm빼버려"). 곡이 붙으면 bgm_want가 실패. mix_check도 이 편은 원본 음악 비율과 상관없이 배경음악 끔을 받는다(사용자 지시라서, 다른 편 기준은 그대로).
  - req_checks.music_overlap: cues.json 없는 옛 렌더는 건너뛰던 것을 make_short 규칙으로 컷 시각·배경음악 끔을 다시 계산해 본다(건너뛰기 = 통과였던 구멍).
  - sub_face.fix: 얼굴을 피하려고 자막을 쇼츠 아래 UI 자리(y 1248 아래)로 보내 gate ui_zone에 다시 걸리던 왕복을 고침. 턱 아래(UI 위까지) → 얼굴 위 → 제목 띠 밑 순서(pick_y).
  - std_av.ensure_segments: 짧은 컷을 늘릴 때 원본 장면 경계를 넘겨 다음 장면 0.5초 조각이 새던 것(husky) → PySceneDetect 경계를 fix_short_segments에 넘김.
  - req_checks.frame_size_fail 새로 만듦: 구간마다 영상 칸 크기·위치(video_h·video_y·view·fit·crop.h)를 다르게 주면 실패. nm22 옛 판 9·35와 after 첫 렌더(구간별 video_h 580~884)가 걸림 → 한 칸 900으로 다시 렌더.
  - 서브에이전트 재검토 반영: music_overlap이 못 재면(원본 없음·분석 실패·카드 구간) 통과하던 것을 실패로, finalize가 결과 음량이 목표 ±1 LUFS 밖이면 형식 실패로 적음, frame_size에서 still 구간 제외.
  - 남은 것(이번에 안 고침): ensure_segments가 구간별 source 편은 장면 경계를 못 넘김, sub_face Vision 실패 시 YuNet만으로 판정, music_overlap 규칙이 make_short와 이중 구현.
  - gate: sub_face 출력이 비면 IndexError로 멈추던 것을 실패로 적음. review.json 이름 안내를 '<영상.mp4>.review.json'으로 분명히.

## 2026-12-01
- 스킬 만들기 도구로 다시 만듦. 4단계(원본 찾기 근거 → 편집 → 화면·자막 검사 → 효과음 검사) + 매일 학습.
- 효과음: 파일 앞 무음(최대 1.7초)이 뜬금없음의 원인이었다 → 잘라 둠, qa_short.py가 60ms 넘으면 실패.
- 효과음 규칙 출처: herk-edit-kit short-form-edit(화면 사건 지도, 소리 시작점 맞춤), jc-remotion-skills remotion-sfx 4.4(한 종류 35% 이하, 30초 안 같은 소리 2회 이하, 2.5초에 1개보다 촘촘 금지).
- 원본 찾기 근거: ScrapeCreators outlier 방식(채널 중간값 대비 배수)을 yt-dlp로(find_sources.py).
- 우리 포맷 A(TOP5 카운트다운) 편집기 지원: rank 설정.

## 2026-12-01 (오후)
- 사용자 교정: 참고 3편만 보지 말고 예전에 보낸 쇼츠 링크 전부를 보라. 11/06 31편, 12/01 아침 7편, 새 4편을 모두 분석해 our-format.md를 다시 씀.
- 포맷을 여러 개(A 순위, B 직캠+자막, C 동물 해설, D 동물 말싸움)로 돌리고 잘 나오는 쪽에 몰아준다.
- 영어권 입맛 규칙 추가: 말 없이 보이는 사건만, 한국어 말장난 제외, 반응어 영어로.
- 순위형 효과음 타이밍(프레임 단위): 컷 1~2프레임 앞 팝, 또는 검은 23프레임 + 0.65초 드럼 롤(복귀 3프레임 전 끊기).
- 채널 머리는 순위형에서 끈다(4편 모두 없음). 풀 프레임 배치.
- 계정: 유튜브 @idolunscripted, 인스타 idolunscripted 가입.

## 2026-12-01 (저녁) 효과음 검사 = 화면과 소리가 어울리나
- 사용자 교정: "해당 화면에 해당 효과음이 어울리는지를 봐야지". 이전 검사는 ±0.35초에 움직임·컷이 있나만 봐서 안 어울리는 소리도 통과했다.
- 바꾼 것: 설정 sfx에 화면 사건을 적고, 사건-소리 가족 표(FIT)로 맞는지 보고, 효과음마다 앞뒤 5장을 Read로 본 기록이 있어야 통과.
- ffmpeg 최신판은 -vsync가 없다 → -fps_mode vfr(자막 장면 모음도 이 때문에 안 만들어지고 있었다).

## 2026-12-01 (밤) 순위 포맷 남은 기능 세 개
- 편집기: 검은 화면 23프레임 + 드럼 롤 전환, 하드컷 1~2프레임 앞 팝 + 컷 직전 소리 줄이기, 끝 순위표 0.77초.
- 검사기: 전환 타이밍(프레임), 목록 줄 수 = 순위 클립 수, 끝 순위표.
- 장면 뽑기 버그: 시간 창 선택이 창마다 여러 장을 잡아 장면이 밀렸다 → 프레임 번호로.
- 드럼 롤이 날카로워 압축 뒤 피크 -0.5dB → 고음 깎고 0.32로.

## 2026-12-01 (밤 2) 순위 쇼츠를 포맷 A 화면으로
- 사용자 지시 "문제다해결해": 경고 2개와 포맷 A와 다른 화면을 모두 고침.
- 편집기 `layout: rankfull`: 채널 머리 없음, 풀 프레임, 왼쪽 위 색 번호 목록(이름 누적), 검은 박스 자막, 노랑 반응, 빨강 팝.
- 자막을 3~4단어로 다시 써서 빠름 경고 해소.
- 검사기 사전: 맥 기본 사전(옛 웹스터)에 없는 현대 일상어(anymore 등) 허용 목록.
- 2인 가로 샷은 가운데 자르면 두 사람이 다 빠진다 → 말하는 사람 쪽 cx.

## 2026-12-01 (밤 3) 드라마 이음새
- 사용자 "드라마 쇼츠들 뭔가 다 끊긴 느낌인데 중간에".
- 원인: 장면을 건너뛰는 컷에서 대사 끝을 자르고, 다음 장면 소리가 갑자기 크게 시작됐다.
- make_short.py: 순위 포맷이 아니면 `seam` 기본 켬.
- 건너뛰는 컷 앞 대사 구간은 원본이 조용해질 때까지(최대 0.9초) 늘려 자른다(`keep_end`로 끔).
- 건너뛰는 자리는 소리를 0.15초 줄이고 0.06초 키운다.
- 내레이션은 앞 장면 뒤 0.25초 쉬고 시작한다(`lead`).
- 같은 날 사용자 "재밌는 파트가 진행되다가 툭 끊기는 느낌".
- 원인: 구간을 고를 때 웃음이 터지는 받아치기·이름 공개를 빼고 내레이션으로 덮었다.
- 규칙: 드라마는 원본 전체를 받아쓴 뒤 가장 웃긴 주고받기를 먼저 고르고, 그 반응이 끝날 때까지 넣는다.
- 규칙: 결말을 내레이션으로 요약하지 않는다. 원본의 펀치라인 대사로 끝낸다.

## 2026-12-01 (밤 4) 동물 순위 = 주제별 + 배경음악
- 사용자가 동물사전(@동물사전쇼츠) 쇼츠 3편을 주며 "주제별로 동물 영상 만드는 거 같은데 배경음악이랑 자막이랑 볼만함", "스킬에도 반영해 둬".
- 상위 10편(500만~1,263만) 분석: 10편 모두 배경음악 끝까지, 내레이션 0, 하드컷, 웃긴 순간만 만화 효과음.
- SKILL.md 표에 '동물 순위(포맷 A-동물)' 줄, 1단계에 주제 먼저·허락 영상만 규칙 추가. 상세는 our-format.md 포맷 A-동물.

## 2026-12-01 (밤 5) 동물 자막을 참고 꾸밈에 맞춤
- 사용자: "자막이 영상 가리는 느낌", "자막 달아주는 로직이 잘못된 거 같은데", "여전히 퀄리티 차이", "고치기만 하지 말고 스킬 반영해".
- 원인: 편집기가 자막을 가운데 한 높이에 큰 검은 상자 하나로만 그렸다. 목록·제목 꾸밈(기울임·색·흐림·그림자·훅 한 줄)도 없었다.
- 1초 장면표로는 꾸밈 차이를 못 봤고, 참고와 같은 크기 비교판에서 보였다 → `scripts/compare_ref.py`.
- 편집기: 자막 style 5종·x,y, 목록 기울임·같은 색·흐림, 그림자, `hook`. 검사기: 동물 자막 style 없음·5단어 넘음 실패.

## 2026-12-01 (밤 6) 동물 자막을 설명 줄 중심으로
- 사용자 "저 채널 영상 10개볼때 자막같은건안봣어 ? 다시봐".
- 10편을 1~2초 장면표로 다시 보니 기본은 설명 한 줄이 끝까지 깔리는 방식이었다.
- v2·v3의 "대상 옆 1~3단어"는 속마음 박스 하나만 흉내 낸 것이었다.
- 편집기에 narr·narry·think 모양과 narr_y를 넣었다.
- qa_short.py는 설명 줄 60% 이상을 요구하고 5단어 제한을 설명 줄 8단어로 바꿨다.

## 2026-12-01 (밤 7) 동물 순위 전환을 소리 없는 하드컷으로
- 사용자 "다음 순위로 넘어갈때 소리도 좀 이상하지 않아?".
- K팝 순위용 검은 화면 0.77초 + 드럼 롤이 동물 영상에 들어가 원본 소리가 툭 끊기고 드럼만 났다.
- 동물 순위 설정은 `"transition":{"type":"cut","sfx":null,"duck":0.08,"fade_in":0.04}`. (12/02 잘못 알아들은 것으로 판명, 아래 12/02 참고)
- qa_short.py는 동물 순위에 검은 화면 전환이 있으면 실패로 잡는다.

## 2026-12-01 (밤 8) 연예인 순위를 돼지감자 틀로
- 사용자 "이채널에 영상들도 바바 연예인영상 난 이런걸원햇음", "10개정도보고 스킬수정해".
- 쇼츠 13편을 1초 장면표로 봤다(3편은 받기 실패라 다음 순위로 채움).
- 기본 자막이 출연자 대사를 옮긴 흰 박스라 K팝 포맷 A의 3~4단어 반투명 박스와 다르다.
- 편집기에 line·who·redbox·boom 모양과 line_y(기본 1300)를 넣었다.
- our-format.md에 "포맷 A-연예인"을 새로 썼다.

## 2026-12-01 (밤 9) 연예인 순위 영상 짜임
- 사용자 "돼지감자 저거 자막뿐만 아니라 영상 구성도 보라고".
- 13편 컷 길이를 재고, 순위 목록이 채워지는 때를 1초 장면표로 읽었다.
- 컷 평균 1.6~3.1초, 항목 3~15초, 항목마다 2~5컷(주고받는 얼굴·확대·끼워 넣기), 0초 시작, 1위 반응에서 끝.
- 편집기: 한 순위를 여러 구간으로 나눠도 순위 개수를 1개로 센다.
- 검사기: 연예인 순위 컷 평균 3.2초 넘음·검은 화면·대사 자막 60% 미만 실패. 예전 K팝 순위 영상은 컷 평균 5.5초라 실패로 잡힌다.

## 2026-12-01 (밤 10) 참고 쇼츠 분석 다섯 항목 고정
- 사용자 "앞으로 쇼츠 주면 이거 다섯 개는 반드시 분석하도록 해".
- 왜 재밌나, 영상 구성, 배경음악, 효과음, 자막을 SKILL.md에 필수 항목으로 넣었다.

## 2026-12-01 (밤 11) 돼지감자 다섯 항목 분석
- 사용자 "영상구성이랑 내용 효과음 배경음악 재미요소 등등 전부 다 분석하라고".
- 13편을 목소리·배경 분리, 받아쓰기, 효과음 분석으로 다시 봤다.
- 배경음악은 12편이 한 곡을 끝까지 깔고, 대사보다 5dB쯤만 작다.
- 효과음은 10초에 2개쯤이고 컷의 "퍽"과 빨간 박스 순간 소리가 중심이다.
- our-format.md 포맷 A-연예인 소리 부분을 고쳤다.

## 2026-12-02 동물 순위 시바 거부 편
- 사용자 "동물쇼츠 새로 하나 만들어서 줘봐".
- 일본 틱톡 원본의 박힌 자막·검은 띠 틀을 다루는 법을 포맷 A-동물에 적었다.
- 첫 렌더에서 설명 줄이 흐림 띠 위에 안 앉고 속마음이 제목 띠에 걸렸다(원본 좌표로 잡아서).
- 검사기 어울림 표에 고개 홱·몸 돌리기 = whoosh를 넣었다.

## 2026-12-02 순위 전환 소리 빠짐 원인
- 사용자 "순위 넘어갈 때 소리가 없음", "효과음 항목에서 걸렸어야 정상 아냐".
- 원인 1: 12/01 동물사전 분석이 휙 소리만 찾고 컷의 짧은 타격음을 놓쳐 "하드컷, 휙 소리 없음"으로 적었다.
- 원인 2: 밤 7 드럼 롤 지적을 받고 전환을 무음(sfx:null)으로 바꿨다.
- 원인 3: 검사기가 소리 없는 순위 전환을 "통과"로 적었다. 넣은 소리만 검사하고 빠진 소리는 안 봤다.
- 사용자 "그 짧은 소리가 이상하다고 한 거면 내가 준 영상과 같은 소리를 찾아 넣든가 많이 쓰는 효과음을 넣으라고".
- 원인 4: 밤 7의 "소리가 이상하다"를 "소리를 빼라"로 잘못 알아들었다.
- 고침: 참고 5편 순위 컷 소리를 재서 "딸깍 두 번(0.122초 간격)"을 찾고 같은 소리 dclick_0을 만들었다.
- 검사기: 순위 전환 무음은 실패, dclick은 컷 직후 0~8프레임이어야 통과. 원본 음악이 센 구간은 bgm_off.

## 2026-12-02 효과음은 참고 영상에서 찾는다
- 사용자 "효과음 모음 사이트가 있으니까 거기서 찾으면 되잖아", "하나로 정할 게 아니라 참고할 만한 영상들의 효과음을 쓰는 게 맞지".
- 잘못: 딸깍 하나를 두 번 이어 붙여 소리를 만들고, 그걸 동물 순위 기본 소리로 못 박았다.
- 고침: scripts/ref_sfx_match.py(참고 소리 ↔ 사이트 후보 맞추기). 1위 원본 구간을 그대로 쓴다.
- 검사기: 순위 전환 소리에 transition.ref(참고영상@시각)가 없으면 실패.

## 2026-12-02 동물사전 앵무새 편 3종 비교 반영
- 사용자 지시: "동영상 맞춰보면서 자막위치랑 자막애니메이션이랑 효과음같은거 다 학습해서 스킬에 반영".
- 박스 자막 즉시 등장·소멸, 자막 크기는 참고 글자 폭으로, 손글씨 테두리 6%, 소리 교차상관 상수 오프셋, 원본 음량 RMS 맞춤을 our-format.md 포맷 A-동물에 넣었다.
- SKILL.md에 3종 비교 절차 칸을 새로 만들었다.

- 12/02 동물사전 5편 3종 비교 종합 반영: 30fps 시각 재측정, 해상도 환산, header parts·옛 형식 경고, RMS 윤곽 효과음 판정, 딸깍 쌍 검출, 재업로드 라벨 덮기, df 2GB 확인. eval(계획) 새 스킬 8/8 vs 이전 5/8.
- 12/02 외국인3 6편·국뽕 5편·가무리 4편 3종 비교 반영: references/foreign-react-clips.md 새로 만듦, kr-foreign-clips.md에 국뽕·가무리 비교 규칙 추가, krabroad 형식 스크립트 4개 scripts/로, build_raw 임시폴더 삭제·2GB 확인. eval(계획) 새 7/9 vs 이전 2/9.
- 12/02 연예인(돼지감자) 5편 3종 비교 반영: our-format.md 포맷 A-연예인에 잰 값(박스 y1251·너비+48·잉크 1.17배·첫 자막 28px 슬라이드·목록 x22 y440), tv_embedded 1080p 받기, 자막 재기 도구와 채널 스크립트 목록을 SKILL.md에. eval(계획) 새 9/9 vs 이전 2/9.

## 2026-12-02 매일 학습 (trend/2026-12-02)
- 10편 표는 쇼츠 레포 trend/2026-12-02/learned.md에 있다.
- format-bank.md에 3개 틀을 더했다: 같은 일 3번+마지막 어긋남(5편), 사건↔반응 얼굴 교차(3편), 결과 먼저(1편).
- 근거: https://youtube.com/shorts/pTkmkmNAtNA , https://youtube.com/shorts/apIWvoJOeH4 , https://youtube.com/shorts/r3FcObQM1NU
- 하루 근거라 SKILL.md 규칙으로는 아직 안 올렸다(3일 규칙).
- 다시 만들기(kp): episodes/kp-en-family-calls-hook.json, 첫 2초에 2위 "Hmm... well." 미리 보기.
- qa_short.py FIT 전환 줄에 thud_ref 추가: 돼지감자 BLcnQ3D0qyY@3.517 컷 '퍽'을 ref_sfx_match로 맞춘 소리(gulp_1.wav@1.510, 점수 0.16).
- qa_short.py 자막 겹침: 대사 박스 바로 위 60~110px의 화자 괄호(who)는 짝으로 보고 겹침에서 뺐다. subs.jpg로 안 겹침 확인, 같은 높이 겹침은 계속 실패.
- 만들다 막힌 곳: 예전 편(family-calls)은 화면 아래·위 한글 그래픽(글쎄!·울 엄마 못 말려·방송 로고) 가림 좌표가 실제 위치와 달랐다. 가림은 원본 프레임에 10% 격자를 그려 보고 잡는다.

## 2026-12-02 인기 이유를 웃음 하나로 보지 않기
- 사용자 "무조건 웃긴 게 다가 아니라 인기 많은 이유들을 찾는 방향으로 스킬을 수정해". 계기: 고양이 마지막 인사(iq2iYzywj-M, 237만, 슬픔·감동).
- SKILL.md 1단계: 튄 영상마다 감정 종류(웃김·슬픔·감동·놀라움·자부심)를 먼저 적고, 많이 터진 이유 쪽으로 주제를 고른다.
- 참고 분석 1번 "왜 재밌나"를 "왜 인기 있나"로 바꿨다.
- clip_catalog.py에 `--why`(인기 이유) 칸을 필수로 넣었다.
- daily_trend.py 동물·포맷 태그에 animalrescue·wholesome·emotional을 더했다.

## 2026-12-03 매일 학습
- 근거: `trend/2026-12-03/learned.md`(https://youtube.com/shorts/gSv9uzdAH-Q , https://youtube.com/shorts/PfFIPDvhRTc , https://youtube.com/shorts/I2N3LF0iN0k 등 10편).
- format-bank: 새 틀 2개(나쁜 일·이별 → 따뜻한 결말, 고정 문구 하나), 기존 틀 3개 횟수 늘림. 3일 반복이 없어 SKILL.md로 올린 틀은 없음.
- SKILL.md·daily-learn.md: "받아쓰기 모델 없음"은 틀린 말이라 고침. mlx-whisper·demucs 실행법을 적음.
- SKILL.md: 나레이션 구간은 나레이션 길이에서 잘린다는 줄을 더함(만들다 걸림).
- 만든 편: dr-en-1988-dad-bag (원본 https://www.youtube.com/watch?v=amjHSdDS17A ).
- find_sources.py: -h나 빈 실행이 ValueError로 죽던 것을 사용법 출력으로 고침.

## 2026-12-04 매일 학습
- 근거: `trend/2026-12-04/learned.md`(https://youtube.com/shorts/ECwAhmpguh4 , https://youtube.com/shorts/Hwjai8X7v04 , https://youtube.com/shorts/M1fL0s-Oc3g 등 10편).
- format-bank: 4개 틀의 본 횟수를 늘렸다.
- our-format.md: 3일 연속 틀 3개(반복+마지막 어긋남, 사건↔반응 얼굴, 고정 문구)를 올렸다.
- SKILL.md 1단계: 틱톡 찾기와 허용 확인, 원본 노래 분리, 박힌 글씨 자르기, 구간 첫 자막 네 줄을 더했다.
- scripts/tiktok_find.py를 새로 만들었다(정적 HTML에는 영상 링크가 없어 브라우저로 읽음).
- 만든 편: an-en-forgot-owner-top5. 영어권 검수에서 자막 3곳을 고쳤다.
- tg_send_video.sh: 50MB 넘는 파일은 보내기 전에 멈추고 줄이는 법을 알려 준다(50.8MB 전송 실패).

## 2026-12-05 스킬 전체 검토
- 12/05 전체 검토(skill-creator): 유튜브 받기 규칙을 tv_embedded 1080p로 고침(기본 -f는 360p만 옴), 참고 쇼츠 구간 찾기 `ref_locate.py` 추가(via2 산타 편에서 참고 43초가 쓴 원본 7구간을 찾음), 재업로드 쇼츠를 받으면 공식 원본 + 참고 구간을 뼈대로 하는 절차를 1단계에 넣음, scripts/-h.sep 빈 폴더 지움.
- 12/05 전체 검토(독립 에이전트 20건): 순위 포맷·화면 배치를 references/rank-format.md로, 소리 규칙을 references/audio-rules.md(포맷별 배경음악 표)로 옮김. 영상 크기 기준 표(실패 40%·목표 60%·연예인 75%), 흐림 기본 0·최대 5%, 확대로 원본 자막 치우기 금지 통일. 구간 끄기 bgm_off·효과음 고정 vol 지시 삭제. Viral in Asia 이름 정리, 포맷 N·도구 목록·description 트리거(외국에 보내·더우인·원본 구간) 추가.

## 2026-12-05 매일 학습
- 근거: `trend/2026-12-05/learned.md`(https://youtube.com/shorts/QwepCa6rtRU , https://youtube.com/shorts/pgKkPzz3a8k , https://youtube.com/shorts/Jd4RWwcGNgI 등 10편).
- format-bank: 기존 틀 5개 횟수를 늘렸다(반복+어긋남 16, 반응 얼굴 12, 고정 문구 9, 따뜻한 결말 6, 처음 구도로 끝 7).
- format-bank: 새 틀 3개(단계 번호 1.0→2.0→3.0, 줄마다 색 낱말, 자막 3단 기대→현실→과부하)를 하루 관찰로 넣었다.
- our-format.md '3일 연속 확인된 틀': "나쁜 일 → 따뜻한 결말"을 올렸다(12/03~05).
- 만든 편: kp-en-nakyung-hockey-handicap (원본 https://www.youtube.com/watch?v=j1jva6KxyGE ). 코치 핸디캡 1.0~4.0 반복, 끝까지 짐.
- make_short.py credit_png: 긴 출처가 520px 상자 밖으로 잘리던 것을 글자를 줄여 넣게 고쳤다("ee Nakyung ... EP.0" 잘림).
- 만들다 막힌 곳: 원본에 움직이는 작은 한글 괄호 글씨((삐빅))는 cover 좌표가 프레임마다 어긋났다. 그 구간을 빼고 앞 장면으로 바꿨다.
- 12/05 재확인 반영: 구간 bgm_off·고정 vol 남은 곳 삭제, kp 편 예시 값을 실제 파일 값으로, 배경음악 8·12dB는 참고 실측이고 우리 규칙은 5dB±2(gate.py)로 명시, 포맷 N 배경음악 줄 추가.

## 12/05 컷은 항상 문장 끝에서
- 사용자: "사람이 말을 하다가 말어 전부 다", "항상 문장끝으로 짜르도록해 스킬수정해".
- speech_snap.py가 렌더러 8개 설정 형식을 다 읽는다.
- 렌더러가 시작할 때 경계를 자동으로 고치고, gate.py가 모든 편을 다시 검사한다.

## 12/05 참고 분석에 '왜 재밌나' 추가
- 사용자: "내가 참고자료 줄 때 이게 왜 재밌는지도 분석해, 그렇게 하도록 스킬도 수정해".
- SKILL.md 참고 분석 항목을 다섯에서 여섯으로 늘렸다(0번 왜 재밌나).
- 12/02에 1번을 "왜 인기 있나"로 넓힌 건 그대로 두고, 재미 장치는 0번에 따로 적는다.

## 2026-12-06 매일 학습
- 근거: `trend/2026-12-06/learned.md`(https://youtube.com/shorts/yXK9u1Cf5ow , https://youtube.com/shorts/vpEVLAAfdBg , https://youtube.com/shorts/Tbbid8_cQD8 등 10편).
- format-bank: 기존 틀 5개 횟수를 늘렸다(반복+어긋남 21, 반응 얼굴 15, 고정 문구 12, 따뜻한 결말 7, 줄마다 색 낱말 3).
- format-bank: 새 틀 2개(끝 해골 이모지 4편·이틀, 같은 채널이 터진 틀 다시 찍기)를 넣었다.
- our-format.md '3일 연속 확인된 틀': 네 틀의 편수와 12/06 근거를 갱신했다. 새로 올린 규칙은 없다.
- 만든 편: dr-en-dearfriends-revenge (원본 https://www.youtube.com/watch?v=gNCfUM5ZjJo , 500.9만). 딸 때린 사위 차를 아버지와 친구가 긁는 복수, 52.6초.
- our-format.md 포맷 I: 디글 공식 클립 앞뒤 카드 빼기, 끝 카드에 걸린 펀치라인은 마지막 프레임 멈춤 + 원본 소리 이어 붙이기, 사람 없는 핵심 삽입 컷 예외 적는 법을 더했다.
- SKILL.md 2단계: stack 배치는 top·sub_y를 무시하고 stack_sub_h·stack_y로 맞춘다는 줄을 더했다.
- 만들다 막힌 곳: 첫 렌더 LAYOUT FAIL(위 56px), 소개 카드 노출, 끝 카드가 펀치라인을 덮음, 이름표 괄호가 엉뚱한 사람 위에 뜸.
- gate에서 막힌 곳: must_show 없음, 배경음악 끔인데 원본 음악 41%(기준 50%)라 sneaky-snitch를 깔았다, 첫 자막이 얼굴 위(sub_face fix), 남편 차 삽입 컷 2.5초 사람 없음(no_person_ok).


## 12/06
- 채널 분석은 최소 10편(상위 7+하위 2~3) 장면판을 다 본 뒤 보고한다. 사용자 "앞으론 채널분석은 최소 10개보도록해".

## 2026-12-07 지적 재검토 반영
- 사용자 "지적했던 것들 원본 다시 보면서 다 기록하고 스킬에 반영해", "내가 링크 준 쇼츠들이 정답임".
- SKILL.md 맨 앞에 품질 정답=참고 쇼츠, 재미 구성 규칙 추가. 상세 근거는 `references/review-1207-rules.md`.
- gate.py 새 검사: cut_fail, fun_kind_fail, fun_order_fail, black_fail, tail_fail, no_subs_fail, ref_bgm_fail, watermark_fail. bgm 중복 최근 5편, title_sub 최근 10편 3어절 겹침으로 강화.
- 검증 개편: 판정자 3명 다수결, 참고 장면판과 나란히 vs_ref, 지시문 고정(--verify-prompt), 판정 재사용·질문 예외 문구 금지를 기계로 막음.

## 12/07 블라인드 3회차·산 일본어 편 반영
- 줌 금지·참고 틀 그대로(가로 예능은 원본 높이 전부, 폭 약 0.49). 근거: 사용자 "확대그만해 / 줌 하지말라고", "이정도가딱임".
- `ko_text_ok`여도 한글 보인 장면 15% 넘으면 gate 실패. 근거: 산 일본어 편 판정자 3명 clean_screen 아니오.
- 화자·번역을 컷 얼굴·받아쓰기와 맞대기. 근거: 산을 ウヨン, いちご를 甘い柿로 적음.
- 3회차 탈락 이유(맥락 없는 반응 훅, 지어낸 괄호 해설, 제목 대사 빠짐, 모음 편 순위·의견 없음, 원경 직캠)를 review-1207-rules.md 끝 절에.

## 2026-12-09 매일 학습
- 근거: `trend/2026-12-09/learned.md`(https://youtube.com/shorts/4MeSFdZW6ac , https://youtube.com/shorts/kDp6tAE5lvA , https://youtube.com/shorts/Y39JLAG061I 등 10편).
- our-format.md '3일 연속 확인된 틀'에 "줄마다 색 낱말 하나"를 올렸다(12/05·06·09, 4편).
- format-bank: 기존 틀 횟수 갱신(반복+어긋남 25, 반응 얼굴 17, 고정 문구 14, 색 낱말 4), 새 틀 3개(점수판 숫자·따라 하기 거울·끝 정면 응시, 모두 하루 관찰).
- 3단계: 12/08 사용자 지시(기획안 먼저)에 따라 영상 대신 기획안 `2026-12-09-animal-copy-my-dog-top3`를 올렸다(Tiny Wild Ones, 클립 3개 dl=0).
- 쇼츠 레포 picker_media.py: 업로드 재시도가 ssl.SSLError(bad record mac)를 못 잡아 기획안 올리기가 세 번 죽었다. OSError 전체를 다시 시도하게 고쳤다.

## 2026-12-09 포맷 O 끊고 한 방(참고 4편)
- 사용자 12/09 "이런 거 요즘 개많이 보이던데 효과음이랑 비지엠이랑 타이밍이랑 정확하게 학습해서 쇼츠 타입으로", "사진 섞는 거나 자막이나 등등 다 봐라". 참고 juysT_dmkKA·NpkcydqDF30·50-7GIdLr3g·Q_dNUPfD75k.
- 실측: 쇼츠 레포 `docs/ref-juys/분석.md`(사진 컷 표·검은 카드·흰 번쩍·배경음악 끔/재진입·효과음 초·자막).
- our-format.md 포맷 O, variations.md 끊기(brk) 축, pick_variation.py 종류 `punch`.
- make_short.py: 구간 `card`(검은 글자 카드, 그 동안 배경음악 끔)·`still`(사진 끼우기)·`freeze`+`gray`(정지·흑백)·`flash`(흰 번쩍), 편 `bgm_resume`(카드 뒤 곡 위치), 자막 스타일 `card`·`aside`·`note`, cues.json `breaks`·`card_spans`.
- gate.py break_fail(카드 1.0~2.5초·사진 0.8~3.2초·정지 0.4~1.0초·번쩍 0.15~0.4초·카드 글자·카드 2개까지·O 길이 10~40초), black_fail은 카드 구간을 뺀다. test_gate.py 13건 추가.
- 시험 렌더(VIAvrRg-u5c 655~672초)로 고친 것: `\n` 카드 글자가 sub_png에서 죽던 것, 카드 뒤 음악 재진입이 ffmpeg 멈춤(이은 곡을 먼저 wav로), 흰 번쩍 조각이 yuv444p라 그 뒤 제목이 사라지던 것(fade 뒤 format=yuv420p).

## 2026-12-10 매일 학습
- 근거: 쇼츠 레포 `trend/2026-12-10/learned.md`(https://youtube.com/shorts/4wj5FmB3ElU , https://youtube.com/shorts/Y6HZywCAgsc , https://youtube.com/shorts/IsFkKUaEjUE 등 10편).
- scripts/daily_trend.py: yt-dlp 해시태그 목록이 view_count를 안 줘(전부 None) 0편이 나왔다. 조회수가 없으면 꼬리표별 목록 순서로 돌려 가며 후보를 뽑고, 상세는 6개 동시에 받아 하루 조회수로 줄 세운다. 다시 돌려 10편.
- our-format.md '3일 연속 확인된 틀'에 "끝 해골 💀"를 올렸다(12/04·06·10, 6편).
- format-bank: 반복+어긋남 28, 반응 얼굴 18, 고정 문구 18, 해골 6, 새 틀 2개(착각 들킴 별표 속마음·전후 변신, 하루 관찰).
- 3단계: 기획안 `2026-12-10-idol-youngji-sakura-resign`(포맷 M, 지구오락실2 ypXggT_y9ys 1063~1170초)을 올렸다. moments 8개·전체 1196초 훑음 기록.

## 2026-12-10 사이트 수정 요청 34~53 반영(사용자 "그것들 보고 스킬부터수정해")
- 원문·원인·검사 표: references/fix-requests-1210.md. SKILL.md '사이트 수정 요청 36~53 규칙' 절.
- req_checks.py 새 검사 7개: seg_min_fail(장면 2초), rank_people_fail(kp 순위 4개 이하·춤 순위 10초), people_cut_fail(kp·춤 편 양옆 잘림, YOLO), ai_source_fail(ai_check), who_word_fail(who_check), context_fail(대사 편 상황 한 줄), food_photo_fail(음식 순위 사진).
- sfx_fail: 웃음·지퍼·치솟는 소리 가족(laugh·giggle·snicker·chuckle·zip·riser·glide·boing) 전 편 금지. SKILL.md·our-format.md·kr-foreign-clips.md의 띠용·슬라이드 휘슬·웃음소리 권장 줄을 지웠다.
- gate.py break_fail 사진 컷 0.8→2.0초 하한. test_gate.py 예 24개 추가·옛 1.3초 통과 예를 2.4초로 바꿈. 전부 통과.

## 2026-12-11 매일 학습
- 근거: 쇼츠 레포 `trend/2026-12-11/learned.md`(https://youtube.com/shorts/ak6tJ2r-Fqw , https://youtube.com/shorts/MK1Ru5WPUJU , https://youtube.com/shorts/2DQ46EWPYU0 등 10편).
- 새로 3일째가 된 틀은 없어 SKILL.md 규칙은 안 바꿨다(끝 정면 응시·별표 자막은 이틀째).
- our-format.md '3일 연속 확인된 틀' 편수 갱신: 반복+어긋남 30, 반응 얼굴 20, 고정 문구 22, 해골 8(4일).
- format-bank: 같은 채널 틀 다시 찍기 4(Aura Impossible 이틀 연속), 새 틀 1개(물결·정체 숨긴 첫 장면, 하루 관찰).
- 3단계: 기획안 `2026-12-11-touching-drama-market-uncles-piggyback`(포맷 I, 우리들의 블루스 8XlGBURQ9Yk, 채널 평소의 568배)을 요즘 뭐봄에 올렸다. 드라마 전용 채널 키가 plan_push NAMES에 없어 감동 채널로 보냈다. moments 5개·185초 훑음 기록.

## 12/11 gate 영상 높이: 흐림 채움을 영상으로 세던 구멍
- 근거: 사용자 캡처(12/11, kp-en-iu20-family-top5 3위 Yeseo's dad "Daaad!")에서 영상이 화면 가운데 약 19% 띠, 위아래는 흐림 채움.
- 원인: gate.video_rows가 '움직이는 줄'로 영상 자리를 쟀다. 흐림 채움도 같은 영상이라 움직여서 화면 전체가 영상으로 잡혀 picture_fail(40%)·rank_overlay_fail(70%)을 통과했다.
- 고침: 움직이면서 선명한(라플라시안 가로 중앙값 2.5 이상) 줄이 가장 길게 이어진 칸만 영상으로 센다. 실측 흐림 줄 0.7~2.0, 영상 줄 2.5~40.
- 시험: test_gate.py에 합성 흐림 채움 띠(실패)·큰 영상(통과), 실제 렌더 프레임 fixtures/video/iu20-band-1211.npy(실패)·rankfull-ok-1211.npy(통과).
- 새로 걸린 media/out 편: kp-en-bp-roast-top3(26%), kp-en-bts-games-top4(34%), kp-en-puppy-interview-top5(33%), kp-en-undercover-dance(39%), kp-en-iu20-family-top5 옛 판(31%).
- 같은 날 iu20 다시 만들기: 원본 높이 전체·폭 42%(view·wide 0.42)로 영상 화면 76%. 춤 없는 편이 people_cut_fail에 걸려 req_checks에 people_cut_skip(날짜·사용자 원문 20자 이상, 춤 편 제외)을 더함. test_gate에 면제·비면제 3건.
- 렌더 크기: VideoToolbox q80 135초 편이 182MB라 done_push 업로드가 Broken pipe(사이트 본문 상한 약 100MB). SHORTS_VENC=x264로 렌더하면 78MB. 렌더 뒤 재인코딩은 얼굴·장면 전환 검사가 달라지니 하지 말고 x264로 다시 렌더한다.
