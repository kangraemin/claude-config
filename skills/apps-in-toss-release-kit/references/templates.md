# Templates and facts

## Console release fields (checked 2026-10-05, see apps-in-toss-deploy/references/knowhow.md §3.4, §6)
- 앱 이름: ≤10 chars excluding spaces, no hyphen.
- 영어 앱 이름, 부제, 상세 설명, 출시 노트, 카테고리(게임 › sub), 검색 키워드, 고객문의 이메일 (public; owner decides).
- 로고 600×600 + 다크 모드 로고 600×600 (a full-bleed picture icon can be reused for dark).
- 썸네일 1932×828. 스크린샷 세로 636×1048 ≥3 장, or 가로 1504×741 ≥1 장.
- 게임 등급 증빙, 대표자 인감/사인 이미지, 체크박스 5개 → 검토 요청 (≈4 days) → 출시. Owner only.

## Game rating routes
1. **GRAC 직접 신청** (no store release, no testers): https://www.grac.or.kr → 개인회원 (개인사업자는 업체회원) →
   오픈마켓 등급분류 신청 → 게임 설명서 + 플레이 영상(일반 신청 기준 '각 심의 분야 최고 수위 장면을 포함한 30분 정도의
   게임요약 동영상' — 나무위키 심의 과정 문서, 공식 문서 미확인) 업로드 + 5개 기준 설문 → 수수료 입금 → 10~15일 → 등급분류증명서 PDF.
   - 개인/중소 50% 감면 (개인회원 자동). 사업자 없는 개인의 비영리 게임(전체~15세)은 '등급분류 간소화'로 면제.
     Whether a game with ads counts as 비영리 is unconfirmed — tell the owner to ask GRAC.
2. **Store IARC**: needs the URL of a game actually live on a store. New personal Google Play accounts need a closed
   test of 12 testers × 14 days first; organization accounts (D-U-N-S) are exempt.
- Toss guides: https://toss.im/apps-in-toss/blog/game_rating_classification ,
  https://toss.im/apps-in-toss/blog/self-rated_game_distribution
- Business registration is not needed to release; only for IAP products and for ads once revenue passes ~5,000원.

## LISTING.md template (Korean, 해요체, no unverifiable claims)
```markdown
# 출시용 앱 정보 (콘솔 붙여넣기용)

| 칸 | 값 |
|---|---|
| 앱 이름 | <name> (공백 빼고 N자, 하이픈 없음) |
| 영어 앱 이름 | <English name> |
| 부제 | <one line, ≈20자> |
| 카테고리 | 게임 › <퍼즐/캐주얼/...> |
| 고객문의 이메일 | **사장님이 정함** (공개되는 칸) |
| 로고 | <icon path> (600×600). 다크 모드 로고: <same or dark variant> |
| 썸네일 | thumbnail_1932x828.png |
| 스크린샷 | screenshot_1.png ~ screenshot_N.png (636×1048) |

## 검색 키워드
<8–10 comma-separated Korean search terms people actually type>

## 상세 설명
<2-line hook>

■ <feature 1 headline>
<1–2 lines>
... (4–5 features, each a real, shipped feature)

## 출시 노트 (첫 버전)
<name>을 처음 선보여요.
- <shipped feature bullets>

## 게임 등급 참고 (사장님 작업)
- 내용: <violence/sexual/gambling/chat/payment 여부> → <희망 등급>
- 신청 자료: rating/GAME_DESCRIPTION.md, rating/gameplay.mp4
```

## GAME_DESCRIPTION.md template (게임물 설명서)
```markdown
# 게임물 설명서 — <name>

## 1. 기본 정보
| 항목 | 내용 |
|---|---|
| 게임명 | <name> (영문: <English>) |
| 장르 | <genre> |
| 플랫폼 | 모바일 (토스 앱 안의 미니앱, 앱인토스. <Unity WebGL / Web>) |
| 이용 요금 | <무료 / 광고 있음 / 인앱 결제 있음 — exactly as the shipped config flags say> |
| 희망 등급 | <전체이용가 ...> |
| 플레이 영상 | gameplay.mp4 (<N>초, <what it shows>) |

## 2. 게임 개요
<what the player does, the loop, win/lose, progression>

## 3. 조작 방법
<taps/drags; hints; penalties>

## 4. 내용 정보 (등급분류 기준 5가지)
| 기준 | 내용 |
|---|---|
| 선정성 | ... |
| 폭력성 | ... |
| 범죄·약물 | ... |
| 언어 | ... |
| 사행성 | <paid items, random boxes, cash/prize rewards — be exact> |

## 5. 기타
<chat/messaging, sharing, personal data used>
```
Every line must be checked against the code/config (ads flag, IAP flag, hint counts, chat). A rating form that
understates ads or random rewards is a legal problem for the owner, not a cosmetic one.
