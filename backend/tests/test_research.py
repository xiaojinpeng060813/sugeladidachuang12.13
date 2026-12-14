"""Synthetic participants in a temporary migrated database only."""

from test_business import account, app
from test_kb import clients
from test_learning import prepare, question
from app.api.research import draw, stratum, STAGES
from app.models import db, now
from app.models.research import Sitting, Subject, StudyTrace, StudyLog, Extract
from app.models.learning import LearningEvent
from datetime import timedelta
from werkzeug.exceptions import UnprocessableEntity
import pytest, io, json, zipfile, hashlib

url = "/api/studies"
one = url + "/1"
my = "/api/my-studies/1"


def call(client, path, status=200, **data):
    response = client.post(path, json=data)
    assert response.status_code == status, (
        path,
        data.get("action"),
        response.status_code,
        response.data[:120],
    )
    return response.json


def act(r, action, status=200, **kw):
    return call(
        r,
        one + "/manage",
        status,
        action=action,
        version=kw.pop("version", 1),
        reason="合成测试",
        **kw
    )


def task(s, action, stage="前测", status=200, **kw):
    return call(s, my, status, action=action, version=1, stage=stage, **kw)


@pytest.fixture
def draft(app, clients):
    t, s = clients
    r = account(app, "research", ["researcher"])[0]
    prepare(t, s)
    q = question(t, "研究专用", "求导 y=x^2")
    assert s.get("/api/questions/1").status_code == 404
    start = (now() - timedelta(days=1)).isoformat() + "Z"
    end = (now() + timedelta(days=3)).isoformat() + "Z"
    c = dict(
        name="合成项目",
        goal="测流程",
        description="合成",
        consent="请核对",
        retention="隔离销毁",
        form="v1",
        method="分层",
        missing="单列",
        cuts=[50],
        design="相同",
        start=start,
        end=end,
        arms=[dict(name="A", h=2, knowledge=True, adaptive=True)],
        stages={k: dict(ids=[q], minutes=10, start=start, end=end) for k in STAGES},
    )
    call(r, url, 201, course=1, config=c)
    return r, s, c


@pytest.fixture
def live(draft):
    r, s, c = draft
    for a in ["锁定", "待审核", "已批准待启动", "招募中"]:
        act(r, a)
    act(r, "纳入", users=["student", "student"])
    task(s, "开始", status=403)
    task(s, "已同意")
    act(r, "进行中")
    return r, s


def test_lock(draft, app):
    r, s, c = draft
    call(s, url, 403)
    call(r, url, 403, dataset="research", course=1, config=c)
    assert account(app, "other", ["researcher"])[0].get(one).status_code == 403
    act(r, "进行中", 409)
    act(r, "锁定")
    act(r, "编辑", 409, config=c)
    act(r, "新版本", config={**c, "name": "修改"})
    detail = r.get(one).json
    assert [v["config"]["name"] for v in detail["versions"]] == ["修改", "合成项目"]
    assert not detail["locked"]
    act(r, "锁定", 409)
    act(r, "锁定", version=2)


def test_draw():
    assert draw({"a": ["a", "b", "c"]}, ["X", "Y"], "abc") == draw(
        {"a": ["b", "a", "c"]}, ["X", "Y"], "abc"
    )
    assert stratum(["timeout"], [50], "单列") == "缺失"
    with pytest.raises(UnprocessableEntity):
        stratum([], [], "阻止")
    assert stratum(["verified_correct"], [50], "阻止") == 1


def test_sequence(live, app):
    r, s = live
    task(s, "开始", "后测", 409)
    task(account(app, "outsider")[0], "开始", status=404)
    for k in STAGES:
        if k == "干预":
            act(r, "分组")
            act(r, "分组", 409)
            detail = r.get(one).json
            assert len(detail["subjects"]) == 1 and "username" not in str(detail)
            assert any(a["detail"].get("warning") for a in detail["audit"])
        assert "2*x" not in str(task(s, "开始", k))
        task(s, "暂停", k, answers={"1": "x"})
        assert s.get("/api/questions").status_code == 403
        assert task(s, "开始", k)["answers"] == {"1": "x"}
        assert s.get("/api/learning/events").status_code == 403
        for path in [
            "/api/sessions/1/messages",
            "/api/learning/recommend",
            "/api/kb/1/search",
        ]:
            call(s, path, 403)
        task(s, "解析", k, 403, question=1)
        task(s, "提示", k, 200 if k == "干预" else 403, question=1)
        task(s, "知识", k, 200 if k == "干预" else 403, question=1)
        for _ in range(2):
            result = task(s, "提交", k, answers={"1": "2*x"})
    assert result["status"] == "已完成"
    assert not s.get("/api/learning/events?dataset=synthetic").json["items"]
    for table, fields in [
        ("profiles", ["snapshot", "status"]),
        ("recommendations", ["after", "rank"]),
    ]:
        rows = call(
            r,
            one + "/extract",
            table=table,
            fields=fields,
            format="json",
            synthetic=True,
        )["rows"]
        assert rows and rows[0][fields[0]]
    with app.app_context():
        assert Sitting.query.count() == 4
        assert Sitting.query.filter_by(stage="延迟测试").one().gap >= 0
        assert (
            LearningEvent.query.filter_by(
                dataset="synthetic", kind="核验", status="verified_correct"
            ).count()
            == 4
        )


def test_timeout(live, app):
    r, s = live
    task(s, "开始")
    with app.app_context():
        Sitting.query.one().deadline = now()
        db.session.commit()
    task(s, "提交", status=410, answers={"1": "x"})
    assert s.get("/api/my-studies").json["items"][0]["status"] == "超时"
    act(r, "暂停")
    code = r.get(one).json["subjects"][0]["code"]
    act(r, "记录缺席", code=code)
    assert not r.get(one).json["subjects"][0]["included"]
    task(s, "撤回")
    task(s, "开始", status=403)


def test_export(live, app, monkeypatch):
    r, s = live
    task(s, "开始")
    task(s, "提交", answers={"1": "privateText"})
    path = one + "/extract"
    d = dict(
        table="events",
        fields=["code", "stage", "kind", "status"],
        format="json",
        purpose="合成测试",
    )
    call(r, path, 403, **d)
    d["synthetic"] = True
    call(s, path, 403, **d)
    call(r, path, 400, **{**d, "fields": ["owner"]})
    preview = call(r, path, **d)
    assert len(preview["rows"]) == 3
    for fmt in ("json", "csv"):
        d["format"] = fmt
        job = call(r, path, preview=False, **d)
        link = one + "/file/" + str(job["id"])
        assert s.get(link).status_code == 403
        b = r.get(link).data
        assert hashlib.sha256(b).hexdigest() == job["digest"]
        z = zipfile.ZipFile(io.BytesIO(b))
        raw = z.read("data." + fmt).decode()
        assert (
            all(x not in raw for x in ["student", "owner", "privateText", "username"])
            and "synthetic" in raw
        )
        assert set(json.loads(z.read("manifest.json"))["dictionary"]) == set(
            d["fields"] + ["dataset", "version", "time"]
        )
    with app.app_context():
        assert StudyLog.query.filter_by(action="下载").count() == 2
        db.session.get(Extract, 1).expires = now()
        db.session.commit()
    assert r.get(one + "/file/1").status_code == 410
    from app.api import extracts

    monkeypatch.setattr(extracts, "archive", lambda x: 1 / 0)
    assert call(r, path, 500, preview=False, **d)["state"] == "失败"
    assert r.get(one + "/file/3").status_code == 410
    task(s, "撤回")
    assert not call(r, path, **d)["rows"] and r.get(link).status_code == 410


def test_checks(live, app):
    r, s = live
    task(s, "开始")
    task(s, "提示", status=403, question=1)
    task(s, "提交", answers={"1": "x"})
    with app.app_context():
        a = Sitting.query.one()
        a.finished = a.created - timedelta(seconds=1)
        sub = Subject.query.one()
        sub.agreed = None
        sub.arm = "other"
        sub.version = 999
        LearningEvent.query.filter_by(kind="核验").one().dataset = "mock"
        db.session.commit()
    assert call(r, one + "/quality")["count"] >= 7
    issues = r.get(one).json["issues"]
    assert {
        "时间顺序异常",
        "配置版本异常",
        "缺少有效同意",
        "事件数据集混入",
        "跨测评重复题目",
        "组别不一致",
        "缺失或未完成",
        "已拦截帮助请求",
    } <= {x["issue"] for x in issues}
    call(r, one + "/quality", issue=issues[0]["id"], note="核查")
    assert r.get(one).json["issues"][0]["note"] == "核查"


@pytest.mark.parametrize("method", ["人工", "导入", "随机"])
def test_assign(draft, method):
    r, s, c = draft
    c["method"] = method
    c["arms"][0]["adaptive"] = False
    del c["stages"]["前测"]
    c["arms"].append(dict(name="B", h=0))
    act(r, "编辑", config=c)
    for a in ["锁定", "待审核", "已批准待启动", "招募中"]:
        act(r, a, version=2)
    act(r, "纳入", users=["student"], version=2)
    call(s, my, action="已同意", version=2)
    act(r, "进行中", version=2)
    code = r.get(one).json["subjects"][0]["code"]
    act(r, "分组", assign={code: "A"}, version=2)
    act(r, "暂停", version=2)
    act(r, "调整", code=code, arm="B", version=2)
    assert any(
        x["action"] == "调整" and x["detail"]["after"] == "B"
        for x in r.get(one).json["audit"]
    )


def test_delay_and_closure(draft):
    r, s, c = draft
    act(r, "编辑", config={**c, "delayHours": 24})
    for a in ["锁定", "待审核", "已批准待启动", "招募中"]:
        act(r, a, version=2)
    act(r, "纳入", users=["student"], version=2)
    call(s, my, action="已同意", version=2)
    act(r, "进行中", version=2)
    for k in STAGES[:-1]:
        if k == "干预":
            act(r, "分组", version=2)
        call(s, my, action="开始", stage=k, version=2)
        call(s, my, action="提交", stage=k, version=2, answers={"1": "x"})
    assert s.get("/api/my-studies").json["items"][0]["status"] == "尚未开放"
    call(s, my, 410, action="开始", stage="延迟测试", version=2)
    for a in ["已完成", "已关闭", "已归档"]:
        act(r, a, version=2)
    call(s, my, 403, action="开始", stage="延迟测试", version=2)


def test_paging(live, app):
    from app.models.research import Finding

    r, s = live
    with app.app_context():
        run = StudyLog.query.first().id
        db.session.add_all(
            [
                Finding(study_id=1, run=run, rule="qc1", ref="synthetic", issue="合成")
                for _ in range(501)
            ]
        )
        db.session.commit()
    d = dict(table="quality", format="json", fields=["issue"], synthetic=True)
    assert call(r, one + "/extract", **d)["more"]
    assert len(call(r, one + "/extract", page=2, **d)["rows"]) == 1
    assert not call(r, one + "/extract", end="2001-01-01T00:00:00Z", **d)["rows"]


def test_version_invalid(live, clients):
    r, s = live
    t, _ = clients
    assert t.patch("/api/questions/1", json={"name": "改题"}).status_code == 200
    task(s, "开始", status=409)
    call(r, one + "/quality")
    assert "题目版本失效" in [x["issue"] for x in r.get(one).json["issues"]]


def test_decline(draft):
    r, s, c = draft
    for a in ["锁定", "待审核", "已批准待启动", "招募中"]:
        act(r, a)
    act(r, "纳入", users=["student"])
    task(s, "未同意")
    task(s, "已同意", status=409)
    act(r, "进行中", 409)
    assert not r.get(one).json["subjects"][0]["included"]
