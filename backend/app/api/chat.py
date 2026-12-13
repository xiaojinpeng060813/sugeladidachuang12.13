from flask import g, abort, request
from datetime import timedelta
from . import api
from .auth import listing, commit, body, string, require
from ..models import Conversation, Message, Invocation, db, now
from ..services import ai


def summary(c):
    return dict(
        **c.view("title", "mode", "status"), updated=c.updated.isoformat() + "Z"
    )


def mine():
    return Conversation.query.filter_by(account_id=g.user.id)


@api.get("/model")
def mode():
    return dict(mode=ai.config()[0], ready=ai.ready())


@api.get("/logs")
def logs():
    require("admin")
    return listing(
        Invocation.query.order_by(Invocation.id.desc()),
        lambda x: dict(
            **x.view(
                "conversation_id",
                "mode",
                "provider",
                "model",
                "status",
                "error",
                "task",
                "latency_ms",
                "input_tokens",
                "output_tokens",
                "version",
            ),
            ended=x.ended.isoformat() + "Z" if x.ended else None
        ),
    )


@api.route("/sessions", methods=["GET", "POST"])
def sessions():
    if request.method in ("GET", "HEAD"):
        return listing(
            mine().order_by(Conversation.updated.desc(), Conversation.id.desc()),
            summary,
        )
    d = body("title", "mode")
    if d.get("mode") != ai.config()[0]:
        abort(409)
    c = Conversation(
        account_id=g.user.id, title=string(d.get("title"), 80), mode=d["mode"]
    )
    db.session.add(c)
    commit()
    return summary(c), 201


@api.route("/sessions/<int:key>/messages", methods=["GET", "POST"])
def messages(key):
    c = mine().filter_by(id=key).first_or_404()
    history = Message.query.filter_by(conversation_id=key)
    if request.method in ("GET", "HEAD"):
        result = listing(
            history.order_by(Message.id.desc()),
            lambda x: x.view(
                "role", "content", "mode", "kind", "status", "invocation_id"
            ),
        )
        result["items"].reverse()
        return dict(**result, session=summary(c))
    content = string(body("content").get("content"), 6000)
    mode, provider, model = ai.config()
    if mode != c.mode:
        abort(409)
    # Claim this conversation before sending. Recover an abandoned call after five minutes.
    stamp = now()
    changed = (
        mine()
        .filter(
            Conversation.id == key,
            (Conversation.status == "open")
            | (Conversation.updated < stamp - timedelta(minutes=5)),
        )
        .update(dict(status="sending", updated=stamp), synchronize_session=False)
    )
    if not changed:
        abort(409)
    Invocation.query.filter_by(conversation_id=key, status="pending").update(
        dict(status="failed", error="interrupted", ended=stamp)
    )
    history.filter_by(status="pending").update(dict(status="failed"))
    context = [
        dict(role=m.role, content=m.content)
        for m in reversed(
            history.filter_by(status="ok").order_by(Message.id.desc()).limit(12).all()
        )
    ]
    call = Invocation(conversation_id=key, mode=mode, provider=provider, model=model)
    db.session.add(call)
    db.session.flush()

    def add(role, text, status):
        m = Message(
            conversation_id=key,
            invocation_id=call.id,
            role=role,
            content=text,
            mode=mode,
            status=status,
        )
        db.session.add(m)
        return m

    user = add("user", content, "pending")
    commit()
    try:
        reply = ai.complete(context + [dict(role="user", content=content)], mode)
        failure = None
    except ai.Failure as e:
        failure = str(e)
    db.session.refresh(call)
    if call.status != "pending":
        abort(409)
    if failure:
        call.error = failure
        user.status = call.status = "failed"
    else:
        call.input_tokens = reply.inputs
        call.output_tokens = reply.outputs
        user.status = call.status = "ok"
        add("assistant", reply.text, "ok")
    c.status = "open"
    c.updated = call.ended = now()
    call.latency_ms = int((call.ended - call.created).total_seconds() * 1000)
    commit()
    if failure:
        return dict(error=failure), 502
    return dict(ok=True), 201
