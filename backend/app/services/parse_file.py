"""Bounded child process. No application imports or external services."""

import sys, json, re, zipfile, io


def parse(raw, ext, limit):
    f = io.BytesIO(raw)
    chunks = []
    missing = []
    headings = {}

    def add(text, loc, level=0):
        if level:
            headings[level] = text[:150]
            for k in list(headings):
                if k > level:
                    del headings[k]
        if not text.strip():
            return
        for i in range(0, len(text), limit):
            if len(chunks) >= 3000:
                raise ValueError()
            chunks.append(
                [
                    text[i : i + limit],
                    dict(location=loc, offset=i, heading=" / ".join(headings.values())),
                ]
            )

    if ext == "pdf":
        from pypdf import PdfReader

        if not raw.startswith(b"%PDF-"):
            raise ValueError()
        pdf = PdfReader(f)
        if pdf.is_encrypted or not 1 <= len(pdf.pages) <= 200:
            raise ValueError()
        for n, page in enumerate(pdf.pages, 1):
            try:
                t = page.extract_text() or ""
            except Exception:
                t = ""
            loc = f"第 {n} 页"
            if not t.strip():
                missing.append(loc)
            else:
                add(t, loc)
    elif ext == "docx":
        from docx import Document

        with zipfile.ZipFile(f) as z:
            if (
                len(z.filelist) > 1000
                or sum(i.file_size for i in z.filelist) > 32000000
                or any("vbaProject" in i for i in z.namelist())
            ):
                raise ValueError()
            xml = z.read("word/document.xml")
            if b"<!DOCTYPE" in xml:
                raise ValueError()
            if any(k in xml for k in (b"<w:tbl", b"<m:oMath", b"<w:drawing")):
                missing.append("表格、公式或图片请核对原件")
        for n, p in enumerate(Document(f).paragraphs, 1):
            m = re.match(r"Heading (\d)", p.style.name)
            add(p.text, f"第 {n} 段", int(m[1]) if m else 0)
    elif ext in ("txt", "md", "markdown"):
        t = raw.decode("utf-8-sig")
        if re.search(r"[\x00-\x08\x0b\x0e-\x1f]", t) or t.startswith(
            ("%PDF-", "MZ", "PK\x03")
        ):
            raise ValueError()
        for n, line in enumerate(t.splitlines(), 1):
            m = re.match(r"^(#{1,6})\s", line)
            add(
                line,
                f"第 {n} 行",
                len(m[1]) if m else int(bool(re.match(r"^第.{1,10}[章节]", line))),
            )
    else:
        from PIL import Image

        im = Image.open(f)
        if (
            im.format != ("PNG" if ext == "png" else "JPEG")
            or im.width * im.height > 16000000
        ):
            raise ValueError()
        im.load()
        missing.append("原图")
    if not chunks and not missing:
        raise ValueError()
    return chunks, missing


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
    print(
        json.dumps(
            parse(sys.stdin.buffer.read(), sys.argv[1], int(sys.argv[2])),
            ensure_ascii=True,
        )
    )
