import hashlib, os, sys, subprocess, json, secrets
from pathlib import Path
from flask import g, abort, request, current_app, send_file
from . import api
from .auth import require, commit, string, body
from .library import number
from ..config import ROOT
from ..models import db, Course, Chapter, now
from ..models.knowledge import (
    Material,
    Fragment,
    Entry,
    Record,
    Vertex,
    Edge,
    SearchRun,
    Benchmark,
)


def scope(cid, manage=True):
    c = db.get_or_404(Course, cid)
    if manage:
        require("teacher", "admin")
        if "admin" not in g.user.roles and c.teacher != g.user.id:
            abort(403)
    elif not c.active:
        abort(404)
    return c


def get(model, cid, key):
    return model.query.filter_by(course_id=cid, id=number(key)).first_or_404()


def audit(cid, kind, subject, **data):
    db.session.add(
        Record(course_id=cid, actor=g.user.id, kind=kind, subject=subject, data=data)
    )


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def directory():
    p = Path(
        current_app.config.get("PRIVATE_DIR")
        or os.getenv("PRIVATE_DIR")
        or ROOT / "data" / "private"
    )
    p.mkdir(mode=0o700, parents=True, exist_ok=True)
    return p


formats = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
    "md": "text/markdown",
    "markdown": "text/markdown",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
}


@api.post("/kb/<int:cid>/upload")
def upload(cid):
    scope(cid)
    request.max_content_length = 9 * 1024**2
    f = request.files.get("file")
    if not f or request.form.get("rights") != "yes":
        abort(400)
    name = string(f.filename, 200)
    ext = name.lower().split(".")[-1]
    if (
        any(c in name for c in "/\\:\r\n")
        or "." not in name
        or ext not in formats
        or f.mimetype
        not in (
            formats[ext],
            "application/octet-stream",
            "text/plain" if ext in ("md", "markdown") else formats[ext],
        )
    ):
        abort(415)
    chapter = request.form.get("chapter")
    if chapter and (
        not chapter.isdecimal()
        or len(chapter) > 9
        or not Chapter.query.filter_by(course_id=cid, id=int(chapter)).first()
    ):
        abort(400)
    raw = f.read()
    if not raw:
        abort(400)
    if len(raw) > 8 * 1024**2:
        abort(413)
    if ext in ("pdf", "png", "jpg", "jpeg", "docx") and not raw.startswith(
        {
            "pdf": b"%PDF-",
            "png": b"\x89PNG\r\n\x1a\n",
            "jpg": b"\xff\xd8",
            "jpeg": b"\xff\xd8",
            "docx": b"PK\x03\x04",
        }[ext]
    ):
        abort(415)
    if ext in ("txt", "md", "markdown"):
        try:
            raw.decode("utf8")
        except UnicodeError:
            abort(415)
        if b"\0" in raw or raw.startswith((b"%PDF-", b"MZ")):
            abort(415)
    q = Material.query.filter_by(course_id=cid)
    if q.filter_by(digest=digest(raw)).first():
        abort(409)
    doc = Material(
        course_id=cid,
        actor=g.user.id,
        chapter_id=int(chapter) if chapter else None,
        name=name,
        digest=digest(raw),
        storage=secrets.token_hex(24),
        version=q.filter_by(name=name).count() + 1,
        demo=request.form.get("demo") == "yes",
        status="待解析",
        data=dict(
            size=len(raw),
            mime=formats[ext],
            rights=True,
            source=string(request.form.get("source", "课程资料"), 100),
            parser="text-v1",
        ),
    )
    path = directory() / doc.storage
    with path.open("xb") as out:
        out.write(raw)
    try:
        db.session.add(doc)
        commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return dict(id=doc.id), 201


@api.get("/kb/<int:cid>/file/<int:key>")
def download(cid, key):
    scope(cid)
    d = get(Material, cid, key)
    return send_file(
        directory() / d.storage,
        as_attachment=True,
        download_name=d.name,
        mimetype="application/octet-stream",
    )


@api.post("/kb/<int:cid>/parse/<int:key>")
def parse(cid, key):
    scope(cid)
    d = get(Material, cid, key)
    if not d.active:
        abort(409)
    if Fragment.query.filter_by(material_id=key).first():
        return dict(status=d.status)
    d.status = "解析中"
    commit()
    try:
        raw = (directory() / d.storage).read_bytes()
        if digest(raw) != d.digest:
            raise ValueError()
        size = max(100, min(2000, int(os.getenv("CHUNK_SIZE", "900"))))
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(ROOT / "backend/app/services/parse_file.py"),
                d.name.split(".")[-1].lower(),
                str(size),
            ],
            input=raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=18,
            check=True,
            env={
                k: os.environ[k]
                for k in ("SYSTEMROOT", "TEMP", "PATH")
                if k in os.environ
            },
        )
        parts, miss = json.loads(result.stdout)
        d.status = (
            ("部分成功" if parts else "需要 OCR 或人工核对") if miss else "解析成功"
        )
        d.data = {**d.data, "missing": miss}
        d.error = ""
        for n, (t, loc) in enumerate(parts, 1):
            db.session.add(
                Fragment(
                    material_id=key,
                    position=n,
                    content=t,
                    locator=loc,
                    digest=digest(t.encode()),
                )
            )
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        d.status = "解析失败"
        d.error = type(e).__name__
    audit(cid, "解析", key, status=d.status, error=d.error)
    commit()
    return dict(status=d.status)


@api.post("/kb/<int:cid>/archive/<int:key>")
def archive(cid, key):
    scope(cid)
    d = get(Material, cid, key)
    d.active = False
    d.status = "已归档"
    audit(cid, "归档", key)
    commit()
    return dict(ok=True)
