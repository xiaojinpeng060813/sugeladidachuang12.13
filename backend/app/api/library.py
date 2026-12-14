from ..models.learning import Approval
from flask import request, g, abort
from . import api
from .auth import body, commit, listing, require, string
from ..models import db, Course, Chapter, Question, Account

MODELS = {"courses": Course, "chapters": Chapter, "questions": Question}
FIELDS = {
    Course: ["code", "description", "teacher"],
    Chapter: ["course_id", "position", "description"],
    Question: ["chapter_id", "kind", "answer", "explanation"],
}


def number(v):
    if type(v) != int or not 0 < v < 2147483647:
        abort(400)
    return v


@api.route("/<any(courses,chapters,questions):resource>", methods=["GET", "POST"])
@api.route(
    "/<any(courses,chapters,questions):resource>/<int:key>", methods=["GET", "PATCH"]
)
def library(resource, key=None):
    model = MODELS[resource]
    admin = "admin" in g.user.roles
    editing = request.method not in ("GET", "HEAD") or request.args.get("manage") == "1"
    if editing:
        require("teacher", "admin")
    fields = ["name", "active", *FIELDS[model]]

    def serialize(row):
        return row.view(
            *(
                k
                for k in fields
                if editing or k not in ("answer", "explanation", "teacher")
            )
        )

    query = model.query
    if model == Question:
        query = query.join(Chapter)
    if model != Course:
        query = query.join(Course)
    if editing:
        if not admin:
            query = query.filter(Course.teacher == g.user.id)
    else:
        query = query.filter(Course.active)
        if model != Course:
            query = query.filter(Chapter.active)
        if model == Question:
            query = query.filter(
                Question.active,
                ~Question.id.in_(
                    db.select(Approval.question_id).where(
                        Approval.purpose.in_(
                            ["迁移练习", "禁用", "研究专用", "无提示独立练习"]
                        )
                    )
                ),
            )
    row = None
    if key is not None:
        row = query.filter(model.id == key).first()
        if not row:
            abort(403 if editing else 404)
    if request.method in ("GET", "HEAD"):
        if row:
            return serialize(row)
        if "course_id" in request.args:
            query = query.filter(Course.id == request.args.get("course_id", type=int))
        if model != Course and "chapter_id" in request.args:
            query = query.filter(Chapter.id == request.args.get("chapter_id", type=int))
        term = string(request.args.get("q", ""), 100, True)
        return listing(
            query.filter(model.name.contains(term, autoescape=True)).order_by(
                *(
                    [Chapter.position, Chapter.id]
                    if model == Chapter
                    else [model.id.desc()]
                )
            ),
            serialize,
        )
    d = body(*fields)
    if not row:
        row = model()
        db.session.add(row)
        if model != Course:
            parent = "course_id" if model == Chapter else "chapter_id"
            with db.session.no_autoflush:
                item = db.get_or_404(
                    Course if model == Chapter else Chapter, number(d.get(parent))
                )
                course = (
                    item if model == Chapter else db.session.get(Course, item.course_id)
                )
                if not admin and course.teacher != g.user.id:
                    abort(403)
            setattr(row, parent, item.id)
        elif not admin:
            row.teacher = g.user.id
    for field in fields:
        if field in ("chapter_id", "course_id"):
            if field in d and number(d[field]) != getattr(row, field):
                abort(400)
            continue
        if field not in d and key:
            continue
        val = d.get(field)
        if field == "active":
            val = d.get(field, True)
            if type(val) != bool:
                abort(400)
        elif field == "position":
            number(val)
        elif field == "teacher":
            if not admin:
                if field in d and val != g.user.id:
                    abort(403)
                continue
            if val is not None:
                with db.session.no_autoflush:
                    teacher = db.session.get(Account, number(val))
                    if (
                        not teacher
                        or not teacher.active
                        or "teacher" not in teacher.roles
                    ):
                        abort(400)
        else:
            optional = field in ("description", "answer", "explanation")
            limit = {
                "code": 32,
                "kind": 40,
                "name": 6000 if model == Question else 120,
            }.get(field, 4000)
            val = string(d.get(field, ""), limit, optional)
        setattr(row, field, val)
    commit()
    return serialize(row), 200 if key else 201
