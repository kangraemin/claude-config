"""Figma metadata XML(JSON wrap) → 노드 트리 JSON 변환.

usage: parse_tree.py <raw-metadata.json> <out-dir>

입력: mcp__figma__get_metadata 응답 JSON (Figma MCP가 응답 크기 초과 시
디스크에 떨어뜨리는 파일과 동일 포맷 — 최상위가 [{"type":"text","text":"<canvas>...</canvas>"}, ...]).
출력: <out-dir>/{tree.json, summary.json, components-index.json}
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Figma MCP가 component master에 부여하는 XML 태그.
# Figma는 "symbol"을 쓰고, 다른 빌드에선 "component"/"component-set"이 올 수도 있어 함께 매칭.
COMPONENT_TAGS = {"symbol", "component", "component-set", "componentSet"}


def extract_xml(raw_path: Path) -> str:
    data = json.loads(raw_path.read_text())
    for entry in data:
        if entry.get("type") == "text" and entry["text"].lstrip().startswith("<"):
            return entry["text"]
    raise ValueError("no XML text entry found in raw metadata")


def walk(node: ET.Element, depth: int, parent_id: str | None, out: list[dict]) -> None:
    attrs = node.attrib
    nid = attrs.get("id")
    if nid is None:
        for ch in node:
            walk(ch, depth, parent_id, out)
        return
    out.append({
        "id": nid,
        "type": node.tag,
        "name": attrs.get("name", ""),
        "depth": depth,
        "parent_id": parent_id,
        "x": float(attrs.get("x", 0) or 0),
        "y": float(attrs.get("y", 0) or 0),
        "width": float(attrs.get("width", 0) or 0),
        "height": float(attrs.get("height", 0) or 0),
        "child_count": len(list(node)),
    })
    for ch in node:
        walk(ch, depth + 1, nid, out)


def main(raw_path: str, out_dir: str) -> int:
    raw = Path(raw_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    xml_text = extract_xml(raw)
    root = ET.fromstring(xml_text)

    nodes: list[dict] = []
    walk(root, 0, None, nodes)

    (out / "tree.json").write_text(json.dumps(nodes, ensure_ascii=False, indent=2))

    by_type: dict[str, int] = {}
    by_depth: dict[int, int] = {}
    for n in nodes:
        by_type[n["type"]] = by_type.get(n["type"], 0) + 1
        by_depth[n["depth"]] = by_depth.get(n["depth"], 0) + 1

    summary = {
        "total_nodes": len(nodes),
        "max_depth": max(by_depth) if by_depth else 0,
        "by_type": dict(sorted(by_type.items(), key=lambda kv: -kv[1])),
        "by_depth": dict(sorted(by_depth.items())),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))

    components = [n for n in nodes if n["type"] in COMPONENT_TAGS]
    top_frames = [n for n in nodes if n["depth"] == 1]
    (out / "components-index.json").write_text(json.dumps({
        "components": components,
        "top_level_frames": top_frames,
    }, ensure_ascii=False, indent=2))

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\ncomponents: {len(components)}, top_frames: {len(top_frames)}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: parse_tree.py <raw-metadata.json> <out-dir>", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
