"""Run the existing profile rules in a project-only partition."""

from .profile import insert, project, latest
from ..models import db
from ..models.learning import Evidence, Policy, LearningEvent, Recommendation
from ..models.research import StudyTrace


def partition(p):
    return "study:" + str(p.id)


def project_answer(p, v, a, event):
    key = str(event.question_id)
    q = v.config["questions"][key]
    history = (
        LearningEvent.query.join(StudyTrace)
        .filter(
            StudyTrace.sitting_id == a.id,
            LearningEvent.question_id == event.question_id,
        )
        .all()
    )
    peak = max((e.h or 0 for e in history), default=0)
    status = {"verified_correct": "一致", "inconsistency_found": "不一致"}.get(
        event.status, "未知"
    )
    row = dict(
        date=event.created.date().isoformat(),
        family=q["family"],
        status=status,
        help=peak,
        reason=False,
        review=status == "未知",
        source="sympy_equal_v1",
        independent=False,
        events=[e.id for e in history],
    )
    ds = partition(p)
    insert(
        Evidence(
            owner=event.owner,
            dataset=ds,
            course_id=p.course_id,
            entry_id=event.entry_id,
            event_id=event.id,
            data=row,
        )
    )
    snap = project(
        event.owner,
        ds,
        p.course_id,
        event.entry_id,
        db.session.get(Policy, v.policy_id),
    )
    rec = Recommendation.query.filter_by(
        owner=event.owner, dataset=ds, approval_id=q["approval"], state="started"
    ).first()
    if rec:
        rec.after_id = snap.id
        rec.state = "done"
        rec.result = dict(status=event.status, peak=peak)
    return snap


def prioritize(p, v, uid, order):
    ds = partition(p)
    for rank, i in enumerate(order, 1):
        q = v.config["questions"][str(i)]
        snap = latest(uid, ds, q["entry"])
        if not snap:
            continue
        yield i, insert(
            Recommendation(
                owner=uid,
                dataset=ds,
                course_id=p.course_id,
                entry_id=q["entry"],
                snapshot_id=snap.id,
                policy_id=v.policy_id,
                approval_id=q["approval"],
                kind="干预题序",
                state="started",
                basis=dict(rank=rank, events=snap.data["events"]),
                reason="前测核验不一致优先，其余沿用方案顺序",
            )
        )
