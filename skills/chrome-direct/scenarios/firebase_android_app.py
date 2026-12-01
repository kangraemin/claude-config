#!/usr/bin/env python3
"""firebase_android_app.py <project_id> <package> <sha1_hex> <google-services.json 저장 경로>

기존 GCP 프로젝트에 Firebase를 켜고 Android 앱·SHA-1을 등록해 설정 파일을 받는다. 콘솔 없이 API만 쓴다(gcloud 로그인 계정).
먼저 할 일: gcloud projects create <id>; gcloud services enable firebase.googleapis.com fcm.googleapis.com --project <id>
서버 키: gcloud iam service-accounts keys create <저장소 밖 경로> --iam-account firebase-adminsdk-fbsvc@<id>.iam.gserviceaccount.com --project <id>
함정:
- zsh에서 "$PID:addFirebase"는 :a가 변수 수식어로 먹어 404 HTML이 난다. 셸로 호출하면 ${PID}를 쓴다.
- 서비스 계정 firebase-adminsdk-*는 addFirebase 직후 바로 안 보일 수 있다. 조금 뒤 다시 조회한다.
- FCM 수신은 SHA-1과 무관하게 google_apis 에뮬레이터에서도 된다(Play 스토어 없어도 됨).
"""
import json,subprocess,time,urllib.request,urllib.error,base64,sys,os
PID,PKG,SHA1,OUT=sys.argv[1:5]
T=subprocess.check_output(['gcloud','auth','print-access-token'],text=True).strip()
B='https://firebase.googleapis.com/v1beta1/'
def call(path,body=None,method=None):
    r=urllib.request.Request(B+path,data=json.dumps(body).encode() if body is not None else None,method=method or ('POST' if body is not None else 'GET'),headers={'Authorization':'Bearer '+T,'x-goog-user-project':PID,'Content-Type':'application/json'})
    try: return json.load(urllib.request.urlopen(r))
    except urllib.error.HTTPError as e: return {'httpError':e.code,'body':e.read().decode()[:400]}
def wait(op):
    for _ in range(40):
        if 'name' not in op or op.get('done'): return op
        time.sleep(3); op=call('operations/'+op['name'].split('operations/')[-1]) if not op['name'].startswith('operations/') else call(op['name'])
    return op
p=call(f'projects/{PID}')
if 'httpError' in p:
    print('addFirebase',json.dumps(wait(call(f'projects/{PID}:addFirebase',{})))[:200])
print('project',call(f'projects/{PID}').get('displayName'))
apps=call(f'projects/{PID}/androidApps').get('apps',[])
app=next((a for a in apps if a['packageName']==PKG),None)
if not app:
    r=wait(call(f'projects/{PID}/androidApps',{'packageName':PKG,'displayName':'RunnersHi Android'})); print('createApp',str(r)[:160])
    app=call(f'projects/{PID}/androidApps')['apps'][0]
aid=app['appId']; print('app ok')
sh=call(f'projects/{PID}/androidApps/{aid}/sha').get('certificates',[])
if not any(c['shaHash'].lower()==SHA1.lower() for c in sh):
    print('sha',str(call(f'projects/{PID}/androidApps/{aid}/sha',{'shaHash':SHA1,'certType':'SHA_1'}))[:100])
c=call(f'projects/{PID}/androidApps/{aid}/config')
open(OUT,'wb').write(base64.b64decode(c['configFileContents'])); os.chmod(OUT,0o600); print('config saved')
