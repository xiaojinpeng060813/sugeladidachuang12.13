from collections import Counter
from datetime import datetime, timedelta, timezone
from flask import request, g, abort
from . import api
from .auth import body, commit, listing, require, string
from .library import number
from .kb import scope
from .entries import entries
from .graph import graph
from ..models import db, now, Chapter, Question, Conversation
from ..models.knowledge import Entry
from ..models.learning import (
    Notice,
    Approval,
    Policy,
    LearningEvent as Event,
    Evidence,
    Snapshot,
    Recommendation as Rec,
)
from ..services.profile import enabled, insert, dataset, emit, policy, project, latest
from ..services.recommend import (
    PURPOSES,
    fingerprint,
    eligible,
    recommend,
    change,
    approved,
)
from ..services.math_check import verify


def mine(cls):
    return cls.query.filter_by(owner=g.user.id, dataset=dataset())


def date(value):
    try:
        return (
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            .astimezone(timezone.utc)
            .replace(tzinfo=None)
            if isinstance(value, str) and value.endswith("Z")
            else abort(400)
        )
    except (ValueError, OverflowError):
        abort(400)


def allow():
    if not enabled():
        abort(403)


@api.route("/learning/notice", methods=["GET", "POST"])
def notice():
    if request.method == "POST":
        d = body("enabled", "version")
        if type(d.get("enabled")) != bool or d.get("version") != "notice-1":
            abort(400)
        insert(Notice(owner=g.user.id, **d))
        commit()
    return dict(enabled=enabled(), dataset=dataset(), version="notice-1")


def show_event(e):
    x = Evidence.query.filter_by(event_id=e.id).first()
    return dict(
        **e.view(
            "kind",
            "dataset",
            "mode",
            "conversation_id",
            "turn_id",
            "task_id",
            "entry_id",
            "attempt",
            "status",
            "h",
            "d",
        ),
        submission=(
            {k: e.meta[k] for k in ["answer", "steps", "reason"] if k in e.meta}
            if e.task_id
            else None
        ),
        evidence=x.data if x else None,
    )


@api.route("/learning/events", methods=["GET", "POST"])
def events():
    if request.method == "GET":
        until = date(request.args["until"]) if "until" in request.args else now()
        if until.year < 2:
            abort(400)
        since = (
            date(request.args["since"])
            if "since" in request.args
            else until - timedelta(days=90)
        )
        if not timedelta(0) < until - since <= timedelta(days=366):
            abort(400)
        q = Event.query.filter_by(owner=g.user.id).filter(
            Event.created.between(since, until),
            ~Event.dataset.in_(["research", "synthetic"]),
        )
        if "dataset" in request.args:
            q = q.filter_by(dataset=request.args["dataset"])
        return listing(q.order_by(Event.id.desc()), show_event)
    allow()
    d = body("kind", "nonce", "task", "session", "page")
    kind = d.get("kind")
    if kind not in [
        "进入页面",
        "离开",
        "返回",
        "查看依据",
        "开始作答",
        "查看知识",
        "探索提问",
    ]:
        abort(400)
    key = "ui:" + string(d.get("nonce"), 80)
    task = d.get("task")
    session = d.get("session")
    if task and session:
        abort(400)
    args = {}
    if task is not None:
        if kind not in ["离开", "返回", "进入页面"]:
            abort(400)
        r = mine(Rec).filter_by(id=number(task), state="started").first_or_404()
        args = dict(
            task_id=r.id, course_id=r.course_id, entry_id=r.entry_id, mode=r.kind
        )
    elif session is not None:
        c = Conversation.query.filter_by(
            id=number(session), account_id=g.user.id
        ).first_or_404()
        args = dict(
            conversation_id=c.id,
            course_id=c.course_id,
            dataset="mock" if c.mode == "mock" else dataset(),
        )
    page = string(d.get("page", ""), 32, True)
    if page not in [
        "",
        "/chat",
        "/profile",
        "/records",
        "/recommend",
        "/practice",
        "/courses",
        "/graph",
        "/chapters",
    ]:
        abort(400)
    old = Event.query.filter_by(owner=g.user.id, nonce=key).first()
    if old:
        if (old.kind, old.task_id, old.conversation_id, old.meta["page"]) != (
            kind,
            task,
            session,
            page,
        ):
            abort(409)
        return dict(id=old.id)
    e = emit(kind, key, meta=dict(page=page, version=1), **args)
    commit()
    return dict(id=e.id), 201


def snap(s):
    return dict(
        **s.view(
            "entry_id", "state", "policy_id", "data", "previous", "replay", "dataset"
        ),
        cutoff=s.cutoff.isoformat() + "Z",
    )


@api.get("/learning/profile/<int:k>")
def timeline(k):
    q = mine(Snapshot).filter_by(entry_id=k, replay=False)
    row = q.order_by(Snapshot.id.desc()).first_or_404()
    return dict(
        **listing(q.order_by(Snapshot.id.desc()), snap),
        events=[
            show_event(e)
            for e in Event.query.filter_by(
                owner=g.user.id, entry_id=k, dataset=dataset()
            )
            .filter(Event.id.in_(row.data["events"]))
            .order_by(Event.id.desc())
            .limit(50)
        ],
    )


@api.get("/learning/course/<int:cid>")
def overview(cid):
    scope(cid, False)
    items = entries(cid)
    points = []
    for k, item in items.items():
        s = latest(g.user.id, dataset(), k)
        points.append(
            dict(id=k, name=item["data"]["名称"], snapshot=snap(s) if s else None)
        )
    return dict(points=points)


@api.route("/learning/recommend", methods=["GET", "POST"])
def recommendations():
    if request.method == "GET":
        return listing(mine(Rec).order_by(Rec.id.desc()), show_rec)
    allow()
    d = body("entry", "nonce")
    k = number(d.get("entry"))
    cid = db.get_or_404(Entry, k).course_id
    scope(cid, False)
    items = entries(cid)
    if k not in items:
        abort(404)
    r = recommend(cid, k, items, graph(cid, items), string(d.get("nonce"), 80))
    commit()
    return show_rec(r)


def show_rec(r):
    from ..models import Course

    items = entries(r.course_id) if db.session.get(Course, r.course_id).active else {}
    item = items.get(r.entry_id)
    q = (
        eligible(db.session.get(Approval, r.approval_id), items, r.course_id)
        if r.approval_id
        else None
    )
    valid = bool(
        item and item["version"] == r.basis["version"] and (not r.approval_id or q)
    )
    return dict(
        **r.view(
            "entry_id",
            "kind",
            "state",
            "reason",
            "basis",
            "snapshot_id",
            "policy_id",
            "after_id",
            "dataset",
        ),
        result={
            k: v
            for k, v in r.result.items()
            if k != "hint" or (valid and r.state == "started")
        },
        due=r.due.isoformat() + "Z" if r.due else None,
        valid=valid,
        name=item["data"]["名称"] if valid else "内容已失效",
        content=(
            (q.name if q else item["data"]["内容"])
            if valid and r.state == "started"
            else None
        ),
        exercise=bool(r.approval_id),
    )


@api.route("/learning/recommend/<int:key>", methods=["GET", "POST"])
def feedback(key):
    r = mine(Rec).filter_by(id=key).first_or_404()
    if request.method == "POST":
        allow()
        d = body("action", "answer", "reason", "steps")
        if d.get("action") not in ("rejected", "abandoned"):
            scope(r.course_id, False)
        change(r, d, entries(r.course_id))
        commit()
    return show_rec(r)


@api.route("/learning/review/<int:qid>", methods=["GET", "POST"])
def review_question(qid):
    q = db.get_or_404(Question, qid)
    cid = db.session.get(Chapter, q.chapter_id).course_id
    scope(cid)
    items = entries(cid)
    if request.method == "POST":
        d = body("entry", "purpose", "family")
        k = number(d.get("entry"))
        purpose = d.get("purpose")
        if (
            purpose not in ("研究专用", "禁用")
            and Approval.query.filter_by(question_id=qid, purpose="研究专用").first()
        ):
            abort(409)
        if k not in items or purpose not in PURPOSES:
            abort(400)
        if purpose not in ("禁用", "研究专用") and (
            not q.active
            or not q.answer
            or verify(dict(op="equal", expr=q.answer, answer=q.answer))
            != "verified_correct"
        ):
            abort(422)
        insert(
            Approval(
                actor=g.user.id,
                question_id=q.id,
                entry_id=k,
                purpose=purpose,
                fingerprint=fingerprint(q),
                version=items[k]["version"],
                family=string(d.get("family"), 80),
            )
        )
        commit()
    a = approved(qid)
    return dict(
        points=[dict(id=k, name=i["data"]["名称"]) for k, i in items.items()],
        purposes=PURPOSES,
        approval=a.view("entry_id", "purpose", "family") if a else None,
        valid=bool(eligible(a, items, cid)),
    )


@api.route("/learning/rules", methods=["GET", "POST"])
def rules():
    require("admin")
    if request.method == "POST":
        d = body("params", "reason", "stage", "base")
        limits = dict(
            stable=(2, 30),
            days=(2, 30),
            errors=(2, 10),
            strong=(2, 5),
            gap=(1, 365),
            idle=(30, 7200),
            stale=(1, 365),
        )
        p = d.get("params")
        if (
            type(p) != dict
            or p.keys() != limits.keys()
            or any(
                type(p[k]) != int or not a <= p[k] <= b for k, (a, b) in limits.items()
            )
            or p["days"] > p["stable"]
            or d.get("stage") not in ["product", "theory", "pilot"]
        ):
            abort(400)
        if policy().locked or number(d.get("base")) != policy().id:
            abort(409)
        insert(
            Policy(
                actor=g.user.id,
                params=p,
                reason=string(d.get("reason"), 300),
                stage=d["stage"],
            )
        )
        commit()
    return dict(
        active=policy().id,
        **listing(
            Policy.query.order_by(Policy.id.desc()),
            lambda x: x.view("params", "reason", "stage", "locked"),
        ),
    )


@api.post("/learning/replay")
def replay():
    require("admin")
    d = body("snapshot", "policy")
    old = db.get_or_404(Snapshot, number(d.get("snapshot")))
    if old.dataset.startswith("study:"):
        abort(403)
    rule = db.get_or_404(Policy, number(d.get("policy")))
    if (
        Snapshot.query.filter_by(actor=g.user.id, replay=True)
        .filter(Snapshot.created > now() - timedelta(minutes=1))
        .count()
        >= 10
    ):
        abort(429)
    new = project(
        old.owner, old.dataset, old.course_id, old.entry_id, rule, old.cutoff, g.user.id
    )
    commit()
    return dict(
        before=old.state,
        after=new.state,
        id=new.id,
        policy=rule.id,
        cutoff=new.cutoff.isoformat() + "Z",
    )


@api.get("/learning/stats/<int:cid>")
def stats(cid):
    scope(cid)
    q = Snapshot.query.filter_by(course_id=cid, replay=False, dataset="live")
    rows = {(s.owner, s.entry_id): s for s in q.order_by(Snapshot.id)}
    members = {u for u, k in rows}

    def counts(seq):
        people = {}
        totals = Counter()
        for key, owner in seq:
            people.setdefault(key, set()).add(owner)
            totals[key] += 1
        return {k: v for k, v in totals.items() if len(people[k]) >= 5}

    result = dict(suppressed=len(members) < 5, version=policy().id)
    if len(members) >= 5:
        ev = Event.query.filter_by(course_id=cid, dataset="live")
        result.update(
            states=counts(
                (f"知识 #{s.entry_id} · {s.state}", s.owner) for s in rows.values()
            ),
            hints=counts(
                ("H" + str(e.h), e.owner)
                for e in ev.filter(Event.kind.in_(["提供提示", "查看完整解析"]))
            ),
            outcomes=counts(
                (r.state, r.owner)
                for r in Rec.query.filter_by(course_id=cid, dataset="live")
            ),
            performance=counts(
                (r.result["status"], r.owner)
                for r in Rec.query.filter_by(
                    course_id=cid, dataset="live", state="done"
                )
                if "status" in r.result
            ),
            issues=counts(
                (i, s.owner) for s in rows.values() for i in s.data["issues"]
            ),
            quality=counts(
                (e.status or "无判断", e.owner) for e in ev.filter_by(kind="系统判断")
            ),
        )
    if "admin" in g.user.roles:
        result["snapshots"] = [
            s.view("state", "policy_id")
            for s in Snapshot.query.filter_by(
                course_id=cid, replay=False, dataset=dataset()
            )
            .order_by(Snapshot.id.desc())
            .limit(30)
        ]
    return result
