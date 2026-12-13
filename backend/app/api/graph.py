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
    Material,
    Fragment,
    Entry,
    Chapter,
    Record,
    Vertex,
    Edge,
    SearchRun,
    Benchmark,
)
from .entries import types, fields, entries, duplicates, ai
from flask import abort, g, request
from collections import deque

nodes = "课程 章节 数学概念 数学定义 数学定理 数学公式 数学方法 例题 练习题 反例 常见错误 推理步骤".split()
links = "属于 包含 学习先修 数学推出 逆命题关联 适用条件 使用方法 典型实例 反例说明 易混淆 常见误用 可用于检验 可用于复习".split()


def graph(cid, items, manage=False):
    vs = {
        v.id: v.view("entry_id", "data", "version", "status")
        for v in Vertex.query.filter_by(course_id=cid)
        if manage or (v.status == "已发布" and v.entry_id in items)
    }
    es = []
    for e in Edge.query.filter_by(course_id=cid):
        valid = e.entry_id in items and all(
            k in vs and vs[k]["status"] == "已发布" and vs[k]["entry_id"] in items
            for k in [e.start, e.end]
        )
        if manage or (valid and e.status == "已发布"):
            es.append(
                dict(
                    **e.view(
                        "entry_id", "data", "version", "status", "start", "end", "kind"
                    ),
                    valid=valid
                )
            )
    return list(vs.values()), es


def path(edges, start, end=None):
    queue = deque([[start]])
    seen = set()
    paths = []
    while queue:
        p = queue.popleft()
        if p[-1] == end:
            return p
        if p[-1] in seen:
            continue
        seen.add(p[-1])
        paths.append(p)
        for e in edges:
            if e["kind"] == "学习先修" and e["start"] == p[-1]:
                queue.append(p + [e["end"]])
    return paths[1:] if end is None else []


@api.post("/kb/<int:cid>/graph")
def change_graph(cid):
    scope(cid)
    d = body(
        "id",
        "version",
        "entry_id",
        "kind",
        "start",
        "end",
        "label",
        "notes",
        "status",
        "edge",
    )
    edge = d.get("edge") is True
    cls = Edge if edge else Vertex
    published = entries(cid)
    ref = number(d.get("entry_id"))
    status = d.get("status")
    if status not in ["已发布", "待审核", "已停用"] or (
        ref not in published and status != "已停用"
    ):
        abort(400)
    if d.get("id"):
        obj = get(cls, cid, d["id"])
        if d.get("version") != obj.version:
            abort(409)
        obj.version += 1
        if not edge:
            Edge.query.filter(
                db.or_(Edge.start == obj.id, Edge.end == obj.id),
                Edge.status == "已发布",
            ).update({"status": "待审核", "version": Edge.version + 1})
    else:
        obj = cls(course_id=cid, actor=g.user.id)
    kind = d.get("kind")
    if kind not in (links if edge else nodes):
        abort(400)
    if edge:
        a, b = number(d.get("start")), number(d.get("end"))
        vs, es = graph(cid, published)
        if a == b or (
            status != "已停用" and not {a, b}.issubset({v["id"] for v in vs})
        ):
            abort(400)
        if (
            status == "已发布"
            and kind == "学习先修"
            and path([e for e in es if e["id"] != obj.id], b, a)
        ):
            abort(422)
        obj.start, obj.end, obj.kind = a, b, kind
    obj.entry_id = ref
    obj.status = status
    obj.data = dict(
        kind=kind,
        label=string(d.get("label", kind), 120),
        notes=string(d.get("notes", ""), 500, True),
    )
    db.session.add(obj)
    db.session.flush()
    audit(
        cid,
        "关系" if edge else "节点",
        obj.id,
        **obj.view(
            "data", "status", "version", "entry_id", *(["start", "end"] if edge else [])
        )
    )
    commit()
    return dict(id=obj.id)


@api.get("/kb/<int:cid>")
def workspace(cid):
    manage = request.args.get("manage") == "1"
    c = scope(cid, manage)
    published = entries(cid)
    vs, es = graph(cid, published, manage)
    live, edges = graph(cid, published)
    result = dict(
        vertices=vs,
        edges=es,
        paths={v["id"]: path(edges, v["id"]) for v in live},
        items=list(published.values()),
        course=c.name,
    )
    if manage:
        rows = entries(cid, True)
        duplicates(rows)
        docs = [
            d.view(
                "name",
                "version",
                "data",
                "status",
                "error",
                "active",
                "demo",
                "chapter_id",
                "actor",
                "digest",
            )
            for d in Material.query.filter_by(course_id=cid)
        ]
        chunks = [
            f.view("material_id", "position", "locator", "content")
            for f in Fragment.query.join(Material).filter(
                Material.course_id == cid, Material.active
            )
        ]
        result.update(
            types=types,
            fields=fields,
            nodes=nodes,
            links=links,
            docs=docs,
            chunks=chunks,
            candidates=list(rows.values()),
            ai=ai.ready() and ai.config()[0] == "real",
            history=[
                r.view("actor", "kind", "subject", "data")
                for r in Record.query.filter_by(course_id=cid).order_by(
                    Record.id.desc()
                )
            ],
            runs=[
                r.view("summary", "data")
                for r in SearchRun.query.filter_by(course_id=cid)
                .order_by(SearchRun.id.desc())
                .limit(50)
            ],
            benchmarks=[
                dict(**r.view("data", "actor"), query=r.prompt)
                for r in Benchmark.query.filter_by(course_id=cid)
            ],
        )
    return result
