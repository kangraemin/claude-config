#!/usr/bin/env python3
"""원고 파일을 텍스트로 뽑아 stdout에 쓴다. md/txt/hwpx/docx/pdf. (hwp는 hwp5txt가 있으면 사용)"""
import re, subprocess, sys, zipfile
from pathlib import Path


def hwpx(p):
    out = []
    with zipfile.ZipFile(p) as z:
        names = sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml", n))
        for n in names:
            xml = z.read(n).decode("utf-8", "ignore")
            for para in re.findall(r"<hp:p[ >].*?</hp:p>", xml, re.S):
                t = "".join(re.findall(r"<hp:t>(.*?)</hp:t>", para, re.S))
                out.append(re.sub(r"<[^>]+>", "", t))
    return "\n".join(out)


def docx(p):
    with zipfile.ZipFile(p) as z:
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    paras = re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
    return "\n".join("".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", x, re.S)) for x in paras)


def main():
    p = Path(sys.argv[1])
    ext = p.suffix.lower()
    if ext in (".md", ".txt"):
        text = p.read_text(encoding="utf-8", errors="ignore")
    elif ext == ".hwpx":
        text = hwpx(p)
    elif ext == ".docx":
        text = docx(p)
    elif ext == ".pdf":
        text = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True).stdout
    elif ext == ".hwp":
        text = subprocess.run(["hwp5txt", str(p)], capture_output=True, text=True).stdout
    else:
        sys.exit(f"지원 안 하는 형식: {ext}")
    sys.stdout.write(text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&"))


if __name__ == "__main__":
    main()
