---
name: figma-snapshot
description: Figma 파일 URL을 받아 노드 트리(JSON)와 컴포넌트 마스터별 React+Tailwind 코드를 프로젝트 로컬 .figma-cache/<fileKey>/에 저장한다. 사용자가 figma.com URL을 붙여넣거나 'figma 스냅샷', 'figma 노드 트리 가져와', 'figma 컴포넌트 다 받아', 'figma 파일 저장해' 등을 말할 때 트리거. Figma MCP 서버가 연결돼 있어야 동작.
---

# /figma-snapshot

Figma URL → 노드 트리 + 컴포넌트 코드 일괄 저장.

## 입력

- 사용자가 Figma URL을 줬는지 확인. 형식: `https://www.figma.com/design/<fileKey>/<name>?node-id=<id>`
- URL이 없으면 한 번만 묻기: "Figma 파일 URL을 알려주세요."
- `fileKey` = URL의 `/design/` 다음 segment. `nodeId`가 URL에 있으면 그 서브트리만, 없으면 루트 페이지 `0:1` 사용. URL이 `/design/<key>/branch/<branchKey>/<name>` 형식이면 `branchKey`를 `fileKey`로 사용.

## 단계

### 1. Figma MCP 도구 로드
```
ToolSearch("select:mcp__figma__get_metadata,mcp__figma__get_design_context")
```
연결 실패(또는 도구 미발견) 시 "Figma MCP가 연결돼 있지 않습니다 — Figma 데스크탑 앱을 켜고 MCP 서버를 활성화해주세요." 안내 후 종료.

### 2. 캐시 디렉토리 초기화
```bash
CACHE=.figma-cache/<fileKey>
mkdir -p "$CACHE/components"
```
프로젝트 루트의 `.gitignore`에 `.figma-cache/` 없으면 한 줄 안내(자동 추가 X — 사용자 결정).

### 3. 루트 메타데이터 수집
`mcp__figma__get_metadata(fileKey=<key>, nodeId=<id>)` 호출.

응답이 토큰 한도를 초과하면 MCP가 디스크에 떨어뜨리고 경로를 에러 메시지에 포함:
> `... Output has been saved to /Users/.../tool-results/mcp-figma-get_metadata-<n>.txt`

이 경로를 그대로 캐시로 복사:
```bash
cp <tool-results 경로> "$CACHE/raw-root-metadata.json"
```

응답 크기가 한도 이내면 응답 본문(JSON array)을 그대로 `$CACHE/raw-root-metadata.json`에 Write.

### 4. 트리 파싱
```bash
python3 ~/.claude/skills/figma-snapshot/scripts/parse_tree.py \
  "$CACHE/raw-root-metadata.json" "$CACHE"
```
생성:
- `tree.json` — 평탄 노드 리스트 (id/type/name/depth/parent_id/bbox/child_count)
- `summary.json` — total_nodes, max_depth, by_type, by_depth
- `components-index.json` — `{components: [...], top_level_frames: [...]}`

요약 한 줄(총 노드 / 컴포넌트 수 / top-level frame 수) 출력.

### 5. 컴포넌트 마스터별 design_context 수집

`components-index.json`의 `components` 배열을 읽음. 각 노드에 대해:
```
mcp__figma__get_design_context(
  fileKey=<key>,
  nodeId=<node id>,
  clientFrameworks="react-native",      # 프로젝트에 맞게 조정 (e.g. "react", "vue")
  clientLanguages="typescript",
  excludeScreenshot=true
)
```

⚠️ **병렬 호출**: 한 응답에서 4~5개 동시 발송. 응답 텍스트는 첫 번째 출력 블록(React+Tailwind TSX)만 사용. SUPER CRITICAL/Node ids 안내 블록은 저장하지 않음.

저장 위치: `$CACHE/components/<id-with-dash>/code.tsx` (콜론을 대시로 치환, 예: `1:271` → `1-271`).
파일 첫 줄에 메타 주석 추가:
```ts
// node_id: <id>   name: <name>   size: <w>x<h>
```

> **컨텍스트 보호 (≥20 컴포넌트)**: `len(components) >= 20`이면 사용자에게 1회 옵션 제시:
> "총 N개 컴포넌트 — Main 컨텍스트에 직접 fetch / Agent 스폰해 별도 컨텍스트에서 처리. 권장: Agent."
> Agent 선택 시 `general-purpose` Agent에게 (a) `components-index.json` 경로, (b) `$CACHE/components/` 저장 경로, (c) 위 fetch+저장 패턴을 그대로 전달.

### 6. 완료 보고

```
📸 Figma snapshot 완료: .figma-cache/<fileKey>/
- 총 노드: N개 (depth 0~M)
- 저장된 컴포넌트: K/K개
- top-level frames: F개
- ⚠️ Figma asset URL은 7일 후 만료 — 영구 보존하려면 PNG 다운로드 필요
```

## 트러블슈팅

- **응답이 토큰 한도 초과** — Figma MCP가 응답을 파일로 떨어뜨리고 그 경로를 에러에 포함. 그 파일을 그대로 `$CACHE/raw-root-metadata.json`로 cp.
- **`symbol`이 아닌 다른 컴포넌트 태그가 나옴** — `summary.json`의 `by_type`을 확인. 새 태그가 보이면 `scripts/parse_tree.py`의 `COMPONENT_TAGS` 상수에 추가.
- **이미지/SVG asset이 필요할 때** — `code.tsx` 안의 `const imgX = "https://www.figma.com/api/mcp/asset/..."` URL을 grep해 `curl -o`로 다운로드. URL은 7일만 유효.
- **인스턴스(`instance` 태그)의 마스터 추적** — 이 스킬은 마스터(symbol)만 받는다. 인스턴스→마스터 매핑은 Figma MCP가 메타에 노출하지 않음(2026-05 기준). 필요 시 design_context로 인스턴스 자체를 fetch.
- **시간이 많이 걸림** — 컴포넌트 수가 많을 때(50+) Agent 모드 권장.
