import hashlib, re
from datetime import timedelta
from flask import g, abort
from ..models import db, Question, Chapter, now
from ..models.learning import Approval, Recommendation as Rec, LearningEvent as Event
from .profile import latest, insert, project, policy, dataset, emit, timing, record
from .math_check import verify

PURPOSES = "基础练习 同类变式题 减少提示练习 无提示独立练习 迁移练习 间隔复习 定理适用条件辨析 反例学习 研究专用 禁用".split()


def fingerprint(q):
    return hashlib.sha256(
        (q.updated.isoformat() + q.name + q.answer).encode()
    ).hexdigest()


def approved(qid):
    return (
        Approval.query.filter_by(question_id=qid).order_by(Approval.id.desc()).first()
    )


def eligible(a, items, cid):
    if not a or a.purpose in ("禁用", "研究专用") or a.id != approved(a.question_id).id:
        return
    q = db.session.get(Question, a.question_id)
    ch = db.session.get(Chapter, q.chapter_id)
    if (
        ch.course_id == cid
        and ch.active
        and q.active
        and fingerprint(q) == a.fingerprint
        and items.get(a.entry_id, {}).get("version") == a.version
    ):
        return q


def priorities(data):
    if data["transfer"] is False:
        return ["迁移练习"], "上次迁移题出现不一致，换一道新题再检查。"
    if data["conflict"]:
        return ["基础练习"], "近期证据有差异，先用基础题核对。"
    if "定理适用条件遗漏" in data["issues"]:
        return ["定理适用条件辨析", "反例学习"], "有待核实的条件问题，建议对照定理。"
    if "概念混淆" in data["issues"]:
        return ["反例学习", "定理适用条件辨析"], "可借反例辨析容易混淆的概念。"
    if data["stale"]:
        return ["间隔复习", "基础练习"], "近期缺少证据，建议温习。"
    if data["state"] == "S2" or data["peak"] and not data["independent"]:
        return [
            "减少提示练习",
            "无提示独立练习",
            "同类变式题",
        ], "此前获得过帮助，试试独立作答。"
    if data["state"] == "S4":
        return ["迁移练习", "间隔复习"], "已有多次独立记录，试着在新情境运用。"
    if data["state"] == "S3":
        return [
            "同类变式题",
            "迁移练习",
            "无提示独立练习",
        ], "已有独立作答记录，换一种情境检验。"
    return ["基础练习", "无提示独立练习"], "先用基础题了解当前学习情况。"


def prerequisite(k, vertices, edges, states):
    ids = {v["id"]: v["entry_id"] for v in vertices}
    for e in edges:
        if e["kind"] == "学习先修" and ids[e["start"]] == k:
            target = ids[e["end"]]
            if states.get(target, "S0") in ["S0", "S1"]:
                return target, e["id"]
    return None, None


def event(r, kind, **kw):
    a = db.session.get(Approval, r.approval_id) if r.approval_id else None
    return emit(
        kind,
        "rec:" + str(r.id) + kind,
        task_id=r.id,
        entry_id=r.entry_id,
        course_id=r.course_id,
        question_id=a.question_id if a else None,
        mode=r.kind,
        **kw,
    )


def recommend(cid, k, items, network, nonce):
    uid = g.user.id
    ds = dataset()
    rule = policy()
    history = Rec.query.filter_by(owner=uid, dataset=ds).order_by(Rec.id.desc()).all()
    for r in history:
        if r.basis["nonce"] == nonce:
            if r.basis["target"] != k:
                abort(409)
            return r
        if r.basis["target"] == k and r.state in (
            "offered",
            "seen",
            "accepted",
            "started",
            "later",
        ):
            return r
    s = project(uid, ds, cid, k, rule)
    states = {i: v.state for i in items if (v := latest(uid, ds, i))}
    pre, edge = prerequisite(k, *network, states)
    if pre and any(
        h.entry_id == pre and h.kind == "先修知识回顾" and h.state == "done"
        for h in history
    ):
        pre = edge = None
    kinds, reason = priorities(s.data)
    kind = "当前概念复习"
    chosen = None
    if pre:
        kind = "先修知识回顾"
        reason = "图谱显示该知识是先修内容，目前独立证据还不充分。"
    else:
        used = [
            db.session.get(Approval, r.approval_id) for r in history if r.approval_id
        ]
        families = {a.family for a in used}

        def norm(name):
            return re.sub(r"\s+", "", name).casefold()

        seen = {norm(db.session.get(Question, a.question_id).name) for a in used}
        for purpose in kinds:
            for a in Approval.query.filter_by(entry_id=k, purpose=purpose).order_by(
                Approval.id
            ):
                q = eligible(a, items, cid)
                if (
                    q
                    and a.family not in families
                    and norm(q.name) not in seen
                    and not any(old.question_id == q.id for old in used)
                ):
                    chosen = a.id
                    kind = purpose
                    break
            if chosen:
                break
        if not chosen:
            reason = "暂无合适的已审核新题，可先回顾已发布的概念。"
    target = pre or k
    r = insert(
        Rec(
            owner=uid,
            dataset=ds,
            course_id=cid,
            entry_id=target,
            approval_id=chosen,
            snapshot_id=s.id,
            policy_id=rule.id,
            kind=kind,
            reason=reason,
            basis=dict(
                target=k,
                nonce=nonce,
                edge=edge,
                version=items[target]["version"],
                events=s.data["events"],
                max_hint=(
                    5 if kind == "基础练习" else 1 if kind == "减少提示练习" else 0
                ),
                rule="recommend-1",
                pre_snapshot=(
                    latest(uid, ds, pre).id if pre and latest(uid, ds, pre) else None
                ),
            ),
            due=(
                now() + timedelta(days=rule.params["gap"])
                if kind == "间隔复习"
                else None
            ),
        )
    )
    event(r, "生成推荐")
    return r


TRANSITIONS = {
    "seen": ("offered",),
    "accepted": ("seen", "later"),
    "later": ("seen", "accepted"),
    "rejected": ("offered", "seen", "later", "accepted"),
    "started": ("accepted",),
    "done": ("started",),
    "abandoned": ("started",),
}
LABELS = dict(
    seen="查看推荐",
    accepted="接受推荐",
    later="推迟推荐",
    rejected="拒绝推荐",
    started="开始任务",
    done="完成推荐",
    abandoned="放弃任务",
)


def change(r, d, items):
    action = d.get("action")
    if action in ["hint", "try"]:
        if r.state != "started" or not r.basis["max_hint"]:
            abort(403)
        a = db.session.get(Approval, r.approval_id)
        q = eligible(a, items, r.course_id)
        if not q:
            abort(409)
        if action in r.result:
            if action == "try" and db.session.get(Event, r.result["first"]).meta[
                "answer"
            ] != d.get("answer"):
                abort(409)
            return
        if action == "hint":
            h = 1 if r.basis["max_hint"] == 1 else 5 if q.explanation else 3
            event(r, "请求提示")
            event(r, "查看完整解析" if h == 5 else "提供提示", h=h)
            r.result = dict(
                r.result,
                hint=(
                    q.explanation
                    if h == 5
                    else (
                        items[r.entry_id]["data"]["内容"]
                        if h == 3
                        else "请检查当前步骤的依据。"
                    )
                ),
                h=h,
            )
        else:
            from ..api.auth import string

            ans = string(d.get("answer"), 140)

            e = event(
                r,
                "首次提交",
                attempt=1,
                h=r.result.get("h", 0),
                meta=dict(
                    answer=ans,
                    steps=string(d.get("steps", ""), 2000, True),
                    reason=string(d.get("reason", ""), 1200, True),
                ),
            )
            status = verify(dict(op="equal", expr=q.answer, answer=ans))
            event(
                r,
                "初答核验",
                status=status,
                meta=dict(
                    submission=e.id,
                    wait_ms=int((now() - e.created).total_seconds() * 1000),
                ),
            )
            r.result = {**r.result, "try": status, "first": e.id}
        return
    if action not in list(TRANSITIONS):
        abort(400)
    if r.state == action:
        if action == "done" and r.result.get("submission"):
            original = db.session.get(Event, r.result["submission"])
            if any(
                type(d.get(k, "")) != str or original.meta[k] != d.get(k, "").strip()
                for k in ("answer", "steps", "reason")
            ):
                abort(409)
        return
    if r.state not in TRANSITIONS[action]:
        abort(409)
    a = db.session.get(Approval, r.approval_id) if r.approval_id else None
    q = eligible(a, items, r.course_id)
    if action not in ("rejected", "abandoned") and (
        (a and not q) or items.get(r.entry_id, {}).get("version") != r.basis["version"]
    ):
        abort(409)
    if not Rec.query.filter_by(id=r.id, state=r.state).update(
        dict(state=action), synchronize_session=False
    ):
        abort(409)
    db.session.refresh(r)
    if action == "later":
        r.due = now() + timedelta(days=policy().params["gap"])
        emit(
            "推迟推荐",
            "later:" + str(r.id) + ":" + r.due.isoformat(),
            task_id=r.id,
            entry_id=r.entry_id,
            course_id=r.course_id,
        )
        return
    if (
        action == "accepted"
        and Event.query.filter_by(task_id=r.id, kind="接受推荐").first()
    ):
        return
    if action == "started":
        event(r, "开始任务")
        if q:
            event(r, "查看题目")
            event(r, "开始作答")
            if not r.basis["max_hint"]:
                event(r, "开始无提示练习")
        else:
            event(r, "查看知识")
    elif action == "done" and q:
        from ..api.auth import string

        answer = string(d.get("answer"), 140)
        reason = string(d.get("reason", ""), 1200, True)
        steps = string(d.get("steps", ""), 2000, True)
        peak = r.result.get("h", 0)
        again = "try" in r.result
        e = event(
            r,
            "再次提交" if again else "首次提交",
            attempt=2 if again else 1,
            h=peak,
            meta=dict(answer=answer, reason=reason, steps=steps),
        )
        if steps:
            event(r, "提交步骤")
        if not r.basis["max_hint"]:
            event(r, "提交无提示练习")
        times = timing(
            Event.query.filter_by(task_id=r.id)
            .filter(Event.id <= e.id)
            .order_by(Event.id)
            .all(),
            policy().params["idle"],
        )
        first_time = times
        correction_time = None
        if again:
            first = db.session.get(Event, r.result["first"])
            first_time = timing(
                Event.query.filter_by(task_id=r.id)
                .filter(Event.id <= first.id)
                .order_by(Event.id)
                .all(),
                policy().params["idle"],
            )
            if times and first_time:
                correction_time = max(0, times["active"] - first_time["active"])
        math = verify(dict(op="equal", expr=q.answer, answer=answer))
        status = {"verified_correct": "一致", "inconsistency_found": "不一致"}.get(
            math, "未知"
        )
        judged = event(
            r, "系统判断", status=status, h=peak, meta=dict(submission=e.id, math=math)
        )
        snap = record(
            judged,
            source="SymPy 等价规则",
            review=status == "未知",
            family=a.family,
            independent=not again and not peak,
            requested=bool(peak),
            novelty="人工题组及题干去重，既往线下接触未知",
            relation="同知识点新情境" if a.purpose == "迁移练习" else "同知识点",
            rounds=2 if r.result.get("try") == "inconsistency_found" else 1,
            help=peak,
            first=r.result.get("try", math),
            correction=(
                (
                    "完整示范后"
                    if peak == 5
                    else (
                        "概念提示后"
                        if peak >= 3
                        else "开放追问后" if peak else "无提示再答"
                    )
                )
                if again
                else None
            ),
            transfer=a.purpose == "迁移练习",
            reason=bool(reason),
            steps=bool(steps),
            first_time=first_time,
            correction_time=correction_time,
            time=times,
            time_rule=policy().id,
            submission=e.id,
        )
        r.after_id = snap.id
        r.result = dict(
            r.result, status=status, math=math, time=times, h=peak, submission=e.id
        )
        if not r.basis["max_hint"]:
            event(r, "完成无提示练习", status=status, h=peak)
        event(r, "完成推荐", status=status, h=peak)
    else:
        event(r, LABELS[action])
