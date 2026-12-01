#!/usr/bin/env python3
"""[제출] Cloudflare Workers Builds 트리거 보기·추가(로그인된 대시보드 세션의 /api/v4, cf_workers_build_branch.py와 같은 방식).

  cf_workers_build_trigger.py mukmap        # 트리거 전체 JSON(DRY_RUN)
  cf_workers_build_trigger.py mukmap --builds  # 최근 빌드 5개(가지·상태)
  cf_workers_build_trigger.py mukmap --add dev --deploy "npx wrangler versions upload --preview-alias dev" --submit
     # 운영 트리거를 본떠 브랜치 dev 전용 트리거를 만든다(이미 있으면 배포 명령만 맞춘다)
  cf_workers_build_trigger.py mukmap --add dev --into mukmap-dev --deploy "npx opennextjs-cloudflare deploy --env dev" --submit
     # 개발 워커(먼저 wrangler deploy로 만든다)에 dev 가지 트리거. 운영 워커 트리거에 --env를 걸면 CI가 이름을 운영으로 덮어써 위험
  cf_workers_build_trigger.py mukmap --copy-env [--into mukmap-dev] --env-file .env.local   # 빌드 환경변수 복사(트리거마다 따로)
  cf_workers_build_trigger.py mukmap-dev --run dev | --builds | --log <uuid>
  cf_workers_build_trigger.py mukmap --delete "Preview builds" --submit   # 트리거 지우기(main 트리거는 거부)
tmux -L gh 창에서 돌린다(기본 tmux 서버는 Chrome Apple 이벤트 -1743). 2026-11-08 mukmap 개발 서버.
"""
import json, time
from _common import Blocked, emit, parser, run, tab
import chromectl as c

ap = parser(__doc__, submit=True)
ap.add_argument("worker")
ap.add_argument("--add")
ap.add_argument("--deploy")
ap.add_argument("--copy-env", action="store_true", help="운영 트리거 빌드 환경변수를 다른 트리거들에 복사(비밀값은 --env-file에서)")
ap.add_argument("--env-file", help="비밀값이 가려져 올 때 채울 .env 파일")
ap.add_argument("--run", help="이 가지로 빌드를 바로 돌린다(가지에 맞는 트리거로)")
ap.add_argument("--into", help="--add와 함께: 이 워커(예: mukmap-dev)에 트리거를 만든다. 설정은 원래 워커 main 트리거를 본뜬다")
ap.add_argument("--delete", help="이 이름의 트리거를 지운다(운영 main 트리거는 거부)")
ap.add_argument("--log",help="빌드 uuid의 로그 끝 80줄")
ap.add_argument("--builds", action="store_true", help="최근 빌드 상태와 로그 끝부분")
ap.add_argument("--account", default="c023da92383ce204b357f6f18b86eb86")
ap.add_argument("--email", default="remin1994@gmail.com")
a = ap.parse_args()


# cf_pages_domain.py와 같은 대시보드 API 도우미
def api(tid, method, path, body=None):
    b = "undefined" if body is None else json.dumps(json.dumps(body))
    c.run_js(tid, f"""window.__r=null;fetch('/api/v4{path}',{{method:'{method}',credentials:'include',
      headers:{{'content-type':'application/json','x-cross-site-security':'dash'}},body:{b}}})
      .then(r=>r.text().then(x=>window.__r=r.status+' '+x)).catch(e=>window.__r='ERR '+e);1""")
    for _ in range(60):
        time.sleep(1)
        r = c.run_js(tid, "window.__r")
        if r and r not in ("null", "missing value"):
            st, _, txt = r.partition(" ")
            return int(st) if st.isdigit() else 0, (json.loads(txt) if txt.startswith("{") else txt)
    raise RuntimeError(f"api timeout {path}")


def login(tid):
    if "/login" not in c.run_js(tid, "location.href"):
        return
    c.fill(tid, "input[name=email],input[type=email]", a.email)
    c.fill(tid, "input[name=password],input[type=password]", c.secret("CLOUDFLARE_PASSWORD"))
    c.click(tid, "button[type=submit]"); time.sleep(12)
    if "two-factor-interstitial" in c.run_js(tid, "location.href"):
        c.rclick(tid, text="Skip for now"); time.sleep(8)
    if "/login" in c.run_js(tid, "location.href"):
        raise Blocked("LOGIN_FAILED (캡차·2단계 인증?)")




def main():
    with tab(f"https://dash.cloudflare.com/{a.account}/workers-and-pages", a) as tid:
        time.sleep(8); login(tid)
        _, sr = api(tid, "GET", f"/accounts/{a.account}/workers/scripts")
        tag = next((x.get("tag") for x in sr.get("result") or [] if x["id"] == a.worker), None)
        if not tag:
            raise Blocked(f"NO_WORKER {a.worker}")
        st, r = api(tid, "GET", f"/accounts/{a.account}/builds/workers/{tag}/triggers")
        if st != 200:
            raise RuntimeError(f"triggers {st} {r}")
        ts = r.get("result") or []
        out = {"tag": tag, "triggers": ts}
        if a.delete:
            t = next((t for t in ts if t["trigger_name"] == a.delete), None)
            if not t: raise Blocked(f"NO_TRIGGER {a.delete}")
            if t.get("branch_includes") == ["main"]: raise Blocked("운영(main) 트리거는 지우지 않는다")
            st, _ = api(tid, "DELETE", f"/accounts/{a.account}/builds/triggers/{t['trigger_uuid']}") if a.submit else (0, None)
            emit({"trigger": t["trigger_name"], "status": st}, ("DELETED" if st in (200, 204) else "FAILED") if a.submit else "DRY_RUN", a.worker); return
        if a.run:
            t = next((t for t in ts if a.run in (t.get("branch_includes") or [])), None) or next(t for t in ts if (t.get("branch_includes") or []) == ["*"])
            st, r = api(tid, "POST", f"/accounts/{a.account}/builds/triggers/{t['trigger_uuid']}/builds", {"branch": a.run})
            emit({"status": st, "build_uuid": (r.get("result") or {}).get("build_uuid") if isinstance(r, dict) else r}, "RUN" if st in (200, 201, 202) else "FAILED", a.worker); return
        if a.copy_env:
            src = next(t for t in ts if t.get("branch_includes") == ["main"]); done = {}
            _, er = api(tid, "GET", f"/accounts/{a.account}/builds/triggers/{src['trigger_uuid']}/environment_variables")
            env = (er.get("result") or {}) if isinstance(er, dict) else {}
            local = {}
            if a.env_file:
                for l in open(a.env_file):
                    if "=" in l and not l.lstrip().startswith("#"):
                        k, v = l.rstrip("\n").split("=", 1); local[k.strip()] = v.strip().strip('"').strip("'")
            body = {}
            for k, v in env.items():
                val = v.get("value") if isinstance(v, dict) else None
                sec = bool(isinstance(v, dict) and v.get("is_secret"))
                if val is None or sec:
                    val = local.get(k)
                if val is None: done[k] = "NO_VALUE"; continue
                body[k] = {"value": val, "is_secret": sec}
            if not env: raise Blocked("SOURCE_ENV_EMPTY")
            targets = [t for t in ts if t is not src]
            if a.into:
                itag = next((x.get("tag") for x in sr.get("result") or [] if x["id"] == a.into), None)
                _, ir = api(tid, "GET", f"/accounts/{a.account}/builds/workers/{itag}/triggers")
                targets = (ir.get("result") or []) if isinstance(ir, dict) else []
            for t in targets:
                st, _ = api(tid, "PATCH", f"/accounts/{a.account}/builds/triggers/{t['trigger_uuid']}/environment_variables", body)
                done[t["trigger_name"]] = st
            emit({"keys": sorted(env), "secret": sorted(k for k, v in env.items() if isinstance(v, dict) and v.get("is_secret")), "result": done}, "ENV_COPIED", a.worker); return
        if a.log:
            _, lr = api(tid, "GET", f"/accounts/{a.account}/builds/builds/{a.log}/logs")
            lines = [l[1] if isinstance(l, list) else l for l in ((lr.get("result") or {}).get("lines") or [])] if isinstance(lr, dict) else [str(lr)]
            print("\n".join(str(x) for x in lines[-80:])); emit({"n": len(lines)}, "LOG", a.worker); return
        if a.builds:
            _, br = api(tid, "GET", f"/accounts/{a.account}/builds/workers/{tag}/builds?per_page=5")
            out["builds"] = [{k: b.get(k) for k in ("build_uuid", "status", "build_outcome", "created_on", "trigger")} | {"branch": (b.get("build_trigger_metadata") or {}).get("branch")} for b in (br.get("result") or [])] if isinstance(br, dict) else br
            emit(out, "BUILDS", a.worker); return
        if a.add and a.into:
            itag = next((x.get("tag") for x in sr.get("result") or [] if x["id"] == a.into), None)
            if not itag: raise Blocked(f"NO_WORKER {a.into} (먼저 wrangler deploy로 만든다)")
            _, ir = api(tid, "GET", f"/accounts/{a.account}/builds/workers/{itag}/triggers")
            its = (ir.get("result") or []) if isinstance(ir, dict) else []
            out["into_triggers"] = its
            p = next(t for t in ts if t.get("branch_includes") == ["main"])
            if not any(t.get("branch_includes") == [a.add] for t in its):
                body = {k: p[k] for k in ("repo_connection_uuid", "build_token_uuid", "build_command", "root_directory", "path_includes", "path_excludes", "build_caching_enabled") if k in p}
                if "repo_connection" in p and "repo_connection_uuid" not in body:
                    body["repo_connection_uuid"] = p["repo_connection"].get("repo_connection_uuid")
                body.update(external_script_id=itag, trigger_name=f"{a.add} branch", branch_includes=[a.add], branch_excludes=[], deploy_command=a.deploy or p.get("deploy_command"))
                out["create_body"] = body
                if a.submit:
                    out["create"] = api(tid, "POST", f"/accounts/{a.account}/builds/triggers", body)
        elif a.add:
            mine = [t for t in ts if t.get("branch_includes") == [a.add]]
            if mine:
                t = mine[0]
                if a.submit and a.deploy and t.get("deploy_command") != a.deploy:
                    out["patch"] = api(tid, "PATCH", f"/accounts/{a.account}/builds/triggers/{t['trigger_uuid']}", {"deploy_command": a.deploy})
            else:
                if not ts:
                    raise Blocked("NO_TRIGGER (대시보드에서 Git 연결 먼저)")
                p = ts[0]
                body = {k: p[k] for k in ("external_script_id", "repo_connection_uuid", "build_token_uuid", "build_command", "root_directory", "path_includes", "path_excludes", "build_caching_enabled") if k in p}
                if "repo_connection" in p and "repo_connection_uuid" not in body:
                    body["repo_connection_uuid"] = p["repo_connection"].get("repo_connection_uuid")
                body.update(trigger_name=f"{a.add} branch" if a.add != "*" else "Preview builds", branch_includes=[a.add], branch_excludes=[] if a.add != "*" else sum((t.get("branch_includes") or [] for t in ts), []), deploy_command=a.deploy or p.get("deploy_command"))
                body.setdefault("external_script_id", tag)
                out["create_body"] = body
                if a.submit:
                    out["create"] = api(tid, "POST", f"/accounts/{a.account}/builds/triggers", body)
        res = out.get("create") or out.get("patch")
        ok = not res or (isinstance(res, (list, tuple)) and res[0] in (200, 201))
        emit(out, ("SUBMITTED" if ok else "FAILED") if a.submit else "DRY_RUN", a.worker)


run(main, a, f"Cloudflare 대시보드에서 워커 {a.worker}의 빌드 트리거를 읽기만 한다.")
