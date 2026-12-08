"""从拖给猫咪的文件里读出文字（不依赖第三方库）。"""
import re
import zipfile
from pathlib import Path

TEXT_EXT = {".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".log", ".py", ".js", ".ts", ".java",
            ".c", ".cpp", ".h", ".go", ".rs", ".html", ".htm", ".xml", ".yaml", ".yml", ".ini", ".sql", ".sh"}
MAX_CHARS = 12000


class UnsupportedFile(Exception):
    pass


def _docx(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    return re.sub(r"<[^>]+>", "", xml)


def _pptx(path: Path) -> str:
    out = []
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml", n))
        for n in sorted(names, key=lambda n: int(re.findall(r"\d+", n)[0])):
            xml = z.read(n).decode("utf-8", errors="ignore")
            out.append(" ".join(re.findall(r"<a:t>([^<]*)</a:t>", xml)))
    return "\n".join(out)


def read_text(path) -> str:
    """返回文件文字（最多 MAX_CHARS 字）；不支持的格式抛 UnsupportedFile。"""
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".docx":
        text = _docx(p)
    elif ext == ".pptx":
        text = _pptx(p)
    elif ext in TEXT_EXT:
        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("gbk", errors="ignore")
    else:
        raise UnsupportedFile(ext or "无扩展名")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise UnsupportedFile("文件里没有读到文字")
    return text[:MAX_CHARS]
