#!/bin/bash
# App Store Connect 출시 준비 일괄: TestFlight 내부 그룹+빌드+소유자 테스터, 인앱 상품 46개(한/영·가격·심사 스크린샷), 스토어 정보(한/영), 연령 등급, 무료 가격, 6.9"·iPad 스크린샷, 빌드 연결, 앱 개인정보(Chrome).
# 사용: asc_store_listing.sh [앱번호=6829073185]   (심사 제출은 하지 않는다)
D=$(dirname "$0"); APP=${1:-6829073185}
python3 "$D/asc_store_listing.py" all --app $APP && bash "$D/asc_privacy.sh" $APP
