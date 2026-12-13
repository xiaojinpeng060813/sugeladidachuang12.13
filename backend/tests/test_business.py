import pytest, secrets
from flask_migrate import upgrade
from werkzeug.security import check_password_hash
from app import create_app, db
from app.models import Account, Audit, Login, Invocation, now
from app.services import ai


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "mock")
    monkeypatch.setenv("APP_ENV", "development")
    a = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + str(tmp_path / "test.sqlite"),
        }
    )
    with a.app_context():
        upgrade(revision="0001")
        db.session.execute(db.text("CREATE TABLE legacy (id INTEGER)"))
        db.session.execute(db.text("INSERT INTO legacy VALUES (9)"))
        db.session.commit()
        upgrade()
        assert db.session.scalar(db.text("SELECT id FROM legacy")) == 9
    yield a


def account(app, name, roles=None):
    c = app.test_client()
    d = dict(username=name, password="Test9" + secrets.token_hex(8))
    assert c.post("/api/register", json=d).status_code == 201
    with app.app_context():
        u = Account.query.filter_by(username=name).one()
        assert u.password_hash != d["password"] and check_password_hash(
            u.password_hash, d["password"]
        )
        if roles:
            u.roles = roles
            db.session.commit()
    token = c.post("/api/login", json=d).json["token"]
    c.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + token
    return c, d


def test_auth(app):
    c = app.test_client()
    assert c.get("/api/me").status_code == 401
    assert (
        c.post("/api/register", json={"username": "!", "password": "1"}).status_code
        == 400
    )
    c, d = account(app, "demo")
    assert c.post("/api/register", json=d).status_code == 409
    assert (
        c.post(
            "/api/register", json=dict(d, username="other", roles=["admin"])
        ).status_code
        == 400
    )
    assert c.post("/api/login", json=dict(d, password="wrong")).status_code == 401
    assert c.get("/api/users").status_code == 403
    assert c.patch("/api/me", json={"roles": ["admin"]}).status_code == 400
    assert c.patch("/api/me", json={"name": "新名字"}).json["name"] == "新名字"
    assert c.get("/api/me").json["name"] == "新名字"
    assert c.post("/api/logout").status_code == 200
    assert c.get("/api/me").status_code == 401
    c, _ = account(app, "expired")
    with app.app_context():
        Login.query.one().expires = now()
        db.session.commit()
    assert c.get("/api/me").status_code == 401


def test_scope(app):
    admin, _ = account(app, "boss", ["admin"])
    teacher, _ = account(app, "teacher", ["teacher"])
    student, _ = account(app, "learner")
    assert admin.get("/api/users").status_code == 200
    assert student.post("/api/courses", json={}).status_code == 403
    private = admin.post("/api/courses", json=dict(code="X", name="X")).json
    assert teacher.patch("/api/courses/1", json={"name": "hack"}).status_code == 403
    assert (
        teacher.post("/api/chapters", json={"course_id": private["id"]}).status_code
        == 403
    )
    course = teacher.post("/api/courses", json=dict(code="M", name="数学")).json
    assert (
        teacher.post(
            "/api/chapters", json=dict(course_id=course["id"], name="test", position=-1)
        ).status_code
        == 400
    )
    chapter = teacher.post(
        "/api/chapters", json=dict(course_id=course["id"], name="微积分", position=1)
    ).json
    for i in range(21):
        assert (
            teacher.post(
                "/api/questions",
                json=dict(
                    name=f"极限{i}",
                    chapter_id=chapter["id"],
                    kind="证明",
                    answer="hidden",
                ),
            ).status_code
            == 201
        )
    assert len(student.get("/api/questions?page=2&chapter_id=1").json["items"]) == 1
    assert len(student.get("/api/questions?q=极限20").json["items"]) == 1
    assert "answer" not in student.get("/api/questions/1").json
    assert student.get("/api/questions?manage=1").status_code == 403
    assert (
        teacher.patch("/api/questions/1", json=dict(name="修改", active=False)).json[
            "name"
        ]
        == "修改"
    )
    assert student.get("/api/questions/1").status_code == 404
    assert teacher.patch("/api/courses/2", json=dict(active=False)).status_code == 200
    assert not student.get("/api/questions").json["items"]
    assert (
        admin.patch(
            "/api/users/2", json={"roles": ["student", "researcher"]}
        ).status_code
        == 200
    )
    assert teacher.get("/api/me").status_code == 401
    with app.app_context():
        assert Audit.query.count() == 1


def test_history(app, monkeypatch):
    a, _ = account(app, "alice")
    b, _ = account(app, "bob")
    url = "/api/sessions/1/messages"
    assert (
        a.post("/api/sessions", json=dict(title="数学", mode="mock")).status_code == 201
    )
    assert b.get(url).status_code == 404 and b.post(url, json={}).status_code == 404
    assert a.post(url, json=dict(content="x" * 6001)).status_code == 400
    for text in ["$x$", "$$y$$"]:
        assert a.post(url, json=dict(content=text)).status_code == 201
    items = a.get(url).json["items"]
    assert [m["content"] for m in items[::2]] == ["$x$", "$$y$$"]
    assert all(m["mode"] == "mock" for m in items)
    assert "模拟模式" in items[1]["content"]
    assert a.get("/api/logs").status_code == 403
    monkeypatch.setenv("AI_MODE", "real")
    monkeypatch.delenv("AI_KEY", raising=False)
    assert a.post(url, json=dict(content="test")).status_code == 409
    a.post("/api/sessions", json=dict(title="test", mode="real"))
    url = "/api/sessions/2/messages"
    assert a.post(url, json=dict(content="test")).status_code == 502
    assert [m["status"] for m in a.get(url).json["items"]] == ["failed"]
    with app.app_context():
        last = Invocation.query.order_by(Invocation.id.desc()).first()
        assert last.error == "unconfigured" and last.input_tokens is None


def test_adapter(monkeypatch):
    for k, v in dict(
        AI_MODE="real",
        AI_PROVIDER="openai-compatible",
        AI_MODEL="demo",
        AI_KEY="dummy-secret",
        AI_BASE_URL="https://example.invalid",
    ).items():
        monkeypatch.setenv(k, v)
    data = {"choices": [{"message": {"content": "ok"}}], "usage": {"prompt_tokens": 3}}
    monkeypatch.setattr(ai, "exchange", lambda payload: data)
    assert ai.complete([], "real") == ai.Reply("ok", 3, None)
    for failure, code in [
        (TimeoutError(), "timeout"),
        (ai.Failure("provider"), "provider"),
        (ValueError("dummy-secret"), "invalid_response"),
    ]:

        def fail(payload):
            raise failure

        monkeypatch.setattr(ai, "exchange", fail)
        with pytest.raises(ai.Failure, match=code) as exc:
            ai.complete([], "real")
        assert "dummy-secret" not in str(exc.value)


def test_second_provider_and_retry(monkeypatch):
    for k, v in dict(
        AI_MODE="real",
        AI_PROVIDER="anthropic",
        AI_MODEL="demo",
        AI_KEY="dummy-secret",
        AI_BASE_URL="https://example.invalid",
    ).items():
        monkeypatch.setenv(k, v)
    calls = []

    def respond(payload):
        calls.append(payload)
        if len(calls) == 1:
            raise ai.Failure("busy")
        return {
            "content": [{"type": "text", "text": "test"}],
            "usage": {"output_tokens": 5},
        }

    monkeypatch.setattr(ai, "exchange", respond)
    assert ai.complete([], "real") == ai.Reply("test", None, 5)
    assert len(calls) == 2 and calls[0]["max_tokens"] > 0
    monkeypatch.setenv("AI_MODE", "mock")
    assert ai.complete([], "mock") == ai.complete([], "mock")
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(ai.Failure):
        ai.complete([], "mock")
