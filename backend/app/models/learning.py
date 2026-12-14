from . import Base, db, col, fk


def optional(name):
    return db.Column(db.Integer, db.ForeignKey(name + ".id"), index=True)


class Notice(Base):
    owner = fk("account")
    enabled = col(db.Boolean)
    version = col(db.String(30), default="notice-1")


class Policy(Base):
    actor = optional("account")
    params = col(db.JSON)
    reason = col(db.String(300))
    stage = col(db.String(24), default="product")
    locked = col(db.Boolean, default=False)


class Approval(Base):
    actor = fk("account")
    question_id = fk("question")
    entry_id = fk("entry")
    purpose = col(db.String(32))
    fingerprint = col(db.String(64))
    version = col(db.Integer)
    family = col(db.String(80))


class Owned(Base):
    __abstract__ = True
    owner = fk("account")
    dataset = col(db.String(16), index=True)
    entry_id = optional("entry")
    course_id = optional("course")


class Snapshot(Owned):
    policy_id = fk("policy")
    cutoff = col(db.DateTime)
    previous = optional("snapshot")
    state = col(db.String(4))
    data = col(db.JSON)
    replay = col(db.Boolean, default=False)
    actor = optional("account")


class Recommendation(Owned):
    approval_id = optional("approval")
    snapshot_id = fk("snapshot")
    policy_id = fk("policy")
    kind = col(db.String(40))
    state = col(db.String(16), default="offered")
    reason = col(db.Text)
    basis = col(db.JSON)
    result = col(db.JSON, default=dict)
    after_id = optional("snapshot")
    due = db.Column(db.DateTime)


class LearningEvent(Owned):
    __table_args__ = (
        db.UniqueConstraint("owner", "nonce"),
        db.Index("ix_event_timeline", "owner", "created", "id"),
    )
    nonce = col(db.String(160))
    kind = col(db.String(40), index=True)
    mode = col(db.String(30))
    conversation_id = optional("conversation")
    turn_id = optional("teaching_turn")
    task_id = optional("recommendation")
    question_id = optional("question")
    attempt = db.Column(db.Integer)
    h = db.Column(db.Integer)
    d = db.Column(db.Integer)
    status = db.Column(db.String(40))
    meta = col(db.JSON, default=dict)


class Evidence(Owned):
    event_id = db.Column(
        db.Integer, db.ForeignKey("learning_event.id"), nullable=False, unique=True
    )
    data = col(db.JSON)
