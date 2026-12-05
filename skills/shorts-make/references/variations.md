# 베리에이션 고르기 (쇼츠 종류마다 어울리는 것만 골라 쓴다)

언제 여나
- 편집 설정(episodes/*.json)을 만들기 전에 연다.
- 사용자 12/05: "오늘 잘 만든 쇼츠라고 했던 것들 스킬에 반영해, 쇼츠 종류마다 어울리는 베리에이션을 취사선택하는 식으로".

왜 고르나
- 같은 채널이 매번 같은 시작·같은 소리면 보는 사람이 금방 질린다.
- 그렇다고 아무 방식이나 섞으면 안 된다.
- 직캠에 내레이션을 넣거나 감동 사연에 괄호 농담을 넣으면 그 종류가 주는 감정이 깨진다.
- 그래서 종류마다 어울리는 칸만 열어 두고 그 안에서 편마다 바꾼다.

## 1. 오늘(12/05) 좋다고 한 참고 8편
| 번호 | 참고 | 사용자 말 | 무엇을 배우나 | 분석 |
|---|---|---|---|---|
| R1 | ahi3-EpO1MI 국뽕 | "브금 안 넣다가 넣는 것도 괜찮고, 텍스트 나올 땐 텍스트 소리만" | 빨간 상자 글자 펼침 + 글자 소리만, 음악은 7초부터 | `references/audio-rules.md` 소리 베리에이션 |
| R2 | dPP_PyC5r_M 사랑빛(78만) | "첨에 나레이션만으로 시작하잖아" | 처음 1초 내레이션만, 그 뒤 음악, 16초 뒤엔 음악+짧은 상황 자막 | `docs/ref-sarangbit/분석.md` |
| R3 | _0ayKKwuWZc 랭킹웅(14.6만) | "굉장히 잘 만든 쇼츠" | 동물 순위 4→1, 장면 자막은 괄호 속마음 하나, 순위 사이 1초 검은 화면에 목록 | `docs/ref-rankingwoong/분석.md` |
| R4 | LhDno5y_EbU 무슨 말이 필요해(82.6만) | "카리나 쇼츠 이런 거" | 직캠 한 사람 꽉 채움, 글자·음악·효과음 0 | `docs/ref-mmp-wony/분석.md` |
| R5 | C7RUPqNeXnk 예능다락방(143만) | "그냥 잘라서 보여주기만 하는" | 한 장면 그대로, 흰 바탕 제목·댓글 카드·출처 줄 | `docs/ref-yenung-darakbang/분석.md` |
| R6 | y9Ls_Am2u6E 1분쉼표(구독 대비 31배) | 웃음배달 참고로 줌 | 원본 순서를 바꿔 반응 클로즈업으로 끝냄, 음악 0 | `docs/ref-1bunshimpyo/분석.md` |
| R7 | QmCdhdNoaXU 틈새지식 | 웃음배달 참고로 줌 | 신기한 현상 + 흰 둥근 박스 두 줄 해설이 2~3초마다 | `docs/ref-teumsae/분석.md` |
| R8 | nWF2g8hD2JQ 논스토브(147.7만, 구독 대비 36배) | "이런 것도" | 처음 2초 내레이션 훅 + 끝 2초 질문 내레이션, 사이는 음악과 괄호 속마음, 빨간 동그라미·스포트라이트로 짚기 | `docs/ref-nonstove/분석.md` |

## 2. 고를 축과 설정 키
시작(open)
- `cold`: 첫 프레임부터 사건, 소개 없음(R4·R5·R6). 설정 없음.
- `redbox`: 빨간 상자 글자가 한 글자씩 펼쳐지고 그동안 원본 소리 끄고 글자 소리만(R1). copy_gukppong_nm1.py `"intro": {"text","dur","reveal"}`. 이 렌더러(놀람민국)에만 있다. make_short.py의 자막 스타일 `redbox`와는 다른 것이다.
- `narr1`: 처음 1초는 내레이션만, 그 뒤 음악(R2). make_short.py `"bgm_in": 1.0`.
- `narrhook`: 음악은 처음부터 깔고 첫 2초 내레이션 한 문장으로 기대를 건다(R8 "페이커급 무빙을 보여주는 남자라는데요"). make_short.py 첫 구간 `narr`, `bgm_in` 없음.
- `hook`: 제목 위 흰 상자 한 줄 훅(동물사전, our-format.md 포맷 A-동물). make_short.py `"hook"`.

배경음악(bgm)
- `full`: 처음부터 끝까지(기본).
- `late`: 처음엔 원본 소리만, 몇 초 뒤(2초 넘게) 들어옴(R1). copy_gukppong_nm1.py `"bgm_mode": "late"`, make_short.py `"bgm_in"`.
- 시작 `narr1`의 1초 늦게 들어오는 음악은 `late`로 세지 않는다. 그때 bgm은 `full`로 적는다.
- 음악 크기는 고르는 칸이 아니다. 깔면 mix_check가 말소리보다 5dB 작게 맞춘다(audio-rules.md). R3 음악이 약한 건 이 규칙 안에서 따로 고르지 않는다.
- `off`: 없음(R4·R6). 원본 음악·배경 소리가 많으면 렌더러가 알아서 끈다(audio-rules.md).

장면 자막(subs)
- `narr+think`: 설명 줄이 1~2초마다 + 작은 괄호 속마음(동물사전). make_short.py style `narr`·`think`.
- `narr`: 설명 줄이나 내레이션 자막만, 속마음 없음(옛 동물 편 dog-baby, R2 앞 16초). make_short.py style `narr`.
- `think`: 설명 줄 없이 괄호 속마음 하나만(R3). make_short.py style `think`만 쓴다. qa의 '설명 줄 60% 미만' 경고는 이 선택이면 무시한다.
- `line`: 대사 번역(돼지감자·R6). 
- `boxnote`: 흰 둥근 박스 두 줄 해설이 2~3초마다(R7). 지금 렌더러에 전용 스타일이 없다, 쓰려면 먼저 만든다.
- `narr+green`: 내레이션 자막(흰) + 원본 사람 말은 초록(R2). 지금 렌더러에 초록 스타일이 없다, 쓰려면 먼저 만든다.
- `none`: 글자 없음(R4).

화면 틀(frame)
- `band`: 위 검정 띠에 제목, 그 아래 영상(돼지감자·R3·R8). make_short.py `rankfull`·`stack`.
- `full`: 글자 없이 화면 전체가 영상(R4).
- `white`: 흰 바탕에 채널 머리·제목·영상·실제 댓글 카드·출처 줄(R5·R7). 댓글 카드는 make_short.py `comments`에 있지만 흰 바탕 틀은 아직 렌더러가 없다, 쓰려면 먼저 만든다.

끝(end)
- `plain`: 장면이 끝나면 그냥 끝(기본).
- `ask`: 끝 2~3초 내레이션 질문으로 답을 안 주고 댓글로 넘김(R8 "승자는 누구일까요?"). 내레이션 렌더러(make_short.py 마지막 구간 `narr`)로 만든다.

짚기(mark, 한 장면형)
- `none`: 없음(기본).
- `circle`: 빨간 동그라미로 손·물건을 짚음(R8). copy_gukppong_5T8g59TbJCs.py `circle_png`.
- `spot`: 사람 둘레만 밝히고 나머지 어둡게(R8). copy_gamuri.py `spot_png`.
- make_short.py에는 아직 없다. 쓰려면 위 함수를 옮겨 온다.

순위 전환(trans, 순위형만)
- `cut`: 하드컷 + 딸깍·팝(동물사전·돼지감자). `"transition": {"type": "cut", ...}`.
- `black`: 약 1초 검은 화면 + 소리(R3, ref-new4). `"transition": {"type": "black", "frames": 23~30, ...}`.

## 3. 종류별로 열어 둔 칸
| 종류(포맷) | 시작 | 배경음악 | 장면 자막 | 전환 |
|---|---|---|---|---|
| 동물 순위(A-동물) | hook, cold | full, late | narr+think, narr, think | cut, black |
| 동물 감동·구조 사연(C·C2) | narr1, cold | late, full | narr, narr+green | - |
| 연예인 순위(A-연예인) | cold, hook | full | line | cut |
| K팝 직캠(E)·아이돌 한 장면(M) | cold | off | none, line | - |
| 국뽕(놀람민국) | redbox, cold | late, full, off | line | - |
| 해외바이럴(웃음배달)·Viral in Asia·한중일 영상 소개 | cold | off, late | line | - |
| 신기한 현상·지식 | cold | off, full | boxnote | - |
| 동물 한 장면(놀라움·웃음) | narrhook, narr1, cold | full | narr+think | - |
| 한 장면 그대로(N) | cold | off | line | - |
- 화면 틀(frame)은 한 장면 그대로(N)·신기한 현상에 `white`·`band`, K팝 직캠에 `full`을 연다. 나머지 종류는 `band`다.
- 한중일 영상 소개(사용자 12/05 RUBbs1FvXV4 "이런 것도 외국에 보내면 되잖아")는 Viral in Asia 줄을 쓴다.
- 끝(end)과 짚기(mark)는 지금 동물 한 장면에만 연다: end `ask`·`plain`, mark `circle`·`spot`·`none`. 다른 종류에 열려면 참고를 찾아 근거를 적고 pick_variation.py CELLS도 같이 고친다.
- end `ask`는 내레이션으로 만들므로 자막에 `narr`가 들어간 칸(`narr+think`)과 같이 쓴다.
- 칸에 없는 조합은 쓰지 않는다.
- 예: 직캠에 narr1·redbox를 넣지 않는다(R4는 글자 0개가 매력이다).
- 예: 동물 순위엔 내레이션 목소리가 없어 narr1을 쓸 수 없다(SKILL.md 동물 순위 줄).
- 예: 감동 사연에 think 농담 괄호를 넣지 않는다(R2는 따뜻함이 감정이다).
- 원본 음악·배경 소리가 많으면 칸과 상관없이 배경음악은 off가 된다(audio-rules.md 50%·국뽕 25% 규칙).

## 4. 고르는 법
- 편 설정에 고른 것을 적는다: `"variation": {"open": "narr1", "bgm": "late", "subs": "think", "trans": "black"}`(한 장면형은 `"end"`·`"mark"`도).
- 그 값에 맞는 실제 키(`bgm_in`·`intro`·`bgm_mode`·`transition`·자막 style)도 같이 넣는다. `variation`은 기록일 뿐 렌더러가 읽지 않는다.
- 고르기 전에 `python3 scripts/pick_variation.py <종류> <채널 접두어>`를 돌린다.
- 접두어는 그 종류 편만 잡히게 준다. 편 파일 이름도 종류가 드러나게 짓는다.
  - 동물 순위 `an-en-`(…-top5), 동물 한 장면 `an-en-moment-`, 동물 사연 `an-en-story-`.
  - 놀람민국 `nm`, 웃음배달 `vb`, Viral in Asia `via`, K팝 직캠 `kp-en-fancam-`, 연예인 순위 `kp-en-`.
- 이 스크립트는 그 채널 최근 편들이 쓴 조합을 보여 주고, 직전 편과 다른 조합을 하나 추천한다.
- 같은 채널에서 직전 편과 같은 조합을 연달아 쓰지 않는다(사용자 12/05 "여러 베리에이션으로 할 수 있게 선택하자").
- 장면에 맞는지가 먼저다. 추천이 장면과 안 맞으면(예: 첫 장면이 바로 터지는 사건인데 narr1) 칸 안의 다른 것을 고른다.
- 렌더러가 아직 없는 선택(boxnote·narr+green)을 고르면 그 스타일을 먼저 만들고 참고와 compare_ref.py로 대조한다.
