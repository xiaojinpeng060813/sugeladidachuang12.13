from test_business import app, account
from app.api.search import metrics
from app.services import embedding as emb, ai
from app.models.knowledge import SearchRun
from io import BytesIO
import pytest


@pytest.fixture
def clients(app, tmp_path, monkeypatch):
    monkeypatch.setenv("EMBED_ENABLED", "no")
    app.config["PRIVATE_DIR"] = tmp_path / "files"
    t = account(app, "teacher", ["teacher"])[0]
    s = account(app, "student")[0]
    t.post("/api/courses", json=dict(name="测试", code="T"))
    return t, s


base = "/api/kb/1"


def upload(t, name="a.md", raw=b"# demo\nexample"):
    return t.post(base + "/upload", data=dict(file=(BytesIO(raw), name), rights="yes"))


def post(t, url, **kw):
    r = t.post(base + "/" + url, json=kw)
    assert r.status_code < 300, (url, r.data)
    return r.json


def test_files(clients, app):
    t, s = clients
    from PIL import Image
    from docx import Document
    from pypdf import PdfWriter

    assert upload(s).status_code == 403
    other = account(app, "other", ["teacher"])[0]
    assert upload(other).status_code == 403
    for name, raw in [
        ("a.txt", b""),
        ("a.pdf", b"text"),
        ("../x.txt", b"a"),
        ("x.txt", b"a" * 8500000),
    ]:
        assert upload(t, name, raw).status_code >= 400
    for ext in ["txt", "md", "docx", "pdf", "png", "jpeg", "broken.pdf", "mixed.pdf"]:
        buf = BytesIO()
        if ext == "docx":
            doc = Document()
            doc.add_heading("Title", 1)
            doc.add_paragraph("demo")
            doc.save(buf)
        elif ext in ("png", "jpeg"):
            Image.new("RGB", (4, 4)).save(buf, ext)
        elif ext in ("pdf", "mixed.pdf"):
            from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

            pdf = PdfWriter()
            pdf.add_blank_page(200, 200)
            if ext == "mixed.pdf":
                page = pdf.add_blank_page(200, 200)
                stream = DecodedStreamObject()
                stream.set_data(b"BT /F1 12 Tf (Hello) Tj ET")
                page[NameObject("/Contents")] = stream
                page[NameObject("/Resources")] = DictionaryObject(
                    {
                        NameObject("/Font"): DictionaryObject(
                            {
                                NameObject("/F1"): DictionaryObject(
                                    {NameObject("/BaseFont"): NameObject("/Helvetica")}
                                )
                            }
                        )
                    }
                )
            pdf.write(buf)
        elif ext == "broken.pdf":
            buf.write(b"%PDF-broken")
        else:
            buf.write(ext.encode())
        key = str(upload(t, "f." + ext, buf.getvalue()).json["id"])
        state = post(t, "parse/" + key)["status"]
        assert state == (
            "解析失败"
            if ext == "broken.pdf"
            else (
                "部分成功"
                if ext == "mixed.pdf"
                else (
                    "需要 OCR 或人工核对"
                    if ext in ("png", "jpeg", "pdf")
                    else "解析成功"
                )
            )
        )
        assert post(t, "parse/" + key)["status"] == state
        assert s.get(base + "/file/" + key).status_code == 403
        assert t.get(base + "/file/" + key).data == buf.getvalue()
    assert len(t.get(base + "?manage=1").json["chunks"]) == 5
    assert upload(t, "f.txt", b"new").status_code == 201
    assert upload(t, "other.txt", b"new").status_code == 409


def test_flow(clients, app, monkeypatch):
    t, s = clients
    upload(t)
    post(t, "parse/1")
    for i in (1, 2):
        data = dict(
            名称="测试" + str(i), 内容="example", 类型="数学定义", 来源类型="原文提取"
        )
        post(t, "entry", fragment=i if i == 2 else 2, data=data)
        assert len(post(s, "search", q="example")["results"]) == i - 1
        review = dict(id=i, status="已发布", version=1, reason="核对")
        assert s.post(base + "/review", json=review).status_code == 403
        post(t, "review", **review)
        post(
            t, "graph", entry_id=i, label=data["名称"], kind="数学定义", status="已发布"
        )

    def edge(a, b, k="学习先修"):
        return dict(edge=True, start=a, end=b, kind=k, status="已发布", entry_id=1)

    post(t, "graph", **edge(1, 2))
    assert t.post(base + "/graph", json=edge(2, 1)).status_code == 422
    post(t, "graph", **edge(2, 1, "数学推出"))
    assert s.get(base).json["paths"]["1"] == [[1, 2]]
    r = post(s, "search", q="测试1", k=1)
    assert (
        r["related"]
        and r["mode"] == "关键词降级"
        and r["results"][0]["source"]["location"] == "第 2 行"
    )
    with app.app_context():
        assert SearchRun.query.filter_by(id=r["id"]).one().data["results"][0]["id"] == 1
    assert not post(s, "search", q="xyz")["results"]
    assert not post(s, "search", q="example", mode="语义")["results"]
    post(t, "evaluate", q="测试1", labels=[1])
    assert post(t, "evaluate", id=1, k=1)["metrics"]["mrr"] == 1
    monkeypatch.setattr(emb, "ready", lambda: True)
    monkeypatch.setattr(emb, "embed", lambda texts: [[1.0, 0.0] for x in texts])
    post(t, "index", consent=True)
    assert len(post(s, "search", q="example")["results"]) == 2
    assert len(post(s, "search", q="xyz", mode="语义")["results"]) == 2
    post(t, "review", id=1, status="已停用", version=2, reason="撤销")
    assert not s.get(base).json["edges"]
    post(t, "archive/1")
    assert not post(s, "search", q="example")["results"]


def test_extract(clients, monkeypatch):
    t, s = clients
    upload(t)
    post(t, "parse/1")
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "config", lambda: ("real", "stub", "stub"))
    for text in ["bad", "{}", '{"类型":1}', '{"名称":"x","类型":"定理","内容":"y"}']:
        monkeypatch.setattr(ai, "complete", lambda *args: ai.Reply(text))
        r = t.post(base + "/extract", json=dict(fragment=1, consent=True))
        assert r.status_code == (200 if "名称" in text else 502)
    assert (
        t.post(
            base + "/review", json=dict(id=1, status="已发布", version=1, reason="检查")
        ).status_code
        == 422
    )
    assert not s.get(base).json["items"]


def test_metrics():
    assert metrics([], [], 3) == {}
    assert metrics([3, 2, 4], [1, 2], 3) == dict(
        hit=True, mrr=0.5, precision=1 / 3, recall=0.5
    )


def test_versions_and_scope(clients, app):
    t, s = clients
    upload(t)
    post(t, "parse/1")
    t.post("/api/courses", json=dict(name="另一课", code="B"))
    v = dict(名称="测试", 内容="example", 类型="数学概念", 来源类型="人工撰写")
    assert t.post("/api/kb/2/entry", json=dict(fragment=2, data=v)).status_code == 404
    assert t.post(base + "/entry", json=dict(data=v)).status_code == 400
    assert s.get(base + "?manage=1").status_code == 403
    for n in range(2):
        post(t, "entry", fragment=2, data=v)
    assert t.get(base + "?manage=1").json["candidates"][0]["similar"] == [2]
    for version, state in enumerate(["退回修改", "已拒绝", "待核查"], 1):
        post(t, "review", id=1, version=version, status=state, reason="核对")
    post(t, "entry", id=1, version=4, fragment=2, data=v)
    post(t, "review", id=1, version=5, status="已发布", reason="已核对")
    assert s.get(base).json["items"][0]["version"] == 6
    assert not s.post("/api/kb/2/search", json={"q": "测试"}).json["results"]
    assert s.post(base + "/search", json={"q": "测试", "k": 31}).status_code == 400
    assert (
        len(
            [
                r
                for r in t.get(base + "?manage=1").json["history"]
                if r["kind"] == "知识" and r["subject"] == 1
            ]
        )
        == 6
    )
    assert s.post(base + "/graph", json={}).status_code == 403
    post(t, "graph", entry_id=1, label="测试", kind="数学概念", status="已发布")
    post(
        t,
        "graph",
        id=1,
        version=1,
        entry_id=1,
        label="测试",
        kind="数学定义",
        status="已停用",
    )
    assert not s.get(base).json["vertices"]


@pytest.mark.parametrize("provider", ["compatible", "ollama"])
def test_embedding_protocol(monkeypatch, provider):
    for k, v in dict(
        ENABLED="yes",
        URL="https://example.invalid/embed",
        MODEL="test",
        VERSION="1",
        PROVIDER=provider,
        DIM="2",
    ).items():
        monkeypatch.setenv("EMBED_" + k, v)

    class Stub:
        status = 200

        def request(self, *args):
            pass

        def close(self):
            pass

        def getresponse(self):
            return self

        def read(self, n):
            return b'{"data":[{"index":0,"embedding":[3,4]}],"embeddings":[[3,4]]}'

    monkeypatch.setattr(emb.http.client, "HTTPSConnection", lambda *a, **kw: Stub())
    assert emb.embed(["test"]) == [[0.6, 0.8]]
