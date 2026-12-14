"""Synthetic trajectories only, isolated TESTING dataset."""

from test_business import app, account
from test_kb import clients, upload, post
from app.models import now, db
from app.models.learning import LearningEvent, Snapshot, Evidence
from app.services.profile import classify, timing
from app.services.recommend import priorities, prerequisite
from datetime import timedelta
from types import SimpleNamespace
import pytest

P = dict(stable=3, days=2, errors=2, strong=3, gap=7, idle=900, stale=30)


def trajectory(code):
    rows = []
    for i, c in enumerate(code):
        rows.append(
            dict(
                status="不一致" if c in "XF" else "未知" if c == "?" else "一致",
                help={"W": 2, "S": 3, "H": 5}.get(c, 0),
                independent=c in "IT",
                reason=True,
                family=str(i),
                date=(now() - timedelta(days=len(code) - i)).date().isoformat(),
                transfer=c in "TF",
            )
        )
    return classify(rows, P, now())


@pytest.mark.parametrize(
    "code,state",
    [
        ("I", "S3"),
        ("XC", "S0"),
        ("XW", "S0"),
        ("XS", "S2"),
        ("XH", "S2"),
        ("XXX", "S1"),
        ("IF", "S0"),
        ("ST", "S3"),
        ("III", "S4"),
        ("IIIXX", "S1"),
        ("", "S0"),
        ("???", "S0"),
        ("IXI", "S0"),
    ],
)
def test_paths(code, state):
    s = trajectory(code)
    assert s["state"] == state
    if code in ["IF", "IIIXX", "IXI"]:
        assert s["conflict"]


def test_order():
    for code, kind in [
        ("IF", "迁移练习"),
        ("S", "减少提示练习"),
        ("III", "迁移练习"),
        ("I", "同类变式题"),
        ("", "基础练习"),
        ("IX", "基础练习"),
    ]:
        assert priorities(trajectory(code))[0][0] == kind
    for issue, kind in [
        ("定理适用条件遗漏", "定理适用条件辨析"),
        ("概念混淆", "反例学习"),
    ]:
        assert priorities(dict(trajectory(""), issues=[issue]))[0][0] == kind
    vs = [dict(id=i, entry_id=i + 1) for i in [1, 2]]
    edges = [dict(start=1, end=2, id=7, kind="学习先修")]
    assert prerequisite(2, vs, edges, {3: "S1"}) == (3, 7)
    assert prerequisite(2, vs, edges, {3: "S3"}) == (None, None)


def test_clock():
    start = now()

    def ev(k, t, w=0):
        return SimpleNamespace(
            kind=k, created=start + timedelta(seconds=t), meta=dict(wait_ms=w)
        )

    seq = [ev("开始作答", 0), ev("离开", 1), ev("返回", 7), ev("系统判断", 12, 2000)]
    assert timing(seq, 900)["active"] == 4
    assert not timing(seq[1:], 900) and not timing(seq[:2], 900) and not timing(seq, 2)


base = "/api/learning/"


def send(c, url, **d):
    r = c.post(base + url, json=d)
    assert r.status_code < 300, (url, r.data)
    return r.json


def prepare(t, s):
    send(s, "notice", enabled=True, version="notice-1")
    upload(t)
    post(t, "parse/1")
    post(
        t,
        "entry",
        fragment=2,
        data=dict(名称="example", 内容="example", 类型="数学定义", 来源类型="原文提取"),
    )
    post(t, "review", id=1, version=1, status="已发布", reason="核对")
    assert (
        t.post(
            "/api/chapters", json=dict(course_id=1, name="章", position=1)
        ).status_code
        == 201
    )


def question(t, purpose, name):
    r = t.post(
        "/api/questions",
        json=dict(
            chapter_id=1, name=name, answer="2*x", kind="计算", explanation="x+x=2*x"
        ),
    )
    assert r.status_code == 201
    qid = r.json["id"]
    send(t, "review/" + str(qid), entry=1, purpose=purpose, family=name)
    return qid


def test_events(clients, app):
    t, s = clients
    assert (
        s.post(base + "events", json=dict(kind="进入页面", nonce="a")).status_code
        == 403
    )
    send(s, "notice", enabled=True, version="notice-1")
    assert send(s, "events", kind="进入页面", nonce="a") == send(
        s, "events", kind="进入页面", nonce="a"
    )
    assert (
        s.post(
            base + "events", json=dict(kind="系统判断", nonce="b", owner=1)
        ).status_code
        == 400
    )
    assert s.get(base + "events?since=wrong").status_code == 400
    assert not t.get(base + "events").json["items"]
    cid = s.post("/api/sessions", json=dict(title="模拟", mode="mock")).json["id"]
    url = f"/api/sessions/{cid}/messages"
    for i in range(3):
        assert (
            s.post(
                url,
                json=dict(
                    content="有其他方法吗", steps="先换元", answer="1", nonce=str(i)
                ),
            ).status_code
            == 201
        )
        send(s, "events", kind="探索提问", nonce=str(i), session=cid)
    rows = s.get(base + "events?dataset=mock").json["items"]
    assert all(e["created"].endswith("Z") and e["dataset"] == "mock" for e in rows)
    assert any(e["turn_id"] and e["kind"] == "系统判断" for e in rows)
    with app.app_context():
        assert not Snapshot.query.count() and Evidence.query.count() == 3
    send(s, "notice", enabled=False, version="notice-1")
    assert s.post(base + "events", json=dict(kind="返回", nonce="z")).status_code == 403


def test_loop(clients, app):
    t, s = clients
    prepare(t, s)
    admin = account(app, "admin", ["admin"])[0]
    stranger = account(app, "another", ["teacher"])[0]
    assert stranger.get(base + "stats/1").status_code == 403
    assert t.get(base + "stats/1").json["suppressed"]
    assert s.get(base + "rules").status_code == 403
    assert s.get(base + "stats/1").status_code == 403
    assert s.post(base + "replay", json={}).status_code == 403
    question(t, "研究专用", "研究")
    question(t, "禁用", "禁止")
    question(t, "基础练习", "x+x")
    question(t, "无提示独立练习", "2乘x")
    question(t, "迁移练习", "情境")
    assert len(s.get("/api/questions").json["items"]) == 1

    def task(n):
        r = send(s, "recommend", entry=1, nonce=str(n))
        assert send(s, "recommend", entry=1, nonce=str(n))["id"] == r["id"]
        url = "recommend/" + str(r["id"])
        assert t.get(base + url).status_code == 404
        for action in ["seen", "later", "accepted", "started"]:
            r = send(s, url, action=action)
        return url, r

    url, r = task(1)
    assert r["content"] == "x+x"
    send(s, url, action="try", answer="x")
    assert send(s, url, action="hint")["result"]["h"] == 5
    a = send(s, url, action="done", answer="2*x", reason="合并")
    assert (
        send(s, url, action="done", answer="2*x", reason="合并")["after_id"]
        == a["after_id"]
    )
    assert s.get(base + "profile/1").json["items"][0]["state"] == "S2"
    assert t.get(base + "profile/1").status_code == 404
    url, r = task(2)
    assert r["kind"] == "无提示独立练习"
    assert s.post(base + url, json=dict(action="hint")).status_code == 403
    send(s, url, action="done", answer="x+x", reason="乘法")
    url, r = task(3)
    assert r["kind"] == "迁移练习"
    send(s, url, action="done", answer="x", reason="尝试")
    latest = s.get(base + "profile/1").json["items"][0]
    assert latest["data"]["conflict"] and latest["data"]["transfer"] is False
    initial = admin.get(base + "rules").json["active"]
    assert (
        admin.post(base + "rules", json=dict(params={}, base=initial)).status_code
        == 400
    )
    version = send(
        admin,
        "rules",
        params=dict(P, strong=4),
        base=initial,
        reason="测试",
        stage="pilot",
    )["items"][0]["id"]
    with app.app_context():
        count = LearningEvent.query.count()
    comparison = send(admin, "replay", snapshot=a["after_id"], policy=version)
    assert comparison["after"] == "S2"
    with app.app_context():
        assert (
            LearningEvent.query.count() == count
            and len(db.session.get(Snapshot, comparison["id"]).data["events"]) == 1
        )
    assert s.get(base + "profile/1").json["items"][0]["id"] == latest["id"]
    r = send(s, "recommend", entry=1, nonce="new")
    assert not r["exercise"] and "暂无" in r["reason"]
    assert (
        send(s, "recommend/" + str(r["id"]), action="rejected")["state"] == "rejected"
    )


def test_isolation_and_withdrawal(clients, app):
    t, s = clients
    prepare(t, s)
    q = question(t, "基础练习", "合并")
    r = send(s, "recommend", entry=1, nonce="x")
    url = "recommend/" + str(r["id"])
    send(s, url, action="seen")
    send(s, url, action="accepted")
    send(s, url, action="started")
    assert send(s, url, action="hint")["result"]["hint"]
    assert (
        t.patch("/api/questions/" + str(q), json={"active": False}).status_code == 200
    )
    withdrawn = s.get(base + url).json
    assert (
        not withdrawn["valid"]
        and not withdrawn["content"]
        and not withdrawn["result"].get("hint")
    )
    assert s.post(base + url, json=dict(action="done", answer="x")).status_code == 409
    assert s.get(base + "profile/2").status_code == 404
    assert t.get(base + "profile/1").status_code == 404
    assert (
        s.post(
            base + "events", json=dict(task=r["id"], kind="开始作答", nonce="evil")
        ).status_code
        == 400
    )
    assert s.post(base + "review/1", json={}).status_code == 403


def test_distinct_points_and_cutoff(clients, app):
    t, s = clients
    prepare(t, s)
    post(
        t,
        "entry",
        fragment=2,
        data=dict(名称="second", 内容="example", 类型="数学定义", 来源类型="原文提取"),
    )
    from app.services.profile import project, policy

    with app.app_context():
        for k, status in [(1, "一致"), (2, "不一致")]:
            args = dict(owner=2, entry_id=k, course_id=1, dataset="test")
            e = LearningEvent(
                **args, nonce=str(k), kind="系统判断", mode="测试", status=status
            )
            db.session.add(e)
            db.session.flush()
            db.session.add(
                Evidence(
                    **args,
                    event_id=e.id,
                    data=dict(
                        date=now().date().isoformat(),
                        status=status,
                        help=0,
                        independent=True,
                        reason=True,
                        family=str(k),
                    ),
                )
            )
            db.session.flush()
        first = project(2, "test", 1, 1, policy())
        second = project(2, "test", 1, 2, policy())
        assert (
            first.state == "S3"
            and second.state == "S0"
            and not set(first.data["events"]) & set(second.data["events"])
        )
        assert not project(2, "live", 1, 1, policy()).data["events"]
        assert not project(
            2, "test", 1, 1, policy(), now() - timedelta(days=1), 1
        ).data["events"]
