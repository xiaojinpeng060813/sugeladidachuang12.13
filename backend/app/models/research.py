"""Research identifiers are local to a single frozen protocol."""

from . import Base, db, col, fk, now
from .learning import optional


class Study(Base):
    owner = fk("account")
    course_id = fk("course")
    dataset = col(db.String(16))
    state = col(db.String(24), default="草稿")
    version = col(db.Integer, default=1)
    locked = col(db.Boolean, default=False)
    updated = col(db.DateTime, default=now, onupdate=now)


class Related(Base):
    __abstract__ = True
    study_id = fk("study")


class Protocol(Related):
    __table_args__ = (db.UniqueConstraint("study_id", "version"),)
    version = col(db.Integer)
    policy_id = fk("policy")
    config = col(db.JSON)
    actor = fk("account")
    reason = col(db.Text)


class Subject(Related):
    code = col(db.String(32), unique=True)
    dataset = col(db.String(16))
    version = col(db.Integer)
    consent = col(db.String(20), default="待确认")
    agreed = db.Column(db.DateTime)
    withdrawn = db.Column(db.DateTime)
    included = col(db.Boolean, default=False)
    arm = db.Column(db.String(40))
    updated = col(db.DateTime, default=now, onupdate=now)


class IdentityLink(Related):
    __table_args__ = (
        db.UniqueConstraint("study_id", "account_id"),
        db.UniqueConstraint("subject_id"),
    )
    subject_id = fk("subject")
    account_id = fk("account")


class StudyLog(Related):
    actor = optional("account")
    subject_id = optional("subject")
    version = col(db.Integer)
    action = col(db.String(40))
    detail = col(db.JSON)


class Sitting(Base):
    __table_args__ = (db.UniqueConstraint("subject_id", "stage"),)
    subject_id = fk("subject")
    stage = col(db.String(20))
    state = col(db.String(20))
    deadline = col(db.DateTime)
    finished = db.Column(db.DateTime)
    answers = col(db.JSON, default=dict)
    grades = col(db.JSON, default=dict)
    gap = db.Column(db.Integer)


class StudyTrace(Base):
    sitting_id = fk("sitting")
    event_id = fk("learning_event")
    __table_args__ = (db.UniqueConstraint("event_id"),)


class Finding(Related):
    run = fk("study_log")
    rule = col(db.String(30))
    issue = col(db.String(80))
    ref = col(db.String(80))
    note = col(db.Text, default="")


class Extract(Related):
    actor = fk("account")
    filters = col(db.JSON)
    purpose = col(db.Text)
    state = col(db.String(20))
    expires = col(db.DateTime)
    digest = db.Column(db.String(64))
    payload = db.deferred(db.Column(db.LargeBinary))
