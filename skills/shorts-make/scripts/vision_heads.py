"""macOS Vision으로 그림 속 사람 얼굴·동물(고양이·개) 머리 자리를 찾는다(12/09 cover_face.py가 부른다).
사용: uv run -q --no-project --with pyobjc-framework-Vision --with pyobjc-framework-Quartz python vision_heads.py 그림...
출력: JSON {경로: [[x0, y0, x1, y1, 종류, 신뢰도], ...]} 화면 픽셀(위가 0).
- face: VNDetectFaceRectanglesRequest 얼굴 상자(눈썹~턱)에 이마를 30% 더한다.
- hpose: 사람 자세 점(눈·코, 신뢰도 0.5 이상)으로 만든 머리(옆얼굴·아기·고개 숙인 얼굴도 잡는다).
- apose: 동물 자세 점(눈·코)으로 만든 고양이·개 머리(귀까지)."""
import sys, json
import Vision
from Foundation import NSURL
from Quartz import CGImageSourceCreateWithURL, CGImageSourceCreateImageAtIndex, CGImageGetWidth, CGImageGetHeight

HJ = {'nose_1_joint': 'n', 'left_eye_joint': 'l', 'right_eye_joint': 'r'}
AJ = {'animal_joint_nose': 'n', 'animal_joint_left_eye': 'l', 'animal_joint_right_eye': 'r'}
PCONF = 0.5   # 점 신뢰도. 낮은 점(엉뚱한 귀·꼬리)을 쓰면 머리 상자가 몸 전체로 커졌다(12/09 시험 refpet 거꾸로 든 개)


def size(path):
    src = CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(path), None)
    im = CGImageSourceCreateImageAtIndex(src, 0, None)
    return CGImageGetWidth(im), CGImageGetHeight(im)


def pts(obs, names, W, H):
    out = {}
    d, _ = obs.recognizedPointsForGroupKey_error_(Vision.VNRecognizedPointGroupKeyAll, None)
    for k, p in (d or {}).items():
        if str(k) in names and p.confidence() >= PCONF:
            out[names[str(k)]] = (p.location().x * W, (1 - p.location().y) * H)
    return out


def head_from(P, up, down, side):
    """눈·코 점 → 머리 상자. e = 두 눈 사이(없으면 눈~코 거리 1.4배)."""
    import math
    if 'l' in P and 'r' in P:
        e = math.dist(P['l'], P['r'])
    elif 'n' in P and ('l' in P or 'r' in P):
        e = 1.4 * math.dist(P['n'], P.get('l') or P['r'])
    else:
        return None
    if e < 8:
        return None
    eyes = [P[k] for k in 'lr' if k in P]
    cx = sum(p[0] for p in eyes) / len(eyes)
    ey = sum(p[1] for p in eyes) / len(eyes)
    return [cx - side * e, ey - up * e, cx + side * e, ey + down * e]


def heads(path):
    W, H = size(path)
    h = Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(path), None)
    rf = Vision.VNDetectFaceRectanglesRequest.alloc().init()
    rh = Vision.VNDetectHumanBodyPoseRequest.alloc().init()
    ra = Vision.VNDetectAnimalBodyPoseRequest.alloc().init()
    h.performRequests_error_([rf, rh, ra], None)
    out = []
    for r in rf.results() or []:
        b = r.boundingBox()
        x0, x1 = b.origin.x * W, (b.origin.x + b.size.width) * W
        y1, y0 = (1 - b.origin.y) * H, (1 - b.origin.y - b.size.height) * H
        out.append([x0, y0 - 0.3 * (y1 - y0), x1, y1, 'face', float(r.confidence())])
    for r in rh.results() or []:   # 사람: 눈 위 1.6e(이마)~눈 아래 2.0e(턱), 좌우 1.3e
        b = head_from(pts(r, HJ, W, H), 1.6, 2.0, 1.3)
        if b: out.append([*b, 'hpose', float(r.confidence())])
    for r in ra.results() or []:   # 고양이·개: 눈 위 1.3e(귀)~눈 아래 1.2e(입), 좌우 1.4e
        # 1.8e·1.6e면 큰 개·아기 고양이 상자가 귀 위 빈 곳·턱 밑 가슴까지 커져 판정 통과 편(prank-dogs)의 목록·가슴 자막도 머리로 셌다(12/09)
        b = head_from(pts(r, AJ, W, H), 1.3, 1.2, 1.4)
        if b: out.append([*b, 'apose', float(r.confidence())])
    return [[round(max(0, x0)), round(max(0, y0)), round(min(W, x1)), round(min(H, y1)), k, round(c, 2)] for x0, y0, x1, y1, k, c in out]


if __name__ == '__main__':
    print(json.dumps({p: heads(p) for p in sys.argv[1:]}))
