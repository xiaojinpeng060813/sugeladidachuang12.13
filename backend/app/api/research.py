"""Owner-scoped protocols. All participant writes serialize on the project."""

from collections import defaultdict
from bisect import bisect_right
from datetime import timedelta
import random, secrets
from flask import request, g, abort
from . import api
from .auth import require, body, string, commit
from .library import number
from .learning import date
from .entries import entries
from ..models import Account, Course, Question, Chapter, db, now
from ..models.research import (
    Study,
    Subject,
    IdentityLink,
    Protocol,
    Sitting,
    StudyLog,
    Extract,
    Finding,
)
from ..services.tutor import cap, VERSION
from ..services.profile import insert, policy, dataset
from ..services.recommend import approved, fingerprint

STAGES = ["前测", "干预", "后测", "延迟测试"]
FLOW = {
    "草稿": ["待审核", "已归档"],
    "待审核": ["已批准待启动", "草稿"],
    "已批准待启动": ["招募中", "草稿"],
    "招募中": ["进行中", "已关闭"],
    "进行中": ["暂停", "已完成"],
    "暂停": ["进行中", "已关闭"],
    "已完成": ["已关闭"],
    "已关闭": ["已归档"],
}
FINAL = ["已完成", "已关闭", "已归档"]


def iso(t):
    return t.isoformat() + "Z" if t else None


def study(key, owner=True):
    if owner:
        require("researcher")
    if request.method == "POST":
        db.session.execute(db.select(Study.id).where(Study.id == key).with_for_update())
        if db.engine.dialect.name == "sqlite":
            db.session.execute(
                db.text("UPDATE study SET id=id WHERE id=:key"), {"key": key}
            )
    p = db.get_or_404(Study, key)
    if owner and p.owner != g.user.id:
        abort(403)
    return p


def protocol(p):
    return Protocol.query.filter_by(study_id=p.id, version=p.version).one()


def log(p, action, s=None, **details):
    return insert(
        StudyLog(
            study_id=p.id,
            version=p.version,
            actor=None if s else g.user.id,
            subject_id=s.id if s else None,
            action=action,
            detail=details,
        )
    )


def pool(cid):
    if not db.get_or_404(Course, cid).active:
        abort(409)
    points = entries(cid)
    out = {}
    for q in Question.query.join(Chapter).filter(
        Chapter.course_id == cid, Chapter.active, Question.active
    ):
        a = approved(q.id)
        if (
            a
            and a.purpose == "研究专用"
            and q.answer.strip()
            and a.fingerprint == fingerprint(q)
            and a.version == points.get(a.entry_id, {}).get("version")
        ):
            out[str(q.id)] = dict(
                approval=a.id,
                entry=a.entry_id,
                knowledge=a.version,
                family=a.family,
                hash=a.fingerprint,
            )
    return out


@api.get("/studies/pool/<int:cid>")
def research_pool(cid):
    require("researcher")
    return {"items": [dict(id=int(k), **v) for k, v in pool(cid).items()]}


def validate(p, c, reason):
    if type(c) != dict:
        abort(400)
    out = {
        k: string(c.get(k), n)
        for k, n in dict(
            name=120,
            goal=500,
            description=2000,
            retention=500,
            consent=2000,
            form=100,
            method=30,
            design=100,
            missing=30,
            start=40,
            end=40,
        ).items()
    }
    out["notes"] = string(c.get("notes", ""), 500, True)
    start, end = date(out["start"]), date(out["end"])
    if (
        start >= end
        or out["method"] not in ("随机", "分层", "人工", "导入")
        or out["missing"] not in ("单列", "阻止")
    ):
        abort(400)
    cuts = c.get("cuts", [])
    if (
        type(cuts) != list
        or any(type(i) != int or not 0 < i < 100 for i in cuts)
        or sorted(set(cuts)) != cuts
        or (out["method"] == "分层" and not cuts)
    ):
        abort(400)
    arms = c.get("arms")
    if type(arms) != list or not 1 <= len(arms) <= 12:
        abort(400)
    groups = {}
    for arm in arms:
        if type(arm) != dict:
            abort(400)
        name = string(arm.get("name"), 40)
        h = arm.get("h")
        if any(
            type(arm.get(flag, False)) != bool for flag in ["knowledge", "adaptive"]
        ):
            abort(400)
        if name in groups or type(h) != int or not 0 <= h <= cap(False):
            abort(400)
        groups[name] = dict(
            name=name,
            h=h,
            content=string(arm.get("content", ""), 300, True),
            adaptive=arm.get("adaptive") is True,
            knowledge=h > 0 and arm.get("knowledge") is True,
        )
    stages = c.get("stages")
    if (
        type(stages) != dict
        or stages.keys() - set(STAGES)
        or "干预" not in stages
        or (out["method"] == "分层" and "前测" not in stages)
    ):
        abort(400)
    if any(x["adaptive"] for x in groups.values()) and "前测" not in stages:
        abort(400)
    items = pool(p.course_id)
    questions = {}
    steps = {}
    for k in STAGES:
        if k not in stages:
            continue
        a = stages[k]
        if type(a) != dict:
            abort(400)
        ids = a.get("ids")
        if (
            type(ids) != list
            or not 1 <= len(ids) <= 20
            or number(a.get("minutes")) > 1440
        ):
            abort(400)
        for i in ids:
            key = str(number(i))
            if key not in items:
                abort(422)
            questions[key] = items[key]
        if (
            len(ids) != len(set(ids))
            or not start <= date(a.get("start")) < date(a.get("end")) <= end
        ):
            abort(400)
        steps[k] = {f: a[f] for f in ["ids", "minutes", "start", "end"]}
    delay = c.get("delayHours", 0)
    if type(delay) != int or not 0 <= delay <= 8760 or end.year >= 9999:
        abort(400)
    earliest = start
    for k, a in steps.items():
        if k == "延迟测试":
            earliest += timedelta(hours=delay)
        earliest = max(earliest, date(a["start"]))
        if earliest >= date(a["end"]):
            abort(400)
    out.update(
        delayHours=delay,
        stages=steps,
        arms=list(groups.values()),
        questions=questions,
        cuts=cuts,
        model="local_policy",
        prompt=VERSION,
        hintCap=cap(False),
        software="06.1",
        scoring="sympy_equal_v1",
        collection=[
            "作答及修订",
            "提示",
            "核验",
            "项目内画像与题序推荐",
            "步骤时间",
            "条件与版本",
            "受限访问",
        ],
    )
    insert(
        Protocol(
            study_id=p.id,
            version=p.version,
            policy_id=policy().id,
            actor=g.user.id,
            config=out,
            reason=reason,
        )
    )
    log(p, "保存版本", reason=reason)


def brief(p):
    return dict(
        **p.view("state", "course_id", "version", "locked", "dataset"),
        name=protocol(p).config["name"],
        updated=iso(p.updated)
    )


@api.route("/studies", methods=["GET", "POST"])
def studies():
    require("researcher")
    if request.method == "POST":
        d = body("course", "config", "dataset")
        ds = d.get("dataset", "synthetic")
        if (
            ds not in ("synthetic", "research")
            or ds == "research"
            and dataset() != "live"
        ):
            abort(403)
        cid = number(d.get("course"))
        db.get_or_404(Course, cid)
        p = insert(Study(owner=g.user.id, course_id=cid, dataset=ds))
        validate(p, d.get("config"), "创建")
        commit()
        return brief(p), 201
    return dict(
        items=[
            brief(p)
            for p in Study.query.filter_by(owner=g.user.id).order_by(Study.id.desc())
        ]
    )


def subjects(p):
    return Subject.query.filter_by(study_id=p.id).order_by(Subject.code).all()


def window(c, s, k):
    a = c["stages"][k]
    start = date(a["start"])
    if k == "延迟测试" and c["delayHours"]:
        prev = "后测" if "后测" in c["stages"] else "干预"
        prior = Sitting.query.filter_by(subject_id=s.id, stage=prev).first()
        if prior and prior.finished:
            start = max(start, prior.finished + timedelta(hours=c["delayHours"]))
    return dict(start=iso(start), end=a["end"], minutes=a["minutes"])


def progress(s):
    return {
        a.stage: dict(
            state="超时" if not a.finished and a.deadline <= now() else a.state,
            start=iso(a.created),
            deadline=iso(a.deadline),
            finished=iso(a.finished),
            gap=a.gap,
        )
        for a in Sitting.query.filter_by(subject_id=s.id)
    }


@api.get("/studies/<int:key>")
def study_detail(key):
    p = study(key)
    c = protocol(p).config
    log(p, "查阅项目")
    commit()
    return dict(
        **brief(p),
        next=FLOW.get(p.state, []),
        versions=[
            v.view("version", "actor", "config", "policy_id", "reason")
            for v in Protocol.query.filter_by(study_id=key).order_by(
                Protocol.version.desc()
            )
        ],
        subjects=[
            dict(
                code=s.code,
                consent=s.consent,
                agreed=iso(s.agreed),
                withdrawn=iso(s.withdrawn),
                included=s.included,
                arm=s.arm,
                progress=progress(s),
                delayed=window(c, s, "延迟测试") if "延迟测试" in c["stages"] else None,
            )
            for s in subjects(p)
        ],
        audit=[
            x.view("actor", "action", "version", "detail")
            for x in StudyLog.query.filter_by(study_id=key)
            .order_by(StudyLog.id.desc())
            .limit(200)
        ],
        issues=[
            x.view("run", "issue", "ref", "note", "rule")
            for x in Finding.query.filter_by(study_id=key).order_by(Finding.id.desc())
        ],
        jobs=[
            dict(
                **x.view("filters", "purpose", "digest", "state"),
                expires=iso(x.expires)
            )
            for x in Extract.query.filter_by(study_id=key).order_by(Extract.id.desc())
        ]
    )


def check_set(p, c):
    if c["hintCap"] != cap(False) or c["prompt"] != VERSION:
        abort(409)
    items = pool(p.course_id)
    if any(items.get(k) != v for k, v in c["questions"].items()):
        abort(409)


@api.post("/studies/<int:key>/manage")
def manage_study(key):
    p = study(key)
    d = body("action", "reason", "config", "version", "users", "assign", "code", "arm")
    if number(d.get("version")) != p.version:
        abort(409)
    a = d.get("action")
    reason = string(d.get("reason"), 500)
    c = protocol(p).config
    if a in FLOW.get(p.state, []):
        if (
            p.state == "招募中"
            and a == "进行中"
            and not any(s.included for s in subjects(p))
        ):
            abort(409)
        if a == "待审核" and not p.locked:
            abort(409)
        if a in ["招募中", "进行中", "已批准待启动"]:
            check_set(p, c)
        log(p, a, reason=reason, previous=p.state)
        p.state = a
    elif a == "锁定" and p.state == "草稿" and not p.locked:
        check_set(p, c)
        p.locked = True
        log(p, a, reason=reason)
    elif a in ("编辑", "新版本") and p.state == "草稿":
        if p.locked and a == "编辑":
            abort(409)
        p.version += 1
        p.locked = False
        validate(p, d.get("config"), reason)
    elif a == "纳入" and p.state == "招募中":
        names = d.get("users")
        if type(names) != list or not 1 <= len(names) <= 200:
            abort(400)
        for name in names:
            u = Account.query.filter_by(
                username=string(name, 32).lower(), active=True
            ).first()
            if (
                not u
                or u.roles != ["student"]
                or (p.dataset == "research" and u.username.startswith("demo_"))
            ):
                abort(422)
            if IdentityLink.query.filter_by(account_id=u.id, study_id=key).first():
                continue
            s = insert(
                Subject(
                    study_id=key,
                    version=p.version,
                    dataset=p.dataset,
                    code=secrets.token_hex(10),
                )
            )
            insert(IdentityLink(account_id=u.id, study_id=key, subject_id=s.id))
            log(p, a, code=s.code, reason=reason)
    elif a == "分组" and p.state == "进行中":
        allocate(p, c, d.get("assign"), reason)
    elif a == "记录缺席" and p.state == "暂停" and "前测" in c["stages"]:
        s = Subject.query.filter_by(
            study_id=key, code=string(d.get("code"), 32), included=True
        ).first_or_404()
        pre = Sitting.query.filter_by(subject_id=s.id, stage="前测").first()
        deadline = pre.deadline if pre else date(c["stages"]["前测"]["end"])
        if s.arm or deadline > now() or pre and pre.finished:
            abort(409)
        s.included = False
        log(p, a, code=s.code, reason=reason)
        Extract.query.filter_by(study_id=p.id).update(dict(state="撤销", payload=None))
    elif a == "调整" and p.state == "暂停":
        s = Subject.query.filter_by(
            study_id=key, code=string(d.get("code"), 32), included=True
        ).first()
        if (
            not s
            or not s.arm
            or "干预" in progress(s)
            or d.get("arm") not in [x["name"] for x in c["arms"]]
        ):
            abort(409)
        log(
            p,
            a,
            code=s.code,
            before=s.arm,
            after=d["arm"],
            reason=reason,
            approver=g.user.id,
        )
        s.arm = d["arm"]
    else:
        abort(409)
    commit()
    return brief(p)


def draw(strata, arms, seed):
    rng = random.Random(seed)
    result = {}
    for k in sorted(strata):
        codes = sorted(strata[k])
        rng.shuffle(codes)
        order = sorted(arms)
        rng.shuffle(order)
        result.update({code: order[i % len(order)] for i, code in enumerate(codes)})
    return result


def allocate(p, c, manual, reason):
    group = {s.code: s for s in subjects(p) if s.included and s.consent == "已同意"}
    if not group or any(s.arm for s in group.values()):
        abort(409)
    buckets = defaultdict(list)
    for code, s in group.items():
        label = "全部"
        pre = Sitting.query.filter_by(subject_id=s.id, stage="前测").first()
        if "前测" in c["stages"] and (not pre or not pre.finished):
            abort(409)
        if c["method"] == "分层":
            label = str(stratum(list(pre.grades.values()), c["cuts"], c["missing"]))
        buckets[label].append(code)
    arms = [x["name"] for x in c["arms"]]
    seed = secrets.token_hex(16)
    if c["method"] in ("人工", "导入"):
        if (
            type(manual) != dict
            or manual.keys() != group.keys()
            or any(x not in arms for x in manual.values())
        ):
            abort(400)
        result = manual
    else:
        result = draw(buckets, arms, seed)
    for code, s in group.items():
        s.arm = result[code]
    log(
        p,
        "分组",
        method=c["method"],
        algorithm="shuffle-round-robin-v1" if result is not manual else "manual-v1",
        seed=seed,
        buckets=buckets,
        counts={x: list(result.values()).count(x) for x in arms},
        result=result,
        reason=reason,
        warning=(
            "小样本，分层可能不稳定"
            if min(map(len, buckets.values())) < 2 * len(arms)
            else ""
        ),
    )


def stratum(grades, cuts, missing):
    if not grades or set(grades) - {"verified_correct", "inconsistency_found"}:
        if missing == "阻止":
            abort(422)
        return "缺失"
    return bisect_right(cuts, 100 * grades.count("verified_correct") / len(grades))
