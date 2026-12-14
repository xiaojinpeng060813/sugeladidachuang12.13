from ..services.profile import enabled, chat_event
from flask import g, abort, request
from . import teaching
from . import api
from .auth import listing, commit, body, string, require
from ..models import Conversation, Message, Invocation, db, now
from ..services import ai


def summary(c):
    return dict(
        **c.view("title", "mode", "status", "course_id", "chapter_id", "restricted"),
        updated=c.updated.isoformat() + "Z"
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
    d = body("title", "mode", "course_id", "chapter_id", "restricted")
    teaching.validate_scope(d.get("course_id"), d.get("chapter_id"))
    if type(d.get("restricted", False)) != bool:
        abort(400)
    if d.get("mode") != ai.config()[0]:
        abort(409)
    c = Conversation(
        course_id=d.get("course_id"),
        chapter_id=d.get("chapter_id"),
        restricted=d.get("restricted", False),
        account_id=g.user.id,
        title=string(d.get("title"), 80),
        mode=d["mode"],
    )
    db.session.add(c)
    if enabled():
        db.session.flush()
        chat_event(c, "开始会话", "start")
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
        teaching.decorate(c, result["items"])
        result["summary"] = teaching.summary(c)
        return dict(**result, session=summary(c))
    return teaching.submit(c)
