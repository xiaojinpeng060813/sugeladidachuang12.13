"""Check the phase-05 boundary with actual synthetic learning rows."""

from flask_migrate import upgrade
from app import create_app
from app.models import db, Account
from app.models.learning import LearningEvent, Notice
from app.models.research import Study


def test_upgrade05_to_06(tmp_path):
    app = create_app(
        dict(
            TESTING=True,
            SQLALCHEMY_DATABASE_URI="sqlite:///" + str(tmp_path / "legacy.sqlite"),
        )
    )
    with app.app_context():
        upgrade(revision="0005")
        u = Account(username="demo_upgrade", name="合成", password_hash="unusable")
        db.session.add(u)
        db.session.flush()
        db.session.add(Notice(owner=u.id, enabled=True))
        db.session.add(
            LearningEvent(
                owner=u.id,
                nonce="fixture",
                kind="进入页面",
                dataset="test",
                mode="自由学习",
            )
        )
        db.session.commit()
        tables = ["account", "notice", "policy", "learning_event"]

        def snapshot():
            return {
                t: db.session.execute(db.text("SELECT * FROM " + t)).all()
                for t in tables
            }

        before = snapshot()
        assert all(before.values())
        db.session.remove()
        upgrade()
        assert snapshot() == before and Study.query.count() == 0
        assert (
            db.session.scalar(db.text("SELECT version_num FROM alembic_version"))
            == "0006"
        )
        assert not db.session.execute(db.text("PRAGMA foreign_key_check")).all()
