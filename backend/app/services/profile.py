"""Append-only evidence and as-of profile projections."""

from datetime import timedelta
import os
from flask import current_app, g, abort
from ..models import db, now
from ..models.learning import Notice, Policy, LearningEvent as Event, Evidence, Snapshot


def insert(row):
    db.session.add(row)
    db.session.flush()
    return row


def enabled():
    n = Notice.query.filter_by(owner=g.user.id).order_by(Notice.id.desc()).first()
    return bool(n and n.enabled and n.version == "notice-1")


def dataset():
    if current_app.testing:
        return "test"
    if g.user.username.startswith("demo_"):
        return "demo"
    if os.getenv("LEARNING_COHORT") == "pilot":
        return "pilot"
    return "live" if os.getenv("APP_ENV") == "production" else "development"


def policy():
    return Policy.query.filter_by(stage="product").order_by(
        Policy.id.desc()
    ).first() or abort(503)


def emit(kind, key, **kw):
    return insert(
        Event(
            owner=g.user.id,
            dataset=kw.pop("dataset", dataset()),
            kind=kind,
            nonce=key,
            mode=kw.pop("mode", "自由学习"),
            **kw
        )
    )


def timing(events, idle):
    start = None
    away = None
    lost = wait = 0
    for e in events:
        if e.kind == "开始作答" and start is None:
            start = e.created
        if start is None:
            continue
        if e.kind == "离开":
            if away is not None:
                return None
            away = e.created
        if e.kind == "返回":
            if away is None:
                return None
            lost += (e.created - away).total_seconds()
            away = None
        wait += e.meta.get("wait_ms", 0) / 1000
    if not start or away is not None:
        return None
    elapsed = (events[-1].created - start).total_seconds()
    active = elapsed - lost - wait
    if not 0 <= active <= idle:
        return None
    return dict(elapsed=elapsed, active=round(active, 2), away=lost, wait=wait)


def classify(rows, p, at):
    # Rows are time-ordered observations. Only reviewed, distinct first attempts qualify.
    valid = [
        r for r in rows if r["status"] in ("一致", "不一致") and not r.get("review")
    ]
    wins = {}
    failures = 0
    assisted = 0
    conflict = False
    transfer = None
    for idx, r in enumerate(valid):
        ok = r["status"] == "一致"
        if r.get("transfer"):
            transfer = ok
        if not ok:
            conflict = bool(
                wins or assisted or any(x["status"] == "一致" for x in valid[:idx])
            )
            wins.clear()
            failures += 1
        elif r.get("independent") and r.get("reason") and not r["help"]:
            wins[r["family"]] = r["date"]
            failures = 0
            if len(wins) >= p["stable"]:
                conflict = False
        elif r["help"] >= p["strong"]:
            assisted += 1
            failures = 0
        else:
            failures = 0
    state = "S0"
    if valid and valid[-1]["status"] == "不一致":
        if failures >= p["errors"] or valid[-1].get("rounds", 0) >= p["errors"]:
            state = "S1"
    elif valid and valid[-1]["help"] >= p["strong"]:
        state = "S2"
    elif valid and wins:
        state = (
            "S4"
            if len(wins) >= p["stable"] and len(set(wins.values())) >= p["days"]
            else "S3"
        )

    if transfer is False and state == "S4":
        conflict = True
    if conflict and state in ("S3", "S4"):
        state = "S0"
    stale = bool(
        valid
        and valid[-1]["date"] < (at - timedelta(days=p["stale"])).date().isoformat()
    )
    if stale and state == "S4":
        state = "S3"
    explanation = {
        "S0": "还需要更多独立作答证据",
        "S1": "近期有多次不一致，建议回顾关键步骤",
        "S2": "曾在提示辅助下完成，建议独立验证",
        "S3": "已有初步独立作答证据",
        "S4": "不同日期和题组有多次独立表现",
    }[state]
    return dict(
        state=state,
        explanation=explanation,
        conflict=conflict,
        stale=stale,
        independent=len(wins),
        assisted=assisted,
        transfer=transfer,
        review=any(r.get("review") for r in rows),
        peak=max([r["help"] for r in rows] + [0]),
        issues=sorted(set(i for r in rows for i in r.get("issues", []))),
    )


def latest(uid, ds, k):
    return (
        Snapshot.query.filter_by(owner=uid, dataset=ds, entry_id=k, replay=False)
        .order_by(Snapshot.id.desc())
        .first()
    )


def project(uid, ds, cid, k, rule, cutoff=None, actor=None):
    at = cutoff or now()
    items = (
        Evidence.query.join(Event)
        .filter(
            Evidence.owner == uid,
            Evidence.dataset == ds,
            Evidence.entry_id == k,
            Evidence.created <= at,
            Event.created <= at,
        )
        .order_by(Event.created, Event.id)
        .all()
    )
    rows = [i.data for i in items]
    data = classify(rows, rule.params, at)
    # Rebuild duration estimates from the original event stream for each policy.
    durations = {}
    for item in items:
        event = db.session.get(Event, item.event_id)
        if event.task_id and item.data.get("submission"):
            series = (
                Event.query.filter_by(owner=uid, task_id=event.task_id, dataset=ds)
                .filter(Event.id <= item.data["submission"], Event.created <= at)
                .order_by(Event.id)
                .all()
            )
            durations[str(event.id)] = timing(series, rule.params["idle"])
    data["durations"] = durations
    data["requests"] = sum(bool(r.get("requested")) for r in rows)
    data["corrections"] = sum(bool(r.get("correction")) for r in rows)
    data["full_examples"] = sum(r["help"] == 5 for r in rows)
    data["open_followups"] = sum(bool(r.get("difficulty")) for r in rows)
    data["sufficient"] = data["state"] != "S0" and not data["conflict"]
    data["timeVersion"] = "active-1"
    old = (
        Snapshot.query.filter_by(owner=uid, dataset=ds, entry_id=k, replay=False)
        .filter(Snapshot.cutoff <= at)
        .order_by(Snapshot.id.desc())
        .first()
    )
    data.update(
        events=[i.event_id for i in items],
        evidence=[i.id for i in items],
        start=rows[0]["date"] if rows else None,
        end=rows[-1]["date"] if rows else None,
        before=old.state if old else None,
        version="profile-1",
    )
    return insert(
        Snapshot(
            owner=uid,
            dataset=ds,
            course_id=cid,
            entry_id=k,
            policy_id=rule.id,
            previous=old.id if old else None,
            cutoff=at,
            actor=actor,
            replay=cutoff is not None,
            state=data["state"],
            data=data,
        )
    )


def record(e, **fields):
    data = dict(
        date=e.created.date().isoformat(),
        status=e.status or "未知",
        source="规则",
        reason=False,
        help=0,
        reasonQuality="未评估",
        stepQuality="未评估",
        attribution="不确定",
    )
    data.update(fields)
    insert(
        Evidence(
            owner=e.owner,
            dataset=e.dataset,
            course_id=e.course_id,
            entry_id=e.entry_id,
            event_id=e.id,
            data=data,
        )
    )
    if e.entry_id and e.dataset != "mock":
        return project(e.owner, e.dataset, e.course_id, e.entry_id, policy())


def chat_event(c, kind, key, **kwargs):
    return emit(
        kind,
        "chat:" + str(c.id) + ":" + key,
        conversation_id=c.id,
        course_id=c.course_id,
        dataset="mock" if c.mode == "mock" else dataset(),
        mode="无提示" if c.restricted else "苏格拉底",
        **kwargs
    )


def submitted(c, t, previous):
    if not enabled():
        return
    d = t.submission
    db.session.flush()

    def add(kind):
        return chat_event(
            c,
            kind,
            str(t.id) + kind,
            turn_id=t.id,
            attempt=n,
            meta=dict(message=t.student_id, version=1),
        )

    n = 1 + sum(bool(x.submission.get("answer")) for x in previous)
    add(
        {
            "pause": "暂停",
            "end": "会话结束",
            "resume": "恢复",
            "hint": "请求提示",
            "verify": "核验性提问",
            "difficulty": "标记困难",
            "correct": "提交修正",
        }.get(t.action, "回答追问" if previous else "主动提问")
    )
    if (
        t.action == "answer"
        and d.get("content")
        and previous
        and d["content"].endswith(("？", "?"))
    ):
        add("学生提问（未分类）")
    if d.get("answer"):
        add("首次提交" if n == 1 else "再次提交")
    if d.get("steps"):
        add(
            "修改步骤"
            if any(x.submission.get("steps") for x in previous)
            else "提交步骤"
        )


def replied(c, t, call, previous):
    if not enabled() or not Event.query.filter_by(turn_id=t.id).first():
        return
    r = t.result
    d = t.submission

    def add(kind):
        return chat_event(
            c,
            kind,
            str(t.id) + kind,
            turn_id=t.id,
            entry_id=r.get("knowledge"),
            h=r.get("h"),
            d=r.get("d"),
            status=status,
            meta=dict(
                strategy=r.get("strategy"),
                message=t.assistant_id,
                model=call.model,
                version=call.version,
                wait_ms=call.latency_ms if kind == "系统判断" else 0,
            ),
        )

    status = {"verified_correct": "一致", "inconsistency_found": "不一致"}.get(
        r.get("math"), "未知"
    )
    e = add("系统判断")
    if not t.assistant_id:
        return
    if r["d"]:
        add("系统追问")
    if r["h"]:
        add("提供提示")
    if r["h"] == 5:
        add("展示完整解析")
    peak = r["prior_help"]
    if t.action == "correct":
        add("修正作答")
    # A free-form expression check does not grade the whole task.
    record(
        e,
        source="数学工具" if r["check"] else "未评估",
        help=peak,
        reason=bool(d["reason"]),
        steps=bool(d["steps"]),
        issues=[x["category"] for x in r["issues"]],
        issueSource="模型" if c.mode == "real" else "模拟规则",
        review=True,
        correction=(
            (
                "完整示范后"
                if peak == 5
                else (
                    "强提示后"
                    if peak >= 3
                    else (
                        "方向提示后"
                        if peak == 2
                        else "开放追问后" if peak else "无提示修正"
                    )
                )
            )
            if t.action == "correct"
            else None
        ),
        wait_ms=call.latency_ms,
        requested=r["requested"],
        difficulty=r["d"],
        math=r["math"],
    )
