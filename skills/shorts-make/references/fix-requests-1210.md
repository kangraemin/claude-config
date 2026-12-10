# 사이트 수정 요청 34~53 (12/09 밤~12/10, 사용자 원문 → 원인 → 막는 검사)
12/09 규칙(fix-requests-1209.md)을 편마다 손으로만 고치고 검사로 안 만들어서 같은 지적이 하루 만에 되풀이됐다.
아래 검사는 전부 `scripts/req_checks.py`에 있고 gate.py가 부른다. 틀린 예는 `test_gate.py` '12/10 사이트 수정 요청' 줄.

| 번호·편 | 사용자 원문 | 원인 | 검사 |
|---|---|---|---|
| 35 nm22 | 맨끝에 말이 좀 짤린다 … 실제 서울 자율운행버스 정보 사진 한장 (거짓정보있르면안됨) | 끝 컷을 말 중간에 끊음, 끝 마무리 정보 없음 | speech_snap, 장면판(사실 카드는 출처 확인한 내용만) |
| 36 husky | 맨끝에 웃는소리 극혐이야 빼 / 사진들이 중간에나오는게 너무 짧아 | 웃음 효과음, 사진 컷 0.8~1.3초 | sfx_fail(laugh 가족), break_fail 사진 2.0~3.2초, seg_min_fail(사진·그림·구간 2초. 검은 글자 카드 1.0~2.5초·정지·번쩍은 break_fail 길이만 따름 — 기준 하나) |
| 37·44 janmang | 말나오는 부분부분이 너무짧음 / 장면 하나 쓸거면 최소 2초 … 말 입술 안보이자나 | 1~1.5초 컷을 이어 붙임 | seg_min_fail(2초) |
| 38 quiet-cats | 종이는 움직이는 사냥감이라서ㅜ … 말할거면끝까지하던가 | 끝 설명 자막이 말 중간에 끊김 | speech_snap, context_fail |
| 39·40 puppy·2x-dance | 자막이얼굴을 다가리잖아 / 자막이 얼굴을 자꾸가려 | 정면 큰 얼굴만 찾음 | sub_face·cover_face(장면판 옆얼굴 확인) |
| 40 2x-dance | 영상하나하나가 너무짧게끊겨서 춤 하나도안보여 top 5 말고 top4 | 순위 5개를 짧게, 컷 짧음 | rank_people_fail(kp 4개 이하, 춤 한 순위 10초), seg_min_fail |
| 41 husky | 좀 더 길게해 원본 뒤에 더있을거같은데 / 장난감 발견한 허스키도 그림으로 | 원본 뒤 이야기 안 봄 | must_show(원본 끝까지 훑고 적기) |
| 42 us-food | bgm이 너무 크고 안어울려 / 뭘먹는지 … 사진으로 보여줘 | 음식 사진 없음 | food_photo_fail, mix_check |
| 43 husky | Mom 맞아 ..? 남자목소린데 ? 그냥 주인, 사람 | 관계 단어를 확인 없이 씀 | who_word_fail(who_check 근거) |
| 45·46 mwobom-rescue | bgm개씹좆같고 / bgm빼버려 중간중간에 bgm이있네 | 원본 음악 구간과 우리 곡이 섞임 | music_overlap_fail·mix_check |
| 47 iu20 | 처음에 얼굴이안보이자나 / 누구야 누구야 장면 / top5 말고 top3 | 첫 장면 얼굴 없음, 핵심 장면 빠짐, 순위 많음 | identity_fail·faceless_fail, must_show, rank_people_fail |
| 48 janmang | 2등짜리 퍼그 저거 개 ai영상이잖아 | 개인 영상 AI 여부 안 봄 | ai_source_fail(ai_check 근거) |
| 49 cm1 | 웃는소리랑 이이이이익 지퍼올리는소리 … 다른애들효과음뭐썼는지보고 배워 | 참고 없이 만화 효과음 | sfx_fail(laugh·zip·riser·glide·boing 가족) |
| 50 undercover | 산이가 나오는장면이빠진거같은데 … 길어져도되니까 | 참고 장면 빠짐 | must_show_fail |
| 51·52 2x-dance·bts-games | 춤추는게 안보이면어떡해 양옆을 길게하더라도 / 춤이 안보이잖아 | 16:9 원본을 세로로 꽉 채워 양옆 사람이 잘림 | people_cut_fail(kp·춤 편, YOLO 사람 상자가 칸 양끝에 닿은 장면 25% 넘으면 실패 → "view": 1.0) |
| 53 bp-roast | 말이 끝까지안가잖아 왤케 컷단위가 짧아 / 뭘말하는영상인지 모르겠어 | 1.5초 컷, 상황 설명 없음 | seg_min_fail, speech_snap, context_fail(순위 첫 2초 style situ 한 줄) |

## 실제 편에 돌린 결과(12/10, 고치기 전 판)
- seg_min_fail: 2x-dance·bp-roast·us-food·iu20·bts-games·cm1·undercover 실패.
- rank_people_fail: us-food·iu20 실패(TOP5).
- people_cut_fail: media/out 2x-dance 15/16·bts-games 13/16·iu20 13/15·bp-roast 14/16 장면에서 사람이 양끝에 잘림.
- ai_source_fail: janmang·husky·cm1(ai_check 없음). who_word_fail: iu20 "Mom", undercover "grandpa".
- context_fail: us-food·iu20. sfx_fail: janmang boing_0, husky refboing_0.
