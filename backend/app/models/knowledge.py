from . import db, Base, Active, col, fk


class Scoped(Active):
    __abstract__ = True
    course_id = fk("course")
    actor = fk("account")
    version = col(db.Integer, default=1)
    data = col(db.JSON, default=dict)
    status = col(db.String(32), index=True)


class Material(Scoped):
    __table_args__ = (
        db.UniqueConstraint("course_id", "digest"),
        db.UniqueConstraint("course_id", "name", "version"),
    )
    name = col(db.String(200))
    digest = col(db.String(64))
    storage = col(db.String(64), unique=True)
    chapter_id = db.Column(db.Integer, db.ForeignKey("chapter.id"), index=True)
    demo = col(db.Boolean)
    error = col(db.String(128), default="")


class Fragment(Base):
    __table_args__ = (db.UniqueConstraint("material_id", "position"),)
    material_id = fk("material")
    position = col(db.Integer)
    content = col(db.Text)
    locator = col(db.JSON)
    digest = col(db.String(64))
    searchable = col(db.Boolean, default=False)


class Entry(Scoped):
    fragment_id = fk("fragment")
    vector = db.Column(db.JSON)
    index_state = col(db.String(40), default="未索引")
    generated = col(db.Boolean, default=False)


class Vertex(Scoped):
    entry_id = fk("entry")


class Edge(Scoped):
    start = fk("vertex")
    end = fk("vertex")
    entry_id = fk("entry")
    kind = col(db.String(32))


class Record(Base):
    course_id = fk("course")
    actor = fk("account")
    kind = col(db.String(32), index=True)
    subject = col(db.Integer, index=True)
    data = col(db.JSON)


class SearchRun(Base):
    course_id = fk("course")
    actor = fk("account")
    summary = col(db.String(64))
    data = col(db.JSON)


class Benchmark(Scoped):
    prompt = db.Column("query", db.String(500), nullable=False)
