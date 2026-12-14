"""Participant workflow. Only expose stems inside a timed sitting."""

from datetime import timedelta
import secrets
from flask import g, request, abort
from . import api
from .auth import body, commit, string
from .research import (
    study,
    protocol,
    log,
    iso,
    date,
    check_set,
    window,
    STAGES,
    progress,
    entries,
    number,
)
from ..models import db, now, Question, Account
from ..models.learning import LearningEvent
from ..models.research import Study, Subject, IdentityLink, Sitting, StudyTrace, Extract
from ..services.profile import insert, emit, dataset
from ..services.math_check import verify
from ..services import tutor
from ..services.study_evidence import project_answer, prioritize


def active():
    return (
        db.session.query(Sitting, Subject, Study)
        .join(Subject, Sitting.subject_id == Subject.id)
        .join(IdentityLink, IdentityLink.subject_id == Subject.id)
        .join(Study, Subject.study_id == Study.id)
        .filter(
            IdentityLink.account_id == g.user.id,
            Subject.included,
            Subject.consent == "已同意",
            Study.state.in_(["进行中", "暂停"]),
            Sitting.finished == None,
            Sitting.deadline > now(),
        )
        .first()
    )


def restrict():
    if request.endpoint in {
        "api.me",
        "api.logout",
        "api.my_studies",
        "api.participate",
    }:
        return
    row = active()
    if row:
        a, s, p = row
        if p.state == "进行中":
            log(p, "拦截外部功能", s, stage=a.stage, endpoint=request.endpoint)
            commit()
        abort(403)


def current(s, c):
    done = progress(s)
    for k in STAGES:
        if k in c["stages"] and not done.get(k, {}).get("finished"):
            return "待分组" if k != "前测" and not s.arm else k
    return "已完成"


def summary(p, s):
    c = protocol(p).config
    k = current(s, c)
    a = window(c, s, k) if k in c["stages"] else None
    status = p.state
    if s.consent != "已同意":
        status = s.consent
    elif not s.included:
        status = "缺席 · 未纳入"
    elif p.state == "进行中":
        status = k
        if a:
            status = (
                "尚未开放"
                if now() < date(a["start"]) and now() < date(a["end"])
                else (
                    "已超窗"
                    if now() >= date(a["end"])
                    else progress(s).get(k, {}).get("state", "未开始")
                )
            )
    return dict(
        **brief_public(p, c),
        consent=s.consent,
        stage=k,
        status=status,
        progress=progress(s),
        window={f: a[f] for f in ("start", "end", "minutes")} if a else None
    )


def brief_public(p, c):
    return dict(
        id=p.id,
        state=p.state,
        version=p.version,
        dataset=p.dataset,
        info={
            k: c[k]
            for k in [
                "name",
                "goal",
                "description",
                "retention",
                "consent",
                "form",
                "collection",
            ]
        },
    )


@api.get("/my-studies")
def my_studies():
    rows = (
        db.session.query(Study, Subject)
        .join(Subject, Study.id == Subject.study_id)
        .join(IdentityLink, IdentityLink.subject_id == Subject.id)
        .filter(IdentityLink.account_id == g.user.id)
    )
    return dict(items=[summary(p, s) for p, s in rows])


def trace(p, s, a, kind, key=None, **kw):
    v = protocol(p)
    q = v.config["questions"].get(key, {})
    data = dict(
        version=p.version,
        arm=s.arm,
        policy=v.policy_id,
        approval=q.get("approval"),
        **kw.pop("meta", {})
    )
    event = emit(
        kind,
        "study:" + secrets.token_hex(16),
        dataset=p.dataset,
        course_id=p.course_id,
        mode=a.stage,
        entry_id=q.get("entry"),
        question_id=int(key) if key else None,
        meta=data,
        **kw
    )
    insert(StudyTrace(sitting_id=a.id, event_id=event.id))
    return event


def limits(c, s, k):
    if k == "干预":
        return next(x for x in c["arms"] if x["name"] == s.arm)
    return dict(h=0, knowledge=False, adaptive=False)


def exercise(p, s, a, c, ids, arm):
    order = list(ids)
    if arm["adaptive"]:
        pre = Sitting.query.filter_by(subject_id=s.id, stage="前测").first()
        if pre:
            targets = {
                c["questions"][q]["entry"]
                for q, v in pre.grades.items()
                if v == "inconsistency_found"
            }
            order.sort(key=lambda q: c["questions"][str(q)]["entry"] not in targets)
    return dict(
        deadline=iso(a.deadline),
        answers=a.answers,
        h=min(arm["h"], tutor.cap(False)),
        knowledge=arm["knowledge"] and tutor.cap(False) > 0,
        adaptive=arm["adaptive"],
        questions=[dict(id=i, text=db.session.get(Question, i).name) for i in order],
    )


@api.post("/my-studies/<int:key>")
def participate(key):
    p = study(key, False)
    s = (
        Subject.query.join(IdentityLink, Subject.id == IdentityLink.subject_id)
        .filter(Subject.study_id == key, IdentityLink.account_id == g.user.id)
        .first_or_404()
    )
    d = body("action", "stage", "version", "answers", "question", "reason")
    action = d.get("action")
    c = protocol(p).config
    if action == "撤回":
        if not s.withdrawn:
            s.withdrawn = now()
            s.consent = "已撤回"
            s.included = False
            log(
                p,
                action,
                s,
                form=c["form"],
                reason=string(d.get("reason", ""), 300, True),
            )
            Extract.query.filter_by(study_id=p.id).update(
                dict(state="撤销", payload=None)
            )
            commit()
        return summary(p, s)
    if (
        g.user.roles != ["student"]
        or s.version != p.version
        or d.get("version") != p.version
        or s.dataset != p.dataset
        or (p.dataset == "research" and dataset() != "live")
    ):
        abort(403)
    if p.state not in ("招募中", "进行中") or s.withdrawn:
        abort(403)
    if action in ("已同意", "未同意"):
        if s.consent == action:
            return summary(p, s)
        if s.consent != "待确认" or p.state != "招募中":
            abort(409)
        s.consent = action
        s.included = action == "已同意"
        if s.included:
            s.agreed = now()
        log(p, action, s, form=c["form"], method="登录后主动确认")
        commit()
        return summary(p, s)
    if p.state != "进行中" or not s.included or s.consent != "已同意":
        abort(403)
    k = string(d.get("stage"), 20)
    a = Sitting.query.filter_by(subject_id=s.id, stage=k).first()
    if a and a.finished and action == "提交":
        return summary(p, s)
    if k != current(s, c) or k not in c["stages"]:
        abort(409)
    step = c["stages"][k]
    start, end = date(window(c, s, k)["start"]), date(step["end"])
    if now() < start or now() >= end or a and a.deadline <= now():
        log(p, "超窗或未开放", s, stage=k)
        commit()
        abort(410)
    check_set(p, c)
    ids = step["ids"]
    arm = limits(c, s, k)
    if action == "开始":
        db.session.execute(
            db.select(Account.id).where(Account.id == g.user.id).with_for_update()
        )
        other = active()
        if other and other[0] != a:
            abort(409)
        if not a:
            prev = (
                Sitting.query.filter_by(subject_id=s.id)
                .order_by(Sitting.id.desc())
                .first()
            )
            t = now()
            a = insert(
                Sitting(
                    subject_id=s.id,
                    stage=k,
                    state="作答中",
                    created=t,
                    deadline=min(end, t + timedelta(minutes=step["minutes"])),
                    gap=int((t - prev.finished).total_seconds()) if prev else None,
                )
            )
            trace(
                p,
                s,
                a,
                "开始测评",
                meta={
                    "order": [
                        q["id"] for q in exercise(p, s, a, c, ids, arm)["questions"]
                    ]
                },
            )
            if arm["adaptive"]:
                order = [q["id"] for q in exercise(p, s, a, c, ids, arm)["questions"]]
                for i, rec in prioritize(p, protocol(p), g.user.id, order):
                    trace(
                        p,
                        s,
                        a,
                        "干预题序",
                        str(i),
                        task_id=rec.id,
                        meta=dict(rank=rec.basis["rank"]),
                    )
        elif a.state == "暂停":
            a.state = "作答中"
            trace(p, s, a, "恢复")
        result = exercise(p, s, a, c, ids, arm)
        commit()
        return result
    if not a or a.state != "作答中":
        abort(409)
    if action in ("提示", "解析", "知识"):
        i = number(d.get("question"))
        if i not in ids:
            abort(403)
        h = min(arm["h"], tutor.cap(False))
        if (
            not h
            or action == "解析"
            and h < 5
            or action == "知识"
            and not arm["knowledge"]
        ):
            trace(p, s, a, "拦截帮助", str(i), status=action)
            commit()
            abort(403)
        q = db.session.get(Question, i)
        point = c["questions"][str(i)]["entry"]
        level, difficulty = h, None
        if action == "知识":
            reply = entries(p.course_id)[point]["data"]["内容"]
            level = None
        elif action == "解析":
            reply = q.answer + " " + q.explanation
        else:
            last = (
                LearningEvent.query.join(StudyTrace)
                .filter(
                    StudyTrace.sitting_id == a.id,
                    LearningEvent.question_id == i,
                    LearningEvent.kind == "提示",
                )
                .order_by(LearningEvent.id.desc())
                .first()
            )
            plan = tutor.plan(
                q.name,
                dict(action="hint" if last and h > 1 else "answer", content=""),
                dict(h=min(last.h, h - 1) if last else 0),
                False,
                "unknown",
            )
            if not 0 < plan["h"] <= h:
                abort(409)
            reply, level, difficulty = plan["reply"], plan["h"], plan["d"]
        trace(p, s, a, action, str(i), h=level, d=difficulty, meta=dict(reply=reply))
        commit()
        return dict(reply=reply, h=level, d=difficulty)
    if action not in ("保存", "提交", "暂停"):
        abort(400)
    answers = d.get("answers")
    if type(answers) != dict or answers.keys() - set(map(str, ids)):
        abort(400)
    clean = {i: string(text, 500, True) for i, text in answers.items()}
    if action == "提交" and (len(clean) != len(ids) or not all(clean.values())):
        abort(400)
    for i, text in clean.items():
        if text != a.answers.get(i):
            trace(
                p, s, a, "修订" if i in a.answers else "作答", i, meta=dict(answer=text)
            )
    a.answers = {**a.answers, **clean}
    if action == "暂停":
        a.state = "暂停"
        trace(p, s, a, "暂停")
    if action == "提交":
        a.finished = now()
        if a.finished >= a.deadline:
            abort(410)
        grades = {}
        for item in ids:
            i = str(item)
            text = clean[i]
            q = db.session.get(Question, item)
            grades[i] = verify(dict(op="equal", expr=q.answer, answer=text), timeout=3)
            event = trace(p, s, a, "核验", i, status=grades[i])
            snap = project_answer(p, protocol(p), a, event)
            trace(
                p, s, a, "研究画像", i, status=snap.state, meta=dict(snapshot=snap.id)
            )
        a.grades = grades
        a.state = "已完成"
        trace(p, s, a, "完成测评")
    commit()
    return summary(p, s)
