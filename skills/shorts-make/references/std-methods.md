# 표준 방식(12/10 skillopt) — 지적 원인별로 들인 것과 공식 문서

사용자 12/10 "ffmpeg 고수들이 전 세계에서 제일 많이 쓰는 방법 도입해".
지적의 원인을 막는 것만 들였다.
링크는 12/10 실제로 열어 본 공식 문서다.
숫자에 출처가 없으면 "공식 확인 안 됨"으로 적었다.

## 1. 짧은 컷·말 중간 끊김(37·44·53·16·21·35·38)
- 렌더 전에 std_av.ensure_segments가 2초 미만 구간을 늘리거나 바로 이어진 같은 원본 구간과 합친다.
- 늘릴 때 장면 경계(PySceneDetect AdaptiveDetector, 실패하면 ffmpeg scdet)를 넘지 않는다.
- 번쩍·정지·검은 글자 카드는 gate BREAK_LEN 길이를 따르므로 건드리지 않는다.
- 마지막 컷은 demucs로 뽑은 목소리 RMS가 -35dB 아래로 0.2초 이어지는 곳까지 늘린다(최대 3초).
- whisper 단어 끝 시각은 실제보다 이르다(nm22 실측 650.86초 vs 목소리 끝 약 652.1초). 그래서 speech_snap만으로는 35를 못 잡았다.
- 검사: req_checks.seg_min_fail, end_cut_fail, qa_short 컷 평균 2초 하한.
- PySceneDetect detectors: https://www.scenedetect.com/docs/latest/api/detectors.html
- ffmpeg scdet: https://ffmpeg.org/ffmpeg-filters.html#scdet-1
- demucs(htdemucs, --two-stems=vocals): https://github.com/facebookresearch/demucs
- mlx-whisper: https://github.com/ml-explore/mlx-examples/tree/main/whisper

## 2. 춤·사람 잘림(24·40·51·52)
- 흐림 채움(blur pad): 원본 폭 그대로 가운데, 위아래는 같은 화면을 boxblur로 흐려 채운다(make_short.blur_pad_vf).
- 춤·아이돌 편은 people_frame이 view 1.0을 기본으로 둔다.
- 사람 추적 부드럽게 따라가기는 넣지 않았다. 우리 편은 구간마다 고정 크롭이라 흔들림이 생기지 않는다.
- 검사: req_checks.people_cut_fail.
- ffmpeg boxblur: https://ffmpeg.org/ffmpeg-filters.html#boxblur

## 3. 소리(13·25·31·42·45·46·36·49)
- 음량은 렌더 맨 끝에 2-pass loudnorm(측정 → measured_* 값으로 linear 보정)으로 맞춘다.
- 목표 -14 LUFS는 공식 확인 안 됨(업계 관례). 유튜브 고객센터에는 음량 목표 숫자가 없다.
- 트루피크 -1.5 dBTP는 gate 상한(-1 dBTP)보다 0.5dB 여유를 둔 값이다.
- loudnorm 기본값은 I -24, TP -2(공식 문서). 우리 값은 위와 같이 바꿔 쓴다.
- 배경음악은 말소리를 열쇠로 sidechaincompress(threshold 0.03, ratio 6, attack 15ms, release 350ms)로 누른다.
- threshold·ratio·attack·release 숫자는 공식 확인 안 됨(방송 더킹 관례 범위). 합성 시험에서 말 칸 음악이 14.9dB 내려갔다(test_std_av.py).
- 사용자가 빼라고 한 곳은 배경음악 0(45·46), 원본 음악 구간은 music_overlap_fail로 막는다.
- 렌더 뒤 소리 맞춤(level_out)·end_fade·amb가 다시 인코딩하므로 표준 마감(finalize)은 맨 마지막에 둔다(bp-roast 실측 -14.7 LUFS·moov 뒤로 풀림 → 고침).
- ffmpeg loudnorm: https://ffmpeg.org/ffmpeg-filters.html#loudnorm
- ffmpeg sidechaincompress: https://ffmpeg.org/ffmpeg-filters.html#sidechaincompress
- ffmpeg ebur128(peak=true): https://ffmpeg.org/ffmpeg-filters.html#ebur128-1
- EBU R128: https://tech.ebu.ch/publications/r128
- ffmpeg 음량 위키: https://trac.ffmpeg.org/wiki/AudioVolume

## 4. 자막이 얼굴 위(39·40)
- sub_face가 YuNet 정면 얼굴에 더해 Apple Vision 얼굴 상자와 몸 자세 머리(옆얼굴·작은 얼굴)를 함께 본다.
- Vision 얼굴 상자는 이마를 30% 더해 돌려주므로 위 23%를 잘라 쓴다.
- SUB_FACE_VISION=0이면 끈다.
- Apple VNDetectFaceRectanglesRequest: https://developer.apple.com/documentation/vision/vndetectfacerectanglesrequest
- Apple VNDetectHumanBodyPoseRequest: https://developer.apple.com/documentation/vision/vndetecthumanbodyposerequest
- OpenCV YuNet(FaceDetectorYN): https://docs.opencv.org/4.x/df/d20/classcv_1_1FaceDetectorYN.html

## 5. 출력 형식
- +faststart(moov 앞), yuv420p(4:2:0), BT.709 태그, 고정 프레임(-fps_mode cfr), 48kHz AAC.
- 유튜브 권장 업로드 인코딩 문서에 moov atom at the front(Fast Start), Chroma subsampling 4:2:0, SDR은 BT.709, Sample rate 48kHz가 적혀 있다.
- 태그가 빠진 파일은 h264_metadata로 다시 붙인다(다시 인코딩 없음).
- 유튜브 권장 업로드 인코딩: https://support.google.com/youtube/answer/1722171
- ffmpeg mov/mp4 movflags: https://ffmpeg.org/ffmpeg-formats.html#mov_002c-mp4_002c-ismv
- ffmpeg h264_metadata: https://ffmpeg.org/ffmpeg-bitstream-filters.html#h264_005fmetadata
- ffmpeg -fps_mode: https://ffmpeg.org/ffmpeg.html#Advanced-options

## 6. 측정
- std_av.py measure: ebur128 음량·트루피크, scdet 컷 수·최단·2초 미만, blackdetect·freezedetect·silencedetect 초, 형식.
- 파일 끝까지 이어진 멈춤·무음은 _end 줄이 안 나오므로 파일 길이로 채워 센다(12/10 시험에서 찾음).
- std_av.similarity: SSIM과 libvmaf(540x960).
- ffmpeg blackdetect: https://ffmpeg.org/ffmpeg-filters.html#blackdetect
- ffmpeg freezedetect: https://ffmpeg.org/ffmpeg-filters.html#freezedetect
- ffmpeg silencedetect: https://ffmpeg.org/ffmpeg-filters.html#silencedetect
- ffmpeg libvmaf: https://ffmpeg.org/ffmpeg-filters.html#libvmaf
- ffmpeg ssim: https://ffmpeg.org/ffmpeg-filters.html#ssim

## 들이지 않은 것
- MediaPipe·YOLO 얼굴: 이미 있는 YuNet + Vision(맥 내장, 추가 설치 없음)으로 옆얼굴을 잡아서 넣지 않았다.
- MediaPipe face detector: https://developers.google.com/mediapipe/solutions/vision/face_detector
- VMAF는 원본·결과 크롭이 달라 편 품질 비교에는 같은 크기 다시 인코딩 손실만 잰다.
