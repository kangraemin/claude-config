"""macOS Vision으로 이미지 속 한글 찾기. 사용: uv run -q --no-project --with pyobjc-framework-Vision --with pyobjc-framework-Quartz python ocr_ko.py 이미지...
출력: JSON {경로: [[글, 신뢰도, x, y, w, h(0~1, 아래가 0)], ...]}"""
import sys, json, os
import Vision
from Foundation import NSURL


def ocr(path):
    req = Vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLanguages_((os.environ.get('OCR_LANGS') or 'ko-KR').split(','))   # 12/09 일본 채널 순위 목록·출처 줄도 읽게(OCR_LANGS=ja-JP,en-US)
    req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    h = Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(path), None)
    h.performRequests_error_([req], None)
    out = []
    for r in req.results() or []:
        c = r.topCandidates_(1)[0]; b = r.boundingBox()
        out.append([str(c.string()), float(c.confidence()), b.origin.x, b.origin.y, b.size.width, b.size.height])
    return out


if __name__ == '__main__':
    print(json.dumps({p: ocr(p) for p in sys.argv[1:]}, ensure_ascii=False))
