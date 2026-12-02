"""원본 영상의 실제 댓글을 좋아요 순으로 뽑는다(댓글 카드용, 사용자 12/02 "댓글 같은 거 가져와서 보여 주는 것도, 어울리는 영상이면").
지어낸 댓글은 쓰지 않는다. 영어 채널이면 실제 댓글을 뜻 그대로 옮기고 좋아요 수는 그대로 쓴다.
쓰기: python3 top_comments.py <유튜브 링크> [--n 15] [--max 300]
"""
import argparse, json, subprocess, tempfile, os

ap = argparse.ArgumentParser(); ap.add_argument('url'); ap.add_argument('--n', type=int, default=15); ap.add_argument('--max', type=int, default=300)
a = ap.parse_args()
with tempfile.TemporaryDirectory() as d:
    subprocess.run(['yt-dlp', '-q', '--skip-download', '--write-comments', '--extractor-args',
                    f'youtube:max_comments={a.max},all,0;comment_sort=top', '-o', os.path.join(d, 'v'), a.url], check=True)
    j = json.load(open(os.path.join(d, 'v.info.json')))
cs = [c for c in j.get('comments', []) if c.get('parent') == 'root' and len(c.get('text', '')) <= 80]
cs.sort(key=lambda c: c.get('like_count') or 0, reverse=True)
for c in cs[:a.n]:
    print(f"{c.get('like_count') or 0:>7} | {c['text'].replace(chr(10), ' ')}")
