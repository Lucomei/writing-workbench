"""本地课程写作工具。仅依赖 Python 标准库。"""
import argparse
import hashlib
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def new(name):
    if (not name.strip() or name.endswith((" ", ".")) or
            re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or
            re.match(r'^(con|prn|aux|nul|com\d|lpt\d)(\.|$)', name, re.I)):
        raise ValueError("请使用合法的单个文件夹名称")
    folder = ROOT / "作业" / name
    folder.mkdir(parents=True, exist_ok=False)
    for part in ("原始材料", "资料", "图表", "稿件", "检测", "交付"):
        (folder / part).mkdir()
    for src in (ROOT / "templates").iterdir():
        if src.is_file() and src.suffix in (".md", ".csv"):
            encoding = "utf-8-sig" if src.suffix == ".csv" else "utf-8"
            content = src.read_text(encoding=encoding).replace("{{题目}}", name)
            (folder / src.name).write_text(content, encoding=encoding)
    print(folder)


def inspect(path):
    with zipfile.ZipFile(path) as doc:
        xml = ET.fromstring(doc.read("word/document.xml"))
    body = xml.find(W + "body")
    if body is None:
        raise ValueError("没有找到主文档正文")
    fields = " ".join((e.text or "") if e.tag == W + "instrText"
                      else e.get(W + "instr", "") for e in body.iter()
                      if e.tag in (W + "instrText", W + "fldSimple"))
    print("SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    print("目录域", bool(re.search(r"\bTOC\b", fields, re.I)))
    print("表格", len(list(body.iter(W + "tbl"))), "绘图对象", len(list(body.iter(W + "drawing"))))
    paragraphs = body.findall(W + "p")
    texts = ["".join(t.text or "" for t in p.iter(W + "t")) for p in paragraphs]
    print("主文档表外段落非空白字符（含封面、目录和文献）",
          len(re.sub(r"\s", "", "".join(texts))))
    print("以下段落号从1起算，便于定位")
    for i, (p, text) in enumerate(zip(paragraphs, texts), 1):
        if text.startswith(("图", "表", "数据来源", "参考文献")) or p.find(
                W + "pPr/" + W + "outlineLvl") is not None:
            print(i, text[:55])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    sub.add_parser("new").add_argument("name")
    sub.add_parser("inspect").add_argument("docx", type=Path)
    args = parser.parse_args()
    try:
        if hasattr(args, "name"):
            new(args.name)
        else:
            inspect(args.docx)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        parser.error(str(exc))
