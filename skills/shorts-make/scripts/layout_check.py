"""완성 쇼츠의 세로 배치 검사(2026-12-02, 사용자 지적 4회: "이게 가운데정렬된거냐").
배경색(네 귀퉁이)과 다른 줄을 '내용'으로 보고, 위 빈칸과 아래 빈칸 차이를 잰다.
- 위·아래 빈칸이 둘 다 150px 미만이면 통과(꽉 채운 화면, 검정 띠 안 제목 위 여백 포함)
- 아니면 덩어리가 가운데보다 조금 위: 위 빈칸 / 아래 빈칸 = 0.3~0.75 여야 통과
  (12/01·12/02 사용자 "가운데보다 좀 더 위", 정가운데면 밑에 치우쳐 보인다)
쓰기: python3 layout_check.py out.mp4 [--times 2,10,20]  → 실패하면 종료코드 1
렌더러 종류와 상관없이 모든 편에 돌린다(qa_short.py는 make_short.py 편만 본다).
"""
import argparse, subprocess, sys, os, json
import numpy as np
from PIL import Image
import io


def frame(path, t):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', path, '-frames:v', '1', '-f', 'image2pipe',
                        '-vcodec', 'png', '-'], capture_output=True).stdout
    return np.array(Image.open(io.BytesIO(b)).convert('RGB')).astype(int)


def margins(a):
    h = a.shape[0]
    bg = np.median(np.concatenate([a[:8, :8].reshape(-1, 3), a[:8, -8:].reshape(-1, 3),
                                   a[-8:, :8].reshape(-1, 3), a[-8:, -8:].reshape(-1, 3)]), 0)
    diff = np.abs(a - bg).sum(2) > 60
    rows = np.where(diff.mean(1) > 0.02)[0]
    if len(rows) == 0:
        return None
    return int(rows[0]), int(h - 1 - rows[-1])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('--times', default='')
    a = ap.parse_args()
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', a.video],
                               capture_output=True, text=True).stdout)
    ts = [float(x) for x in a.times.split(',')] if a.times else [dur * f for f in (0.15, 0.4, 0.65, 0.9)]
    # 순위 전환 검은 화면(cues.json transitions)은 의도한 카드라 영상 배치 검사에서 뺀다: 그 칸에 걸린 시각은 칸 끝 0.3초 뒤로 옮긴다(12/06 vb15 4.62s)
    cj = a.video[:-4] + '.cues.json'
    if not a.times and os.path.exists(cj):
        gaps = [(g['gap_a'], g['gap_b']) for g in json.load(open(cj)).get('transitions', []) if 'gap_a' in g]
        ts = [next((b + .3 for x, b in gaps if x - .05 <= t <= b + .05), t) for t in ts]
    bad = 0
    for t in ts:
        m = margins(frame(a.video, t))
        if m is None:
            print(f'{t:6.2f}s  빈 화면'); continue
        top, bot = m
        ok = (top < 150 and bot < 150) or (bot > 0 and 0.3 <= top / bot <= 0.75)
        bad += not ok
        print(f'{t:6.2f}s  위 {top}px  아래 {bot}px  {"OK" if ok else "FAIL 가운데보다 조금 위(위/아래 0.3~0.75)가 아님"}')
    print('LAYOUT', 'PASS' if not bad else 'FAIL')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
