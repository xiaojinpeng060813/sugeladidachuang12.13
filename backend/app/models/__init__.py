from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def col(kind, **kw):
    return db.Column(kind, nullable=False, **kw)


def fk(table):
    return db.Column(
        db.Integer, db.ForeignKey(table + ".id"), nullable=False, index=True
    )


class Base(db.Model):
    __abstract__ = True
    id = db.Column(db.Integer, primary_key=True)
    created = col(db.DateTime, default=now)

    def view(self, *fields):
        return dict(
            id=self.id,
            created=self.created.isoformat() + "Z",
            **{k: getattr(self, k) for k in fields}
        )


class Active(Base):
    __abstract__ = True
    active = col(db.Boolean, default=True)
    updated = col(db.DateTime, default=now, onupdate=now)


class Account(Active):
    username = col(db.String(32), unique=True)
    name = col(db.String(40))
    password_hash = col(db.Text)
    roles = col(db.JSON, default=lambda: ["student"])

    def public(self):
        return self.view("username", "name", "roles", "active")


class Login(Base):
    account_id = fk("account")
    digest = col(db.String(64), unique=True)
    expires = col(db.DateTime)


class Audit(Base):
    actor = fk("account")
    target = fk("account")
    action = col(db.JSON)


class Course(Active):
    name = col(db.String(120))
    code = col(db.String(32), unique=True)
    description = col(db.Text)
    teacher = db.Column(db.Integer, db.ForeignKey("account.id"), index=True)


class Chapter(Active):
    course_id = fk("course")
    name = col(db.String(120))
    position = col(db.Integer)
    description = col(db.Text)


class Question(Active):
    chapter_id = fk("chapter")
    name = col(db.Text)
    kind = col(db.String(40))
    answer = col(db.Text)
    explanation = col(db.Text)


class Conversation(Base):
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), index=True)
    chapter_id = db.Column(db.Integer, db.ForeignKey("chapter.id"))
    restricted = db.Column(db.Boolean, nullable=False, server_default=db.false())
    account_id = fk("account")
    title = col(db.String(80))
    mode = col(db.String(12))
    status = col(db.String(16), default="open")
    updated = col(db.DateTime, default=now, index=True)


class Invocation(Base):
    conversation_id = fk("conversation")
    provider = col(db.String(40))
    model = col(db.String(120))
    mode = col(db.String(12))
    version = col(db.String(32), default="chat-v1")
    task = col(db.String(16), default="chat")
    status = col(db.String(20), default="pending")
    error = db.Column(db.String(50))
    ended = db.Column(db.DateTime)
    latency_ms = db.Column(db.Integer)
    input_tokens = db.Column(db.BigInteger)
    output_tokens = db.Column(db.BigInteger)


class Message(Base):
    conversation_id = fk("conversation")
    invocation_id = fk("invocation")
    role = col(db.String(16))
    content = col(db.Text)
    mode = col(db.String(12))
    kind = col(db.String(20), default="text_latex")
    status = col(db.String(16))


class TeachingTurn(Base):
    __table_args__ = (db.UniqueConstraint("conversation_id", "nonce"),)
    conversation_id = fk("conversation")
    nonce = col(db.String(80))
    action = col(db.String(20))
    submission = col(db.JSON)
    result = col(db.JSON, default=dict)
    invocation_id = db.Column(db.Integer, db.ForeignKey("invocation.id"), unique=True)
    student_id = db.Column(db.Integer, db.ForeignKey("message.id"))
    assistant_id = db.Column(db.Integer, db.ForeignKey("message.id"))
    updated = col(db.DateTime, default=now, onupdate=now)
