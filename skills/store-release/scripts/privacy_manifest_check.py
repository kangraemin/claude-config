#!/usr/bin/env python3
"""PrivacyInfo.xcprivacy 제출 전 검사. ITMS-91064(잘못된 앱 파일)를 업로드 전에 잡는다.

사용: privacy_manifest_check.py <레포·ios 폴더·.app·.xcarchive 경로>...
- 경로 아래 PrivacyInfo.xcprivacy를 모두 찾는다(SDK 프레임워크 안 것 포함).
- 오류: NSPrivacyTrackingDomains가 비어 있지 않은데 NSPrivacyTracking이 true가 아님.
  애플 원문(2026-12-06 오늘의 눈썰미 빌드 5 메일): "NSPrivacyTracking must be true if
  NSPrivacyTrackingDomains isn't empty." 업로드 처리는 VALID로 통과하고, 제출 순간 INVALID_BINARY가 됐다.
- 경고: 수집 항목에 Tracking=true가 있는데 NSPrivacyTracking이 true가 아님(라벨 모순, 애플 오류로 확인된 건 아님).
- plist가 안 읽히면 오류.
왜 필요한가: oss 심사 스킬 7개와 asc validate는 이 규칙을 보지 않는다. 사유 메일은 개발자 계정(iCloud)으로만 온다.
마지막 줄: RESULT: OK | RESULT: FAIL n
"""
import os, plistlib, sys

def files(root):
    if os.path.isfile(root):
        yield root; return
    for d, dirs, fs in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ('node_modules', '.git', 'DerivedData')]
        for f in fs:
            if f == 'PrivacyInfo.xcprivacy':
                yield os.path.join(d, f)

def main(paths):
    bad = n = 0
    for root in paths:
        for f in files(root):
            n += 1
            try:
                p = plistlib.load(open(f, 'rb'))
            except Exception as e:
                print(f'오류 {f}: plist 못 읽음 ({e})'); bad += 1; continue
            tr = p.get('NSPrivacyTracking') is True
            doms = p.get('NSPrivacyTrackingDomains') or []
            if doms and not tr:
                print(f'오류 {f}: 추적 도메인 {len(doms)}개인데 NSPrivacyTracking이 true가 아님 (ITMS-91064)'); bad += 1
            types = p.get('NSPrivacyCollectedDataTypes') or []
            if not tr and '/Pods/' not in f and '.xcframework' not in f and any(t.get('NSPrivacyCollectedDataTypeTracking') for t in types):
                print(f'경고 {f}: 수집 항목은 추적=true인데 NSPrivacyTracking이 true가 아님')
    if n == 0:
        print('오류: PrivacyInfo.xcprivacy를 하나도 못 찾음'); bad += 1
    print(f'RESULT: OK ({n}개 파일)' if bad == 0 else f'RESULT: FAIL {bad}')
    return 1 if bad else 0

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    sys.exit(main(sys.argv[1:]))
