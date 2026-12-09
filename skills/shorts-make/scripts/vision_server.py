"""fastvision.py가 띄우는 상주 Vision 일꾼(12/10 속도 개선). uv·파이썬·Vision을 한 번만 띄워 두고 그림 묶음을 줄 단위로 받는다.
입력 한 줄: {"script": "ocr_ko.py"|"vision_heads.py", "files": [...], "langs": "ko-KR,en-US"} → 출력 한 줄: {경로: 결과}
결과는 각 스크립트를 직접 실행했을 때와 같은 함수(ocr_ko.ocr, vision_heads.heads)를 그대로 부른 것이다."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocr_ko, vision_heads

FN = {'ocr_ko.py': ocr_ko.ocr, 'vision_heads.py': vision_heads.heads}
for line in sys.stdin:
    q = json.loads(line)
    if q.get('langs'):
        os.environ['OCR_LANGS'] = q['langs']
    else:
        os.environ.pop('OCR_LANGS', None)
    fn = FN[q['script']]
    sys.stdout.write(json.dumps({p: fn(p) for p in q['files']}, ensure_ascii=False) + '\n')
    sys.stdout.flush()
