import pytest, json
from test_business import app, account
from test_kb import clients, upload, post
from app.services import tutor, ai, math_check
from app.services.math_worker import verify, OK, BAD, CONDITIONS
from app.api import teaching
from app.models.knowledge import SearchRun


@pytest.mark.parametrize(
    "op,expr,answer,status",
    [
        ("equal", "x+x", "2*x", OK),
        ("simplify", "(x+1)^2", "x^2+2*x+1", OK),
        ("diff", "sin(x^2)", "cos(x^2)", BAD),
        ("diff", "sin(x^2)", "cos(x^2)*2*x", OK),
        ("diff", "cos(x)", "sin(x)", BAD),
        ("integral", "2*x", "x^2+C", OK),
        ("integral", "2*x", "x^2", CONDITIONS),
        ("equal", "x/x", "1", CONDITIONS),
        ("value", "1/x", "1", CONDITIONS),
        ("equal", "a*x", "x", CONDITIONS),
        ("left_diff", "abs(x)", "-1", OK),
        ("right_diff", "abs(x)", "1", OK),
        ("left", "abs(x)/x", "-1", OK),
        ("right", "abs(x)/x", "1", OK),
        ("limit", "abs(x)/x", "1", CONDITIONS),
        ("limit", "sin(x)/x", "1", OK),
        ("value", "piece(0,1,2)", "2", OK),
        ("solve", "x+1", "-1", OK),
        ("root", "x^2-1", "1", OK),
        ("value", "tan(x)", "1", "unsupported_operation"),
        ("value", "x+", "1", "parse_error"),
        ("value", '__import__("os")', "0", "parse_error"),
        ("value", "x^999", "1", "parse_error"),
        ("value", "1+" * 90 + "1", "1", "parse_error"),
    ],
)
def test_math(op, expr, answer, status):
    assert verify(dict(op=op, expr=expr, answer=answer)) == status


def test_timeout():
    assert math_check.verify({}, timeout=0.001) == "timeout"


def start(c, **opts):
    d = dict(title="测试", mode="mock")
    r = c.post("/api/sessions", json={**d, **opts})
    return "/api/sessions/" + str(r.json["id"]) + "/messages"


def test_dialog(clients):
    t, c = clients
    u = start(c)

    def send(**kw):
        return c.post(u, json=kw)

    a = dict(content="y=sin(x²)", answer="cos(x^2)", steps="先求外层", nonce="first")
    first = send(**a).json
    assert first["h"] == 1 and first["d"] == 2 and len(first["issues"]) == 2
    assert send(**a).status_code == 200 and len(c.get(u).json["items"]) == 2
    assert t.post(u, json=a).status_code == 404
    for n in range(2, 6):
        r = send(action="hint").json
        assert r["h"] == n and ("完整示范" in r["reply"]) == (n == 5)
    r = send(action="correct", answer="2*x*cos(x^2)", reason="补内层导数").json
    assert r["after_prompt"] and r["math"] == OK and r["prior_help"] == 5
    assert send(action="pause").status_code == 200
    assert send(action="hint").status_code == 409
    assert send(action="resume").status_code == 200
    assert "H5" in send(action="end").json["summary"]
    assert send(content="再试").status_code == 409
    u = start(c, restricted=True)
    assert send(content="测试").json["h"] == 0
    assert send(action="hint").status_code == 403
    assert (
        send(action="verify", check=dict(op="equal", expr="x", answer="x")).status_code
        == 403
    )


def test_direction(clients, monkeypatch):
    t, c = clients
    u = start(c, course_id=1)
    a = c.post(u, json=dict(content="连续所以一定可导")).json
    assert "前提" in a["reply"] and not a["sources"]
    assert c.post(u, json=dict(content="无法回答")).json["strategy"] == "反例引导"
    monkeypatch.setattr(teaching, "search", lambda *a: 1 / 0)
    assert "检索失败" in c.post(u, json=dict(content="不知道")).json["evidence"]


def test_reference(clients, app, monkeypatch):
    t, c = clients
    upload(t)
    post(t, "parse/1")
    post(
        t,
        "entry",
        fragment=2,
        data=dict(名称="example", 内容="example", 类型="数学定义", 来源类型="原文提取"),
    )
    u = start(c, course_id=1)
    assert not c.post(u, json=dict(content="example")).json["sources"]
    post(t, "review", id=1, version=1, status="已发布", reason="核对")
    monkeypatch.setattr(ai, "config", lambda: ("real", "stub", "stub"))
    monkeypatch.setattr(ai, "ready", lambda: True)
    u = start(c, mode="real", course_id=1)

    def provider(messages, mode):
        template = json.loads(
            messages[0]["content"].split("原文数据：")[-1][
                messages[0]["content"].index('{"template"') :
            ]
        )["template"]
        return ai.Reply(json.dumps(dict(template, citations=[1])))

    monkeypatch.setattr(ai, "complete", provider)
    r = c.post(u, json=dict(content="example")).json
    assert r["sources"][0]["source"]["location"] == "第 2 行" and r["citations"] == [1]
    with app.app_context():
        data = SearchRun.query.filter_by(id=r["retrieval"]).one().data
        assert data["sent"] == data["cited"] == [1]
    post(t, "review", id=1, version=2, status="已停用", reason="核查")
    assert not c.get(u).json["items"][-1]["teaching"]["sources"]


def test_schema(monkeypatch):
    d = dict(action="answer", content="条件不明")
    rule = tutor.plan("问题", d, {}, False, OK)
    for raw in ["invalid", "{}"] + [
        json.dumps(dict(rule, **patch))
        for patch in [
            dict(h=8),
            dict(reply="x" * 2000),
            dict(citations=[999]),
            dict(strategy="未知"),
            dict(hidden="x"),
        ]
    ]:
        with pytest.raises(ValueError):
            tutor.validate(raw, rule, {}, "")
    monkeypatch.setattr(
        ai,
        "complete",
        lambda *a: ai.Reply(json.dumps(dict(rule, verdict="inconsistent"))),
    )
    out, _ = tutor.teach("问题", d, {}, False, "real", [], [], OK)
    assert out["review"] and out["clarify"]
    assert tutor.plan("?", d, {}, False, "not_called")["clarify"]


@pytest.mark.parametrize(
    "text,steps,reason,math,strategy",
    [
        ("请比较两种解法", "", "", "not_called", "方法比较"),
        ("回忆定义", "", "", "not_called", "定义回忆"),
        ("求导", "先换元", "", "not_called", "自我解释"),
        ("题目不全", "", "", "not_called", "澄清题目或符号"),
        ("超出课程范围", "", "", "unsupported_operation", "澄清题目或符号"),
        ("核查符号", "先求导", "", "inconsistency_found", "错误定位"),
        ("核查计算", "", "", "verified_correct", "自我解释"),
        ("x=1", "代入", "满足等式", "verified_correct", "自我解释"),
        ("求导", "", "", "parse_error", "澄清题目或符号"),
    ],
)
def test_cases(text, steps, reason, math, strategy):
    r = tutor.plan(
        text,
        dict(content=text, steps=steps, reason=reason, action="answer"),
        {},
        False,
        math,
    )
    assert r["strategy"] == strategy and not r["advance"]


def test_guardrails(clients, monkeypatch):
    _, c = clients
    monkeypatch.setenv("TUTOR_MAX_HINT", "0")
    u = start(c)
    assert (
        c.post(u, json=dict(content="y=sin(x²)", answer="0")).json["math"]
        == "not_called"
    )
    assert c.post(u, json=dict(action="hint")).status_code == 403
    monkeypatch.setenv("TUTOR_MAX_HINT", "3")
    monkeypatch.setattr(ai, "config", lambda: ("real", "stub", "stub"))
    monkeypatch.setattr(ai, "complete", lambda *a: ai.Reply("invalid JSON"))
    u = start(c, mode="real")
    assert c.post(u, json=dict(content="例题")).json["review"]

    def fail(*args):
        raise ai.Failure("timeout")

    monkeypatch.setattr(ai, "complete", fail)
    assert c.post(u, json=dict(content="再次提交")).status_code == 502
    assert c.get(u).json["items"][-1]["status"] == "failed"


def test_directions_and_levels(clients, monkeypatch):
    _, c = clients
    u = start(c)
    r = c.post(u, json=dict(content="可导所以连续")).json
    assert not r["issues"] and r["strategy"] == "自我解释"
    assert (
        tutor.math_request("y=sin(x²)", {"answer": "y' = cos(x²)"})["answer"]
        == "cos(x^2)"
    )
    assert verify(dict(op="equal", expr="0.10000000000000001", answer="0.1")) == BAD
    levels = set()
    for text, status in [
        ("定义", "not_called"),
        ("一步", "not_called"),
        ("求导", BAD),
        ("比较", "not_called"),
        ("换元", OK),
    ]:
        r = tutor.plan(
            text,
            dict(action="answer", content=text, reason="说明" if status == OK else ""),
            {"h": 1},
            False,
            status,
        )
        assert r["h"] == 1
        levels.add(r["d"])
    assert levels == {1, 2, 3, 4, 5}
    monkeypatch.setattr(ai, "complete", lambda *a: pytest.fail("restricted model call"))
    u = start(c, restricted=True)
    assert c.post(u, json=dict(content="独立尝试")).json["local_only"]
