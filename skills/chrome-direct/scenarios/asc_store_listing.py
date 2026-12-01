#!/usr/bin/env python3
"""App Store Connect 출시 준비 일괄(재실행 가능). 키는 ~/.claude/.env 에서 읽기만 한다(출력 안 함).
사용: asc_store_listing.py [testflight|iap|listing|shots|build|privacy|all] [--app 6829073185]
- testflight/iap/listing/shots/build 는 ASC API(Chrome 불필요).
- privacy(앱 개인정보 영양 표시)는 공개 API가 없어 Chrome(Profile 1, ASC 로그인됨) JS 조작: asc_privacy.js
심사 제출은 하지 않는다.
"""
import os, sys, re, json, time, hashlib, base64, argparse, urllib.request, urllib.error
import jwt
REPO = os.path.expanduser("~/programming/vibecoding/defense-game")
BASE = "https://api.appstoreconnect.apple.com"
for l in open(os.path.expanduser("~/.claude/.env")):
    m = re.match(r'\s*(?:export\s+)?(ASC_\w+)=(.*)', l)
    if m: os.environ[m.group(1)] = m.group(2).strip().strip('"\'')
def token():
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": int(time.time()), "exp": int(time.time()) + 900, "aud": "appstoreconnect-v1"},
        open(os.path.expanduser(os.environ["ASC_KEY_FILE"])).read(), algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})
def call(method, path, body=None, ok_err=False):
    if path.startswith(BASE): path = path[len(BASE):]
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + token(), "Content-Type": "application/json"})
    try:
        raw = urllib.request.urlopen(req).read()
        return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:1200]
        if ok_err: return {"error": e.code, "msg": msg}
        print("HTTP", e.code, method, path, msg, file=sys.stderr); raise SystemExit(2)
def get_all(path):
    out = []
    while path:
        r = call("GET", path); out += r["data"]
        path = r.get("links", {}).get("next")
    return out
def upload_asset(kind_path, body, fpath, patch_path_fmt, patch_type):
    """ASC 파일 업로드 3단계(예약 -> PUT 조각 -> 확정)."""
    data = open(fpath, "rb").read()
    r = call("POST", kind_path, body)["data"]; rid = r["id"]
    for op in r["attributes"]["uploadOperations"]:
        chunk = data[op["offset"]:op["offset"] + op["length"]]
        req = urllib.request.Request(op["url"], method=op["method"], data=chunk, headers={h["name"]: h["value"] for h in op["requestHeaders"]})
        urllib.request.urlopen(req).read()
    call("PATCH", patch_path_fmt.format(rid), {"data": {"type": patch_type, "id": rid, "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
    return rid

# ---------------- 상품 목록 ----------------
PREFIX = "forgesurvivor_"  # 같은 팀 다른 앱이 noads 같은 ID를 이미 써서 전부 접두어를 붙인다(store-config.js productPrefixIos)
def catalog():
    """docs/release/store-build.md 표 -> [(id,name,type,krw)]"""
    rows = []
    for l in open(f"{REPO}/docs/release/store-build.md", encoding="utf-8"):
        m = re.match(r'\|\s*([a-z0-9_]+)\s*\|\s*([^|]+?)\s*\|\s*(비소모품|소모품)\s*\|\s*([\d,]+)\s*\|', l)
        if m: rows.append((m.group(1), m.group(2), "NON_CONSUMABLE" if m.group(3) == "비소모품" else "CONSUMABLE", int(m.group(4).replace(",", ""))))
    return rows
EN_FIX = {"starter": "Rookie Blacksmith Bundle", "cosm": "Style Set", "pass": "Blacksmith Monthly Pass", "noads": "Remove Ads", "gem1": "Handful of Gems", "gem1b": "Sack of Gems",
    "gem2": "Pouch of Gems", "gem3": "Gem Box", "gem4": "Large Gem Box", "mid1": "Blacksmith Elite Bundle", "big1": "Blacksmith Vault", "big2": "Legendary Forge",
    "look_picnic": "Blossom Picnic Set", "look_bath": "Hot Spring Pals Set", "look_snow_trip": "Snowfield Trek Set", "look_snow_friends": "Snowman Pals Set"}
DEAL = {"dstone": "Enhance Stone Bundle", "dguard": "Guard Bundle", "dgem": "Gem Bundle", "dgold": "Gold Bundle", "dluck": "Luck Bundle"}
def en_name(pid, ko):
    if pid in EN_FIX: return EN_FIX[pid]
    m = re.match(r'deal_(\w+)_(\d+)$', pid)
    if m: return f"{DEAL[m.group(1)]} {m.group(2)}% Off"
    m = re.match(r'grow(\d+)$', pid)
    if m: return f"Growth Bundle {m.group(1)}"
    return ko
def descs(pid, ko, typ):
    k = "게임 안에서 쓰는 상품이에요. 구매 후 바로 지급돼요."
    e = "An in-game item. Delivered right after purchase."
    if typ == "NON_CONSUMABLE": k, e = "한 번 사면 계속 쓰는 상품이에요. 구매 복원 가능해요.", "A one-time purchase you keep. Restorable."
    if pid == "pass": k, e = "30일 동안 매일 보석을 받는 월정액이에요.", "Get gems every day for 30 days."
    if pid == "noads": k, e = "보상형이 아닌 광고를 없애요. 구매 복원 가능해요.", "Removes non-rewarded ads. Restorable."
    return k[:45], e[:45]

def price_map(iid):
    pts = get_all(f"/v2/inAppPurchases/{iid}/pricePoints?filter[territory]=KOR&limit=200")
    return sorted([(float(p["attributes"]["customerPrice"]), json.loads(base64.urlsafe_b64decode(p["id"] + "==")) ["p"]) for p in pts])
def pp_id(iid, p):
    return base64.urlsafe_b64encode(json.dumps({"s": iid, "t": "KOR", "p": p}, separators=(",", ":")).encode()).decode().rstrip("=")

def cmd_iap(app, shot):
    existing = {x["attributes"]["productId"]: x for x in get_all(f"/v1/apps/{app}/inAppPurchasesV2?limit=200")}
    terr = [t["id"] for t in get_all("/v2/territories?limit=200")] if False else None
    pm = None
    for old in [k for k in existing if not k.startswith(PREFIX)]:  # 접두어 없이 만든 옛 상품 정리
        call("DELETE", f"/v2/inAppPurchases/{existing[old]['id']}", ok_err=True)
    for pid, ko, typ, krw in catalog():
        x = existing.get(PREFIX + pid)
        if x: iid = x["id"]
        else:
            iid = call("POST", "/v2/inAppPurchases", {"data": {"type": "inAppPurchases", "attributes": {"name": ko, "productId": PREFIX + pid, "inAppPurchaseType": typ,
                "reviewNote": "게임 안 상점 상품. 메인 화면 상점 탭에서 구매해요. / In-game shop item."},
                "relationships": {"app": {"data": {"type": "apps", "id": app}}}}})["data"]["id"]
        # 이름(참조명)을 한국어 이름으로 맞춘다
        call("PATCH", f"/v2/inAppPurchases/{iid}", {"data": {"type": "inAppPurchases", "id": iid, "attributes": {"name": ko, "reviewNote": "게임 안 상점 상품. 메인 화면 상점 탭에서 구매해요. / In-game shop item."}}}, ok_err=True)
        locs = {l["attributes"]["locale"]: l for l in get_all(f"/v2/inAppPurchases/{iid}/inAppPurchaseLocalizations")}
        dk, de = descs(pid, ko, typ)
        for loc, nm, ds in (("ko", ko, dk), ("en-US", en_name(pid, ko), de)):
            if loc in locs:
                call("PATCH", f"/v1/inAppPurchaseLocalizations/{locs[loc]['id']}", {"data": {"type": "inAppPurchaseLocalizations", "id": locs[loc]["id"], "attributes": {"name": nm[:30], "description": ds}}})
            else:
                call("POST", "/v1/inAppPurchaseLocalizations", {"data": {"type": "inAppPurchaseLocalizations", "attributes": {"locale": loc, "name": nm[:30], "description": ds},
                    "relationships": {"inAppPurchaseV2": {"data": {"type": "inAppPurchases", "id": iid}}}}})
        # 가격: 원화 기준가에 가장 가까운 등급 (한국 기준, 다른 나라는 애플 환산)
        if pm is None: pm = price_map(iid)
        best = min(pm, key=lambda t: abs(t[0] - krw))
        sched = call("GET", f"/v2/inAppPurchases/{iid}/iapPriceSchedule/manualPrices?filter[territory]=KOR", ok_err=True)
        if not sched.get("data"):
            call("POST", "/v1/inAppPurchasePriceSchedules", {"data": {"type": "inAppPurchasePriceSchedules", "relationships": {
                "inAppPurchase": {"data": {"type": "inAppPurchases", "id": iid}},
                "baseTerritory": {"data": {"type": "territories", "id": "KOR"}},
                "manualPrices": {"data": [{"type": "inAppPurchasePrices", "id": "${p1}"}]}}},
                "included": [{"type": "inAppPurchasePrices", "id": "${p1}", "attributes": {"startDate": None},
                    "relationships": {"inAppPurchasePricePoint": {"data": {"type": "inAppPurchasePricePoints", "id": pp_id(iid, best[1])}}}}]})
        # 판매 국가: 전체
        av = call("GET", f"/v2/inAppPurchases/{iid}/inAppPurchaseAvailability", ok_err=True)
        if not av.get("data"):
            terrs = [t["id"] for t in get_all("/v1/territories?limit=200")]
            call("POST", "/v1/inAppPurchaseAvailabilities", {"data": {"type": "inAppPurchaseAvailabilities", "attributes": {"availableInNewTerritories": True},
                "relationships": {"inAppPurchase": {"data": {"type": "inAppPurchases", "id": iid}},
                    "availableTerritories": {"data": [{"type": "territories", "id": t} for t in terrs]}}}})
        # 심사용 스크린샷
        sc = call("GET", f"/v2/inAppPurchases/{iid}/appStoreReviewScreenshot", ok_err=True)
        if not sc.get("data"):
            upload_asset("/v1/inAppPurchaseAppStoreReviewScreenshots", {"data": {"type": "inAppPurchaseAppStoreReviewScreenshots", "attributes": {"fileName": os.path.basename(shot), "fileSize": os.path.getsize(shot)},
                "relationships": {"inAppPurchaseV2": {"data": {"type": "inAppPurchases", "id": iid}}}}}, shot, "/v1/inAppPurchaseAppStoreReviewScreenshots/{}", "inAppPurchaseAppStoreReviewScreenshots")
        st = call("GET", f"/v2/inAppPurchases/{iid}")["data"]["attributes"]["state"]
        print(pid, typ, krw, "->", best[0], st, flush=True)

OWNER_EMAIL = "remin1994@icloud.com"
def cmd_testflight(app):
    bld = call("GET", f"/v1/builds?filter[app]={app}&sort=-uploadedDate&limit=1")["data"][0]
    if bld["attributes"].get("usesNonExemptEncryption") is None:
        call("PATCH", f"/v1/builds/{bld['id']}", {"data": {"type": "builds", "id": bld["id"], "attributes": {"usesNonExemptEncryption": False}}})
    print("build", bld["attributes"]["version"], bld["attributes"]["processingState"], "encryption-exempt:", bld["attributes"].get("usesNonExemptEncryption"))
    groups = [g for g in get_all(f"/v1/apps/{app}/betaGroups") if g["attributes"]["name"] == "내부 테스트"]
    if groups: gid = groups[0]["id"]
    else:
        gid = call("POST", "/v1/betaGroups", {"data": {"type": "betaGroups", "attributes": {"name": "내부 테스트", "isInternalGroup": True, "hasAccessToAllBuilds": True},
            "relationships": {"app": {"data": {"type": "apps", "id": app}}}}})["data"]["id"]
    call("POST", f"/v1/betaGroups/{gid}/relationships/builds", {"data": [{"type": "builds", "id": bld["id"]}]}, ok_err=True)
    u = [x for x in get_all("/v1/users?limit=200") if x["attributes"]["username"] == OWNER_EMAIL][0]["attributes"]
    t = call("POST", "/v1/betaTesters", {"data": {"type": "betaTesters", "attributes": {"email": OWNER_EMAIL, "firstName": u["firstName"], "lastName": u["lastName"]},
        "relationships": {"betaGroups": {"data": [{"type": "betaGroups", "id": gid}]}}}}, ok_err=True)
    print("tester:", "ok" if "data" in t else t.get("msg", "")[:300])
    # 베타 앱 정보(한국어)와 이 빌드에서 볼 것
    loc = get_all(f"/v1/apps/{app}/betaAppLocalizations")
    attrs = {"locale": "ko", "feedbackEmail": "kangaiai1994@gmail.com", "description": "검 강화 서바이벌 '이게 되네' 테스트 빌드예요. 전투, 대장간 강화, 상점 결제(샌드박스)를 확인해 주세요."}
    if loc: call("PATCH", f"/v1/betaAppLocalizations/{loc[0]['id']}", {"data": {"type": "betaAppLocalizations", "id": loc[0]["id"], "attributes": {k: v for k, v in attrs.items() if k != "locale"}}})
    else: call("POST", "/v1/betaAppLocalizations", {"data": {"type": "betaAppLocalizations", "attributes": attrs, "relationships": {"app": {"data": {"type": "apps", "id": app}}}}}, ok_err=True)
    bl = get_all(f"/v1/builds/{bld['id']}/betaBuildLocalizations")
    if not bl: call("POST", "/v1/betaBuildLocalizations", {"data": {"type": "betaBuildLocalizations", "attributes": {"locale": "ko", "whatsNew": "첫 테스트 빌드: 전투, 강화, 상점(샌드박스 결제), 광고 확인"},
        "relationships": {"build": {"data": {"type": "builds", "id": bld["id"]}}}}}, ok_err=True)
    bd = call("GET", f"/v1/builds/{bld['id']}/buildBetaDetail")["data"]["attributes"]
    print("internal state:", bd.get("internalBuildState"), "group:", gid)

PRIVACY_URL = "https://kangraemin.github.io/forge-survivor-play/privacy.html"
SUPPORT_URL = "https://kangraemin.github.io/forge-survivor-play/"
def section(path, start, end):
    t = open(path, encoding="utf-8").read()
    a = t.index(start) + len(start); b = t.index(end, a) if end else len(t)
    return t[a:b].strip()
def cmd_listing(app):
    ko_desc = section(f"{REPO}/docs/release/LISTING.md", "## 상세 설명", "## 출시 노트")
    en_desc = section(f"{REPO}/docs/release/store_i18n/en.md", "## Description", "## Release notes")
    ko_kw = "서바이버,뱀서라이크,생존,무기강화,강화,액션RPG,로그라이크,픽셀,몬스터,보스,레이드,대장간,검"
    en_kw = "survivor,roguelike,survival,weapon upgrade,action RPG,pixel,monster hunt,boss raid,idle,sword"
    assert len(ko_kw.encode()) <= 100 or len(ko_kw) <= 100
    # 앱 기본 설정
    call("PATCH", f"/v1/apps/{app}", {"data": {"type": "apps", "id": app, "attributes": {"contentRightsDeclaration": "DOES_NOT_USE_THIRD_PARTY_CONTENT"}}})
    info = call("GET", f"/v1/apps/{app}/appInfos")["data"][0]["id"]
    call("PATCH", f"/v1/appInfos/{info}", {"data": {"type": "appInfos", "id": info, "relationships": {
        "primaryCategory": {"data": {"type": "appCategories", "id": "GAMES"}},
        "primarySubcategoryOne": {"data": {"type": "appCategories", "id": "GAMES_ACTION"}},
        "primarySubcategoryTwo": {"data": {"type": "appCategories", "id": "GAMES_ROLE_PLAYING"}}}}})
    locs = {l["attributes"]["locale"]: l["id"] for l in get_all(f"/v1/appInfos/{info}/appInfoLocalizations")}
    for loc, nm, sub in (("ko", "이게 되네", "검 강화 서바이벌"), ("en-US", "No Way, It Works", "Sword Forge Survival")):
        at = {"name": nm, "subtitle": sub, "privacyPolicyUrl": PRIVACY_URL}
        if loc in locs: call("PATCH", f"/v1/appInfoLocalizations/{locs[loc]}", {"data": {"type": "appInfoLocalizations", "id": locs[loc], "attributes": at}})
        else: call("POST", "/v1/appInfoLocalizations", {"data": {"type": "appInfoLocalizations", "attributes": dict(at, locale=loc), "relationships": {"appInfo": {"data": {"type": "appInfos", "id": info}}}}})
    # 연령 등급 설문: 광고 있음, 만화풍 경미 폭력, 도박 아님, 인앱 구매(확률형 포함: Play IARC 응답과 같게)
    N = "NONE"
    call("PATCH", f"/v1/ageRatingDeclarations/{info}", {"data": {"type": "ageRatingDeclarations", "id": info, "attributes": {
        "advertising": True, "alcoholTobaccoOrDrugUseOrReferences": N, "contests": N, "gambling": False, "gamblingSimulated": N, "gunsOrOtherWeapons": "INFREQUENT_OR_MILD",
        "healthOrWellnessTopics": False, "lootBox": True, "medicalOrTreatmentInformation": N, "messagingAndChat": False, "parentalControls": False, "ageAssurance": False,
        "profanityOrCrudeHumor": N, "sexualContentGraphicAndNudity": N, "sexualContentOrNudity": N, "horrorOrFearThemes": N, "matureOrSuggestiveThemes": N,
        "unrestrictedWebAccess": False, "userGeneratedContent": False, "socialMedia": False, "violenceCartoonOrFantasy": "INFREQUENT_OR_MILD", "violenceRealistic": N,
        "violenceRealisticProlongedGraphicOrSadistic": N}}})
    # 버전 문구
    ver = call("GET", f"/v1/apps/{app}/appStoreVersions")["data"][0]["id"]
    call("PATCH", f"/v1/appStoreVersions/{ver}", {"data": {"type": "appStoreVersions", "id": ver, "attributes": {"copyright": "2026 kangraemin"}}})
    vl = {l["attributes"]["locale"]: l["id"] for l in get_all(f"/v1/appStoreVersions/{ver}/appStoreVersionLocalizations")}
    for loc, ds, kw, promo in (("ko", ko_desc, ko_kw, "몰려오는 몬스터를 베고, 대장간에서 칼을 +20까지 강화해요."), ("en-US", en_desc, en_kw, "Slash hordes of monsters and enhance your sword to +20 at the forge.")):
        at = {"description": ds, "keywords": kw, "supportUrl": SUPPORT_URL, "marketingUrl": SUPPORT_URL, "promotionalText": promo}
        if loc in vl: call("PATCH", f"/v1/appStoreVersionLocalizations/{vl[loc]}", {"data": {"type": "appStoreVersionLocalizations", "id": vl[loc], "attributes": at}})
        else: call("POST", "/v1/appStoreVersionLocalizations", {"data": {"type": "appStoreVersionLocalizations", "attributes": dict(at, locale=loc), "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": ver}}}}})
    # 가격 무료
    if not call("GET", f"/v1/apps/{app}/appPriceSchedule", ok_err=True).get("data"):
        pts = get_all(f"/v1/apps/{app}/appPricePoints?filter[territory]=USA&limit=200")
        free = [p for p in pts if float(p["attributes"]["customerPrice"]) == 0][0]["id"]
        call("POST", "/v1/appPriceSchedules", {"data": {"type": "appPriceSchedules", "relationships": {"app": {"data": {"type": "apps", "id": app}},
            "baseTerritory": {"data": {"type": "territories", "id": "USA"}}, "manualPrices": {"data": [{"type": "appPrices", "id": "${p1}"}]}}},
            "included": [{"type": "appPrices", "id": "${p1}", "attributes": {"startDate": None}, "relationships": {"appPricePoint": {"data": {"type": "appPricePoints", "id": free}}}}]})
    print("listing ok")
def cmd_build(app):
    ver = call("GET", f"/v1/apps/{app}/appStoreVersions")["data"][0]["id"]
    bld = call("GET", f"/v1/builds?filter[app]={app}&sort=-uploadedDate&limit=1")["data"][0]
    call("PATCH", f"/v1/appStoreVersions/{ver}/relationships/build", {"data": {"type": "builds", "id": bld["id"]}})
    print("build linked", bld["attributes"]["version"])

def cmd_shots(app):
    ver = call("GET", f"/v1/apps/{app}/appStoreVersions")["data"][0]["id"]
    vl = {l["attributes"]["locale"]: l["id"] for l in get_all(f"/v1/appStoreVersions/{ver}/appStoreVersionLocalizations")}
    for loc, d in (("ko", "ko"), ("en-US", "en")):
        files = sorted(os.path.join(f"{REPO}/docs/release/store/v3/app-store/{d}", f) for f in os.listdir(f"{REPO}/docs/release/store/v3/app-store/{d}") if f.endswith((".jpg", ".png")))
        sets = {x["attributes"]["screenshotDisplayType"]: x["id"] for x in get_all(f"/v1/appStoreVersionLocalizations/{vl[loc]}/appScreenshotSets")}
        sid = sets.get("APP_IPHONE_67") or call("POST", "/v1/appScreenshotSets", {"data": {"type": "appScreenshotSets", "attributes": {"screenshotDisplayType": "APP_IPHONE_67"},
            "relationships": {"appStoreVersionLocalization": {"data": {"type": "appStoreVersionLocalizations", "id": vl[loc]}}}}})["data"]["id"]
        have = {x["attributes"]["fileName"] for x in get_all(f"/v1/appScreenshotSets/{sid}/appScreenshots")}
        for f in files:
            if os.path.basename(f) in have: continue
            upload_asset("/v1/appScreenshots", {"data": {"type": "appScreenshots", "attributes": {"fileName": os.path.basename(f), "fileSize": os.path.getsize(f)},
                "relationships": {"appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": sid}}}}}, f, "/v1/appScreenshots/{}", "appScreenshots")
        print(loc, len(get_all(f"/v1/appScreenshotSets/{sid}/appScreenshots")), "screenshots")

def ipad_img(src, dst):
    """아이폰 스크린샷을 iPad 13인치(2048x2732)로: 가운데 배치 + 같은 그림을 흐리게 깐 배경."""
    from PIL import Image, ImageFilter
    im = Image.open(src).convert("RGB"); W, H = 2048, 2732
    bg = im.resize((W, int(im.height * W / im.width))).crop((0, 0, W, H)).filter(ImageFilter.GaussianBlur(40)) if int(im.height * W / im.width) >= H else im.resize((W, H)).filter(ImageFilter.GaussianBlur(40))
    fg = im.resize((int(im.width * H / im.height), H)); bg.paste(fg, ((W - fg.width) // 2, 0)); bg.save(dst, quality=92)
def cmd_shots_ipad(app):
    import tempfile
    ver = call("GET", f"/v1/apps/{app}/appStoreVersions")["data"][0]["id"]
    vl = {l["attributes"]["locale"]: l["id"] for l in get_all(f"/v1/appStoreVersions/{ver}/appStoreVersionLocalizations")}
    tmp = tempfile.mkdtemp()
    for loc, d in (("ko", "ko"), ("en-US", "en")):
        base = f"{REPO}/docs/release/store/v3/app-store/{d}"
        sets = {x["attributes"]["screenshotDisplayType"]: x["id"] for x in get_all(f"/v1/appStoreVersionLocalizations/{vl[loc]}/appScreenshotSets")}
        sid = sets.get("APP_IPAD_PRO_3GEN_129") or call("POST", "/v1/appScreenshotSets", {"data": {"type": "appScreenshotSets", "attributes": {"screenshotDisplayType": "APP_IPAD_PRO_3GEN_129"},
            "relationships": {"appStoreVersionLocalization": {"data": {"type": "appStoreVersionLocalizations", "id": vl[loc]}}}}})["data"]["id"]
        have = {x["attributes"]["fileName"] for x in get_all(f"/v1/appScreenshotSets/{sid}/appScreenshots")}
        for f in sorted(os.listdir(base)):
            if not f.endswith((".jpg", ".png")): continue
            n = "ipad_" + f.split("_")[1] + ".jpg"
            if n in have: continue
            out = os.path.join(tmp, d + n); ipad_img(os.path.join(base, f), out)
            upload_asset("/v1/appScreenshots", {"data": {"type": "appScreenshots", "attributes": {"fileName": n, "fileSize": os.path.getsize(out)},
                "relationships": {"appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": sid}}}}}, out, "/v1/appScreenshots/{}", "appScreenshots")
        print(loc, "ipad", len(get_all(f"/v1/appScreenshotSets/{sid}/appScreenshots")))

def review_phone():
    """phone.txt(010-xxxx-xxxx) -> +82 10xxxxxxxx. 값은 출력하지 않는다."""
    ph = os.environ.get("ASC_REVIEW_PHONE")
    if ph: return ph
    f = os.path.expanduser("~/.config/forge-survivor/phone.txt")
    if os.path.exists(f):
        d = re.sub(r"\D", "", open(f).read())
        if d.startswith("0"): d = d[1:]
        if d: return "+82 " + d
    return None
def cmd_review(app):
    """심사 연락처(이름 raemin kang, 전화번호는 phone.txt). 로그인 없음. 제출은 하지 않는다."""
    ver = call("GET", f"/v1/apps/{app}/appStoreVersions")["data"][0]["id"]
    at = {"contactFirstName": "raemin", "contactLastName": "kang", "contactEmail": "remin1994@gmail.com", "demoAccountRequired": False,
          "notes": "No login or demo account needed. Rewarded video ads (AdMob) are optional and grant in-game rewards. In-app purchases (gems, bundles, remove ads) are in the Shop tab on the main screen; purchases can be restored from Settings."}
    ph = review_phone()
    if ph: at["contactPhone"] = ph
    r = call("GET", f"/v1/appStoreVersions/{ver}/appStoreReviewDetail", ok_err=True)
    if not r.get("data") and not ph: print("심사 연락처: 전화번호 없음 -> 건너뜀"); return
    if r.get("data"): call("PATCH", f"/v1/appStoreReviewDetails/{r['data']['id']}", {"data": {"type": "appStoreReviewDetails", "id": r["data"]["id"], "attributes": at}})
    else: call("POST", "/v1/appStoreReviewDetails", {"data": {"type": "appStoreReviewDetails", "attributes": at, "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": ver}}}}})
    print("review detail ok, phone:", "set" if ph else "none")
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--app", default="6829073185"); ap.add_argument("--shot", default=f"{REPO}/docs/release/store/v3/app-store/ko/iphone69_03_1320x2868.jpg")
    a = ap.parse_args()
    if a.cmd in ("iap", "all"): cmd_iap(a.app, a.shot)
    if a.cmd in ("testflight", "all"): cmd_testflight(a.app)
    if a.cmd in ("listing", "all"): cmd_listing(a.app)
    if a.cmd in ("build", "all"): cmd_build(a.app)
    if a.cmd in ("shots", "all"): cmd_shots(a.app); cmd_shots_ipad(a.app)
    if a.cmd in ("review", "all"): cmd_review(a.app)
