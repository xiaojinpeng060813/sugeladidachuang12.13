from ..services.profile import submitted, replied
from datetime import timedelta
import secrets
from flask import abort
from .auth import body, commit, string
from .library import number
from .kb import scope
from .entries import entries
from .search import search
from ..models import (
    db,
    Conversation,
    TeachingTurn as Turn,
    Message,
    Invocation,
    Chapter,
    Course,
    now,
)
from ..models.knowledge import SearchRun
from ..services import ai, tutor


def validate_scope(cid, ch):
    if cid is not None:
        scope(number(cid), False)
    if ch is not None and (
        not cid
        or not Chapter.query.filter_by(
            id=number(ch), course_id=cid, active=True
        ).first()
    ):
        abort(403)


def live(c):
    if (
        not c.course_id
        or not Course.query.filter_by(id=c.course_id, active=True).first()
    ):
        return {}
    return entries(c.course_id, chapter=c.chapter_id)


def public(c, result):
    data = dict(result)
    if data.get("sources"):
        valid = live(c)
        data["sources"] = [
            v
            for v in data["sources"]
            if valid.get(v["id"], {}).get("version") == v["version"]
        ]
        allowed = {v["id"] for v in data["sources"]}
        data["citations"] = [i for i in data["citations"] if i in allowed]
        if data.get("knowledge") not in allowed:
            data["knowledge"] = None
        if len(data["sources"]) != len(result["sources"]):
            data["evidence"] = "部分依据已失效，请重新核对"
    data.pop("model_proposal", None)
    return data


def decorate(c, rows):
    ids = [m["invocation_id"] for m in rows]
    turns = {
        t.invocation_id: t
        for t in Turn.query.filter(
            Turn.conversation_id == c.id, Turn.invocation_id.in_(ids)
        )
    }
    for m in rows:
        t = turns.get(m["invocation_id"])
        if t and m["role"] == "assistant":
            m["teaching"] = public(c, t.result)
        if t and m["role"] == "user":
            m["action"] = t.action


def parse():
    fields = ["content", "answer", "steps", "reason", "difficulty", "formula"]
    d = body(*fields, "nonce", "action", "check")
    nonce = string(d.pop("nonce", secrets.token_hex(16)), 80)
    d.setdefault("action", "answer")
    if d["action"] not in [
        "hint",
        "answer",
        "correct",
        "difficulty",
        "pause",
        "resume",
        "end",
        "verify",
    ]:
        abort(400)
    for k in fields:
        d[k] = string(d.get(k, ""), 6000, True)
    if "check" in d:
        m = d["check"]
        if (
            type(m) != dict
            or m.keys() - {"op", "expr", "answer", "point"}
            or type(m.get("point", 0)) != int
            or abs(m.get("point", 0)) > 10000
        ):
            abort(400)
        for k in ("op", "expr", "answer"):
            m[k] = string(m.get(k), 140)
    if d["action"] == "verify" and not d.get("check"):
        abort(400)
    if d["action"] == "correct" and not d["answer"]:
        abort(400)
    if d["action"] == "difficulty" and not d["difficulty"]:
        abort(400)
    content = "\n".join(
        label + d[k] + ("$$" if k == "formula" else "")
        for k, label in zip(fields, ["", "答案：", "步骤：", "理由：", "困难：", "$$"])
        if d[k]
    )
    if not content and d["action"] == "answer":
        abort(400)
    return (
        nonce,
        d,
        string(
            content
            or {"hint": "请求提示", "verify": "核验表达式"}.get(
                d["action"], d["action"]
            ),
            6000,
        ),
    )


def retrieve(c, problem, d):
    if not c.course_id or not tutor.cap(c.restricted):
        return None, [], "未选择课程或当前限制提示"
    try:
        with db.session.begin_nested():
            r = search(
                c.course_id,
                (problem + " " + d["steps"][:120])[:500],
                "混合",
                3,
                c.chapter_id,
            )
            candidates = {v["id"]: v for v in r["results"]}
            for link in r["related"][:2]:
                candidates.setdefault(link["item"]["id"], link["item"])
            return r["id"], list(candidates.values()), r["mode"] + " " + r["error"]
    except Exception:
        return None, [], "检索失败，依据不足"


def prior_problem(previous):
    return previous[-1].result.get("problem")


def submit(c):
    nonce, d, content = parse()
    action = d["action"]
    turns = Turn.query.filter_by(conversation_id=c.id)
    old = turns.filter_by(nonce=nonce).first()
    if old:
        if old.submission != d or not old.result:
            abort(409)
        return public(c, old.result), old.result.get("http", 200)
    controls = {
        "pause": ("open", "paused"),
        "resume": ("paused", "open"),
        "end": ("open", "ended"),
    }
    stamp = now()
    expected, target = controls.get(action, ("open", "sending"))
    stale = c.status == "sending" and c.updated < stamp - timedelta(minutes=5)
    if (stale and action == "resume") or (c.status != expected and not stale):
        abort(409)
    if action not in ("pause", "end"):
        validate_scope(c.course_id, c.chapter_id)
    if not Conversation.query.filter_by(
        id=c.id, status=c.status, updated=c.updated
    ).update(dict(updated=stamp, status=target), synchronize_session=False):
        abort(409)
    if stale:
        Invocation.query.filter_by(conversation_id=c.id, status="pending").update(
            dict(status="failed", ended=stamp, error="interrupted")
        )
        Message.query.filter_by(conversation_id=c.id, status="pending").update(
            dict(status="failed")
        )
    previous = [t for t in turns.order_by(Turn.id).all() if t.assistant_id]
    turn = Turn(conversation_id=c.id, action=action, nonce=nonce, submission=d)
    db.session.add(turn)
    if action in controls:
        turn.result = dict(phase=target, mode=c.mode, rules=tutor.VERSION)
        if action == "end":
            highest = max((t.result["h"] for t in previous), default=0)
            corrections = sum(t.action == "correct" for t in previous)
            turn.result = dict(
                **turn.result,
                summary=f"共 {len(previous)} 轮，最高帮助 H{highest}，提交修正 {corrections} 次。最近目标："
                + (previous[-1].result["goal"] if previous else "暂无")
                + "。帮助后的表现不代表独立掌握。",
            )
        submitted(c, turn, previous)
        commit()
        return turn.result
    if (action == "hint" and not tutor.cap(c.restricted)) or (
        not tutor.cap(c.restricted) and d.get("check")
    ):
        turn.result = dict(http=403, error="restricted", rules=tutor.VERSION)
        db.session.flush()
        Conversation.query.filter_by(id=c.id).update(dict(status="open"))
        commit()
        return turn.result, 403
    mode, provider, model = ai.config()
    if mode != c.mode:
        abort(409)
    if not previous and action == "hint":
        abort(400)
    call = Invocation(
        conversation_id=c.id,
        mode=mode,
        provider=provider if tutor.cap(c.restricted) else "local",
        model=model if tutor.cap(c.restricted) else "policy",
        version=tutor.VERSION,
        task="tutor" if tutor.cap(c.restricted) else "local_policy",
    )
    db.session.add(call)
    db.session.flush()

    def add(role, text, status):
        m = Message(
            conversation_id=c.id,
            invocation_id=call.id,
            role=role,
            content=text,
            mode=mode,
            status=status,
        )
        db.session.add(m)
        db.session.flush()
        return m.id

    turn.invocation_id = call.id
    turn.student_id = add("user", content, "pending")
    problem = (
        (previous[0].submission["content"] or previous[0].submission["formula"])
        if previous
        else d["content"] or d["formula"]
    )
    first = previous[0].submission if previous else d
    if first["formula"] and first["content"]:
        problem += " " + first["formula"]
    if not problem and first.get("check"):
        problem = first["check"]["expr"]
    if (
        previous
        and previous[-1].result.get("clarify")
        and d["content"]
        and (
            len(prior_problem(previous) or "") < 2
            or "题目不全" in prior_problem(previous)
        )
    ):
        problem = d["content"]
    elif previous and prior_problem(previous):
        problem = prior_problem(previous)
    prior = previous[-1].result if previous else {}
    history = [
        dict(action=t.action, submission=t.submission, reply=t.result["reply"])
        for t in previous[-4:]
    ]
    if not previous:
        legacy = Message.query.filter_by(conversation_id=c.id, status="ok")
        first_message = legacy.filter_by(role="user").order_by(Message.id).first()
        if first_message:
            problem = first_message.content
            history = [
                dict(role=m.role, content=m.content)
                for m in reversed(legacy.order_by(Message.id.desc()).limit(8).all())
            ]
    submitted(c, turn, previous)
    peak = max([t.result["h"] for t in previous] + [0])
    commit()
    rid, items, evidence = retrieve(c, problem, d)
    run = db.session.get(SearchRun, rid) if rid else None
    if run:
        run.data = dict(
            run.data,
            student_message=turn.student_id,
            sent=[i["id"] for i in items] if mode == "real" and ai.ready() else [],
        )
        commit()
    check = tutor.math_request(problem, d) if tutor.cap(c.restricted) else None
    if check and len(check["answer"]) > 140:
        check = None
    math = tutor.verify(check) if check else "not_called"
    try:
        out, response = tutor.teach(
            problem, d, prior, c.restricted, mode, history, items, math
        )
        failure = None
    except ai.Failure as e:
        failure = str(e)
    db.session.expire_all()
    if call.status != "pending":
        abort(409)
    if failure:
        call.error = failure
        call.status = db.session.get(Message, turn.student_id).status = "failed"
        turn.result = dict(
            http=502, error=failure, retrieval=rid, math=math, check=check
        )
    else:
        call.input_tokens = response.inputs
        call.output_tokens = response.outputs
        call.status = db.session.get(Message, turn.student_id).status = "ok"
        valid = live(c) if items else {}
        sources = [
            dict(
                id=i["id"],
                version=i["version"],
                name=i["data"]["名称"],
                source=i["source"],
            )
            for i in items
            if valid.get(i["id"], {}).get("version") == i["version"]
        ]
        out["citations"] = [
            i for i in out["citations"] if i in {s["id"] for s in sources}
        ]
        if not sources:
            evidence += " · 课程依据不足"
        if out["knowledge"] not in {s["id"] for s in sources}:
            out["knowledge"] = None
        out.update(
            problem=problem,
            context_window="original+last4+current-v1",
            context_truncated=len(previous) > 4,
            sources=sources,
            evidence=evidence,
            retrieval=rid,
            prior_help=peak,
            check=check,
            correction=action == "correct",
            after_prompt=bool(previous and action == "correct" and peak),
        )
        turn.assistant_id = add("assistant", out["reply"], "ok")
        turn.result = out
        if run:
            run.data = dict(
                run.data, cited=out["citations"], assistant_message=turn.assistant_id
            )
    c.status = "open"
    c.updated = call.ended = now()
    call.latency_ms = int((call.ended - call.created).total_seconds() * 1000)
    replied(c, turn, call, previous)
    commit()
    return public(c, turn.result), 502 if failure else 201


def summary(c):
    row = Turn.query.filter_by(conversation_id=c.id, action="end").first()
    return row.result.get("summary") if row else None
