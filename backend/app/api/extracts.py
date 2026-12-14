"""Project-scoped checks and allowlisted research extracts. Never serialize raw models."""

import csv, io, json, zipfile, hashlib
from collections import Counter
from datetime import timedelta
from difflib import SequenceMatcher
from itertools import combinations, islice
from flask import g, abort, send_file
from . import api
from .auth import body, string, commit
from .research import study, protocol, subjects, log, iso, date, number, STAGES, pool
from ..services.study_evidence import partition
from ..models.learning import Recommendation
from ..models import db, now, Question, Course
from ..models.learning import LearningEvent as Event
from ..models.research import (
    Sitting,
    StudyTrace,
    Finding,
    Extract,
    IdentityLink,
    Subject,
    StudyLog,
)
from ..services.profile import insert


def events(a):
    return (
        Event.query.join(StudyTrace)
        .filter(StudyTrace.sitting_id == a.id)
        .order_by(Event.id)
    )


def checks(p, c):
    ids = [i for x in c["stages"].values() for i in x["ids"]]
    valid = pool(p.course_id) if db.session.get(Course, p.course_id).active else {}
    for i, n in Counter(ids).items():
        if n > 1:
            yield "跨测评重复题目", str(i)
        if not valid.get(str(i)) or valid.get(str(i)) != c["questions"].get(str(i)):
            yield "题目版本失效", str(i)
    for i, j in combinations(set(ids), 2):
        x, y = [db.session.get(Question, k) for k in [i, j]]
        if (
            x
            and y
            and SequenceMatcher(None, x.name[:500], y.name[:500]).ratio() >= 0.85
        ):
            yield "疑似相似题", f"{i}/{j}"
    assignments = {}
    for row in StudyLog.query.filter_by(study_id=p.id).order_by(StudyLog.id):
        if row.action == "分组":
            assignments.update(row.detail["result"])
        if row.action == "调整":
            assignments[row.detail["code"]] = row.detail["after"]
    seen = set()
    for s in subjects(p):
        link = IdentityLink.query.filter_by(subject_id=s.id, study_id=p.id).first()
        if not link:
            yield "映射缺失", s.code
        elif link.account_id in seen:
            yield "重复参与", s.code
        else:
            seen.add(link.account_id)
        if s.dataset != p.dataset:
            yield "数据集混入", s.code
        if s.version != p.version:
            yield "配置版本异常", s.code
        if (
            s.arm != assignments.get(s.code)
            or s.arm
            and s.arm not in [x["name"] for x in c["arms"]]
        ):
            yield "组别不一致", s.code
        last = None
        missed = False
        for k in STAGES:
            if k not in c["stages"]:
                continue
            ref = s.code + "/" + k
            runs = Sitting.query.filter_by(subject_id=s.id, stage=k).all()
            if not runs:
                missed = True
            if len(runs) > 1:
                yield "重复作答", ref
            if s.included and not any(a.finished for a in runs):
                yield "缺失或未完成", ref
            for a in runs:
                if missed:
                    yield "跳过前置步骤", ref
                if (
                    not s.agreed
                    or a.created < s.agreed
                    or s.consent not in ("已同意", "已撤回")
                ):
                    yield "缺少有效同意", ref
                if k != "前测" and not s.arm:
                    yield "缺少分组", ref
                if (last and a.created < last) or (
                    a.finished and not a.created <= a.finished <= a.deadline
                ):
                    yield "时间顺序异常", ref
                if not a.finished:
                    missed = True
                last = a.finished or a.deadline
                ids = set(map(str, c["stages"][k]["ids"]))
                if a.finished and (set(a.grades) != ids or set(a.answers) != ids):
                    yield "关键字段缺失", ref
                if (
                    StudyTrace.query.filter_by(sitting_id=a.id).count()
                    != events(a).count()
                    or not events(a).first()
                ):
                    yield "事件关联缺失", ref
                rules = (
                    next((x for x in c["arms"] if x["name"] == s.arm), {})
                    if k == "干预"
                    else {}
                )
                for e in events(a):
                    eid = ref + "/" + str(e.id)
                    if s.withdrawn and e.created > s.withdrawn:
                        yield "撤回后采集", eid
                    if e.dataset != p.dataset:
                        yield "事件数据集混入", eid
                    if (
                        not link
                        or e.owner != link.account_id
                        or e.mode != k
                        or e.question_id
                        and str(e.question_id) not in ids
                    ):
                        yield "无效事件关联", eid
                    if (
                        e.meta.get("version") != p.version
                        or e.question_id
                        and not e.meta.get("approval")
                    ):
                        yield "事件版本缺失", eid
                    if (
                        (e.h or 0) > rules.get("h", 0)
                        or e.kind == "知识"
                        and not rules.get("knowledge")
                        or e.kind == "解析"
                        and rules.get("h", 0) < 5
                    ):
                        yield "违规帮助", eid
                    if e.kind == "拦截帮助":
                        yield "已拦截帮助请求", eid


@api.post("/studies/<int:key>/quality")
def quality(key):
    p = study(key)
    d = body("issue", "note")
    if "issue" in d:
        x = Finding.query.filter_by(id=number(d["issue"]), study_id=p.id).first_or_404()
        x.note = string(d.get("note"), 500)
        log(p, "核查备注", issue=x.id, note=x.note)
        commit()
        return {"ok": True}
    run = log(p, "质量检查")
    results = list(checks(p, protocol(p).config))
    for kind, ref in results:
        insert(Finding(study_id=p.id, run=run.id, rule="qc1", issue=kind, ref=ref))
    commit()
    return {"run": run.id, "count": len(results)}


# One metadata definition drives preview, serialization and the bundled dictionary.
FIELDS = {
    "sourceVersion": ("知识来源版本", "protocol.config.questions.knowledge", "整数"),
    "rank": ("干预顺序", "recommendation.basis.rank", "从1开始"),
    "after": ("干预后快照", "recommendation.after_id", "整数"),
    "snapshot": (
        "项目内画像编号",
        "learning_event.meta.snapshot / recommendation.snapshot_id",
        "整数",
    ),
    "dataset": ("数据标记", "study.dataset", "synthetic/research"),
    "version": ("方案版本", "protocol.version", "整数"),
    "time": ("行发生时间", "subject.agreed 或对应记录.created", "UTC ISO8601"),
    "policy": ("画像与推荐规则版本", "protocol.policy_id", "整数"),
    "software": ("软件版本", "protocol.config.software", "版本"),
    "model": ("教学引擎", "protocol.config.model", "策略"),
    "method": ("分组方法", "protocol.config.method", "枚举"),
    "code": ("项目内化名", "subject.code", "随机码"),
    "arm": ("条件序号", "subject.arm", "按方案顺序从1编号"),
    "consent": ("同意状态", "subject.consent", "枚举"),
    "agreed": ("同意时间", "subject.agreed", "UTC ISO8601"),
    "stage": ("阶段", "sitting.stage", "枚举"),
    "finished": ("提交时间", "sitting.finished", "UTC ISO8601"),
    "gap": ("距上次提交", "sitting.gap", "开始减前次提交，秒"),
    "status": ("核验或流程状态", "learning_event.status / sitting.state", "枚举"),
    "kind": ("事件类别", "learning_event.kind", "枚举"),
    "question": ("题号", "learning_event.question_id", "整数"),
    "approval": ("题目审核版本", "learning_event.meta.approval", "整数"),
    "point": ("知识点", "learning_event.entry_id", "整数"),
    "h": ("提示等级", "learning_event.h", "0–5"),
    "d": ("追问难度", "learning_event.d", "1–5"),
    "issue": ("异常类型", "finding.issue", "qc1"),
    "reviewed": ("已填写处理意见", "finding.note", "有备注为真"),
    "rule": ("检查规则", "finding.rule", "版本"),
    "limit": ("最大提示等级", "protocol.config.arms.h", "0–5"),
    "prompt": ("本地提问版本", "protocol.config.prompt", "版本"),
    "scoring": ("核验方法", "protocol.config.scoring", "版本"),
    "cut": ("前测分层切点", "protocol.config.cuts", "百分数数组"),
}
TABLES = {
    "profiles": "code arm stage point policy snapshot status",
    "recommendations": "code arm stage point policy question rank snapshot after status",
    "protocol": "policy software model prompt scoring method cut",
    "subjects": "code arm consent agreed",
    "steps": "code arm stage finished status gap",
    "events": "code arm stage kind question approval point sourceVersion h d status",
    "quality": "issue reviewed rule",
    "conditions": "arm limit",
}
BASE = ["dataset", "version", "time"]


def dictionary():
    return {
        k: dict(
            label=v[0],
            source=v[1],
            encoding=v[2],
            type=(
                "integer"
                if k
                in "sourceVersion rank after snapshot version policy arm gap question approval point h d limit".split()
                else (
                    "boolean"
                    if k == "reviewed"
                    else "array" if k == "cut" else "string"
                )
            ),
            derived=k in ("gap", "reviewed", "arm", "rank", "status", "issue"),
            missing="null 或空单元格，未知或不适用",
            review="待人工核查",
            scope="仅项目内观察，非因果结论",
        )
        for k, v in FIELDS.items()
    }


@api.get("/studies/<int:key>/dictionary")
def study_dictionary(key):
    study(key)
    return dict(
        tables={k: v.split() for k, v in TABLES.items()},
        fields=dictionary(),
        required=BASE,
    )


def records(p, v, table):
    c = v.config
    arms = [a["name"] for a in c["arms"]]
    if table == "protocol":
        yield v.created, dict(
            policy=v.policy_id,
            cut=c["cuts"],
            **{k: c[k] for k in ["software", "model", "prompt", "scoring", "method"]},
        )
    elif table == "conditions":
        for i, a in enumerate(c["arms"], 1):
            yield v.created, dict(arm=i, limit=a["h"])
    elif table == "quality":
        for x in Finding.query.filter_by(study_id=p.id).order_by(Finding.id):
            yield x.created, dict(issue=x.issue, reviewed=bool(x.note), rule=x.rule)
    else:
        for s in Subject.query.filter_by(
            study_id=p.id,
            included=True,
            consent="已同意",
            dataset=p.dataset,
            version=p.version,
            withdrawn=None,
        ).order_by(Subject.id):
            if not s.agreed or s.arm and s.arm not in arms:
                continue
            who = dict(code=s.code, arm=arms.index(s.arm) + 1 if s.arm else None)
            if table == "subjects":
                yield s.agreed, dict(**who, consent=s.consent, agreed=iso(s.agreed))
                continue
            link = IdentityLink.query.filter_by(subject_id=s.id, study_id=p.id).one()
            for a in Sitting.query.filter_by(subject_id=s.id).order_by(Sitting.id):
                if a.created < s.agreed:
                    continue
                base = dict(
                    code=s.code,
                    arm=who["arm"] if a.stage != "前测" else None,
                    stage=a.stage,
                )
                if table == "steps":
                    yield a.created, dict(
                        **base,
                        finished=iso(a.finished),
                        status=(
                            "超时" if not a.finished and a.deadline < now() else a.state
                        ),
                        gap=a.gap,
                    )
                else:
                    for e in events(a):
                        if (
                            e.dataset == p.dataset
                            and e.owner == link.account_id
                            and e.created >= s.agreed
                            and e.meta.get("version") == p.version
                            and e.mode == a.stage
                        ):
                            if table == "profiles":
                                if e.kind == "研究画像":
                                    yield e.created, dict(
                                        **base,
                                        point=e.entry_id,
                                        policy=v.policy_id,
                                        snapshot=e.meta["snapshot"],
                                        status=e.status,
                                    )
                                continue
                            if table == "recommendations":
                                if e.kind == "干预题序":
                                    rec = Recommendation.query.filter_by(
                                        id=e.task_id,
                                        dataset=partition(p),
                                        owner=e.owner,
                                    ).one()
                                    yield e.created, dict(
                                        **base,
                                        point=e.entry_id,
                                        policy=v.policy_id,
                                        question=e.question_id,
                                        rank=e.meta["rank"],
                                        snapshot=rec.snapshot_id,
                                        after=rec.after_id,
                                        status=rec.result.get("status", rec.state),
                                    )
                                continue
                            yield e.created, dict(
                                **base,
                                kind=e.kind,
                                sourceVersion=c["questions"]
                                .get(str(e.question_id), {})
                                .get("knowledge"),
                                question=e.question_id,
                                approval=e.meta.get("approval"),
                                point=e.entry_id,
                                h=e.h,
                                d=e.d,
                                status=e.status,
                            )


def page(p, d):
    table = string(d.get("table"), 30)
    fields = d.get("fields")
    if (
        table not in TABLES
        or type(fields) != list
        or not fields
        or any(f not in TABLES[table].split() for f in fields)
        or len(fields) != len(set(fields))
        or d.get("format") not in ("csv", "json")
    ):
        abort(400)
    if p.dataset != "research" and d.get("synthetic") is not True:
        abort(403)
    n = number(d.get("page", 1))
    if n > 100000:
        abort(400)
    start = (
        date(d["start"])
        if d.get("start")
        else p.created.replace(year=1, month=1, day=1)
    )
    end = date(d["end"]) if d.get("end") else now() + timedelta(seconds=1)
    if start >= end:
        abort(400)
    v = protocol(p)
    stream = ((t, r) for t, r in records(p, v, table) if start <= t < end)
    rows = [
        dict(
            dataset=p.dataset,
            version=p.version,
            time=iso(t),
            **{k: r[k] for k in fields},
        )
        for t, r in islice(stream, (n - 1) * 500, n * 500 + 1)
    ]
    return dict(
        filters=d,
        more=len(rows) > 500,
        rows=rows[:500],
        dictionary={k: dictionary()[k] for k in BASE + fields},
        dataset=p.dataset,
        version=p.version,
        software=v.config["software"],
        policy=v.policy_id,
        table=table,
    )


def archive(data):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        rows = data["rows"]
        z.writestr(
            "manifest.json",
            json.dumps(
                {k: v for k, v in data.items() if k != "rows"}, ensure_ascii=False
            ),
        )
        if data["filters"]["format"] == "json":
            z.writestr("data.json", json.dumps(rows, ensure_ascii=False))
        else:
            text = io.StringIO()
            w = csv.DictWriter(text, fieldnames=list(data["dictionary"]))
            w.writeheader()
            w.writerows(rows)
            z.writestr("data.csv", text.getvalue().encode("utf-8-sig"))
    return out.getvalue()


@api.post("/studies/<int:key>/extract")
def extract_study(key):
    p = study(key)
    d = body(
        "format",
        "table",
        "fields",
        "start",
        "end",
        "synthetic",
        "page",
        "purpose",
        "preview",
    )
    purpose = string(d.pop("purpose", ""), 300, True)
    preview = d.pop("preview", True)
    data = page(p, d)
    if preview is True:
        log(p, "预览", filters=d)
        commit()
        data["rows"] = data["rows"][:3]
        return data
    if preview is not False or not purpose:
        abort(400)
    job = insert(
        Extract(
            study_id=p.id,
            actor=g.user.id,
            filters=d,
            purpose=purpose,
            state="处理中",
            expires=now() + timedelta(minutes=15),
        )
    )
    try:
        payload = archive(data)
        job.digest = hashlib.sha256(payload).hexdigest()
        job.payload = payload
        job.state = "完成"
    except Exception:
        job.state = "失败"
    log(
        p,
        "导出",
        job=job.id,
        state=job.state,
        digest=job.digest,
        filters=d,
        purpose=purpose,
    )
    commit()
    return job.view("state", "digest"), 200 if job.state == "完成" else 500


@api.get("/studies/<int:key>/file/<int:job>")
def study_file(key, job):
    p = study(key)
    x = Extract.query.filter_by(study_id=key, id=job, actor=g.user.id).first_or_404()
    if x.expires <= now() or x.state != "完成" or not x.payload:
        abort(410)
    if hashlib.sha256(x.payload).hexdigest() != x.digest:
        abort(409)
    log(p, "下载", job=job, digest=x.digest)
    commit()
    return send_file(
        io.BytesIO(x.payload),
        as_attachment=True,
        download_name=f"{p.dataset}-{job}.zip",
        mimetype="application/zip",
    )
