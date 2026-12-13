import re, os, math
from flask import abort, g
from .kb import (
    api,
    scope,
    get,
    audit,
    commit,
    body,
    string,
    number,
    db,
    Entry,
    Chapter,
    SearchRun,
    Benchmark,
    digest,
)
from .entries import entries
from .graph import graph
from ..services import embedding as emb


@api.post("/kb/<int:cid>/index")
def index(cid):
    scope(cid)
    d = body("consent", "reset")
    if d.get("reset") is True:
        Entry.query.filter_by(course_id=cid).update(
            {"vector": None, "index_state": "未索引"}
        )
        audit(cid, "清除索引", cid)
        commit()
        return dict(count=0)
    if not emb.ready() or d.get("consent") is not True:
        abort(412)
    items = entries(cid)
    batch = [
        e
        for e in Entry.query.filter_by(course_id=cid)
        if e.id in items and (e.vector or {}).get("model") != emb.version()
    ][: max(1, min(16, int(os.getenv("EMBED_BATCH", "4"))))]
    if not batch:
        return dict(count=0)
    try:
        vectors = emb.embed([e.data["名称"] + " " + e.data["内容"] for e in batch])
        for e, v in zip(batch, vectors, strict=True):
            e.vector = dict(model=emb.version(), values=v)
            e.index_state = "已索引"
    except Exception:
        for e in batch:
            e.index_state = "失败"
        audit(cid, "向量", cid, status="失败", model=emb.version())
        commit()
        abort(502)
    audit(
        cid, "向量", cid, status="成功", model=emb.version(), ids=[e.id for e in batch]
    )
    commit()
    return dict(count=len(batch))


def keywords(q, item, chapter):
    v = item["data"]
    text = " ".join([*v.values(), item["source"]["heading"], chapter]).lower()
    q = q.lower()
    tokens = set(re.findall(r"[a-z0-9]+|(?=([\u4e00-\u9fff]{2}))", q)) - {""}
    tokens.update(re.findall("[a-z0-9]+", q))
    return (
        8 * (q in v["名称"].lower())
        + 4 * (q in text)
        + sum(t in text for t in tokens) / max(1, len(tokens))
    )


def rank(scores):
    return sorted(scores, key=lambda i: (-scores[i], i))


def search(cid, q, mode, k, chapter=None):
    if mode not in ["关键词", "语义", "混合"] or number(k) > 30:
        abort(400)
    if chapter is not None:
        get(Chapter, cid, chapter)
    items = entries(cid, chapter=chapter)
    chapters = {c.id: c.name for c in Chapter.query.filter_by(course_id=cid)}
    kw = {}
    if mode != "语义":
        for i, item in items.items():
            score = keywords(q, item, chapters.get(item["source"]["chapter"], ""))
            if score:
                kw[i] = score
    sem = {}
    error = ""
    if mode != "关键词":
        vectors = {
            e.id: e.vector["values"]
            for e in Entry.query.filter_by(course_id=cid)
            if e.id in items and (e.vector or {}).get("model") == emb.version()
        }
        if not emb.ready():
            error = "语义服务未配置"
        elif not vectors or len(vectors) != len(items):
            error = "向量索引未就绪"
        else:
            try:
                v = emb.embed([q])[0]
                for i, x in vectors.items():
                    score = math.sumprod(v, x)
                    if score >= float(os.getenv("EMBED_MIN", "0.45")):
                        sem[i] = score
            except Exception:
                error = "语义服务失败"
                sem = {}
    scores = {}
    for channel in (kw, sem):
        for pos, i in enumerate(rank(channel), 1):
            scores[i] = scores.get(i, 0) + 1 / (60 + pos)
    ids = rank(scores)[:k]
    vs, es = graph(cid, items)
    mapping = {v["id"]: v["entry_id"] for v in vs}
    related = []
    for e in es:
        a, b = mapping[e["start"]], mapping[e["end"]]
        if a in ids or b in ids:
            other = b if a in ids else a
            related.append(
                dict(edge=e["id"], kind=e["kind"], start=a, end=b, item=items[other])
            )
    actual = mode if not error else ("关键词降级" if mode == "混合" else "语义不可用")
    data = dict(
        requested=mode,
        mode=actual,
        error=error,
        k=k,
        chapter=chapter,
        keyword=rank(kw),
        semantic=rank(sem),
        version="term-rrf60-v1",
        embedding=emb.version(),
        results=[
            dict(
                id=i,
                version=items[i]["version"],
                rank=n,
                score=scores[i],
                source=items[i]["source"],
            )
            for n, i in enumerate(ids, 1)
        ],
        related=[
            dict(edge=r["edge"], id=r["item"]["id"], source=r["item"]["source"])
            for r in related
        ],
        cited=[],
        sent=[],
    )
    run = SearchRun(
        course_id=cid, actor=g.user.id, summary=digest(q.encode()), data=data
    )
    db.session.add(run)
    db.session.flush()
    return dict(
        id=run.id,
        mode=actual,
        error=error,
        results=[dict(**items[i], score=scores[i]) for i in ids],
        related=related,
    )


@api.post("/kb/<int:cid>/search")
def retrieve(cid):
    scope(cid, False)
    d = body("q", "mode", "k", "chapter")
    r = search(
        cid,
        string(d.get("q"), 500),
        d.get("mode", "混合"),
        d.get("k", 5),
        d.get("chapter"),
    )
    commit()
    return r


def metrics(ids, gold, k):
    hits = [n for n, i in enumerate(ids[:k], 1) if i in gold]
    return (
        dict(
            recall=len(hits) / len(gold),
            precision=len(hits) / k,
            mrr=1 / hits[0] if hits else 0,
            hit=bool(hits),
        )
        if gold
        else {}
    )


@api.post("/kb/<int:cid>/evaluate")
def evaluate(cid):
    scope(cid)
    d = body("id", "q", "labels", "k", "mode", "chapter", "judgments", "run")
    if d.get("chapter") is not None:
        get(Chapter, cid, d["chapter"])
    if d.get("run"):
        r = get(SearchRun, cid, d["run"])
        judgments = d.get("judgments")
        if (
            type(judgments) != dict
            or judgments.keys()
            - set(["来源正确", "条件匹配", "反例匹配", "无依据", "错误引用"])
            or any(type(v) != bool for v in judgments.values())
        ):
            abort(400)
        audit(cid, "人工评估", r.id, judgments=judgments)
        commit()
        return dict(ok=True)
    if not d.get("id"):
        labels = d.get("labels")
        chapter = d.get("chapter")
        if (
            type(labels) != list
            or not labels
            or not {number(i) for i in labels} <= entries(cid, chapter=chapter).keys()
        ):
            abort(400)
        b = Benchmark(
            course_id=cid,
            actor=g.user.id,
            status="已标注",
            prompt=string(d.get("q"), 500),
            data=dict(labels=labels, chapter=chapter),
        )
        db.session.add(b)
        commit()
        return dict(id=b.id)
    b = get(Benchmark, cid, d["id"])
    k = d.get("k", 5)
    chapter = b.data["chapter"]
    if not set(b.data["labels"]) <= entries(cid, chapter=chapter).keys():
        abort(409)
    r = search(cid, b.prompt, d.get("mode", "关键词"), k, chapter)
    scores = (
        {}
        if r["mode"] == "语义不可用"
        else metrics([i["id"] for i in r["results"]], b.data["labels"], k)
    )
    audit(
        cid,
        "评估运行",
        b.id,
        run=r["id"],
        metrics=scores,
        mode=r["mode"],
        k=k,
        version="term-rrf60-v1",
    )
    commit()
    return dict(**r, metrics=scores)
