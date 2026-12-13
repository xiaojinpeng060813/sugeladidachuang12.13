import os, math, json, urllib.parse, http.client


def version():
    return "|".join(
        os.getenv("EMBED_" + k, "") for k in ("PROVIDER", "MODEL", "VERSION", "DIM")
    )


def ready():
    return (
        all(version().split("|"))
        and os.getenv("EMBED_PROVIDER") in ("compatible", "ollama")
        and os.getenv("EMBED_URL", "").startswith(("https://", "http://127.0.0.1:"))
        and os.getenv("EMBED_ENABLED") == "yes"
    )


def embed(texts):
    if not ready():
        raise ValueError()
    u = urllib.parse.urlsplit(os.environ["EMBED_URL"])
    if u.scheme != "https" and u.hostname != "127.0.0.1":
        raise ValueError()
    headers = {"Content-Type": "application/json"}
    if os.getenv("EMBED_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["EMBED_KEY"]
    for attempt in range(2):
        c = (
            http.client.HTTPSConnection
            if u.scheme == "https"
            else http.client.HTTPConnection
        )(u.hostname, u.port, timeout=10)
        try:
            c.request(
                "POST",
                u.path,
                json.dumps(dict(model=os.environ["EMBED_MODEL"], input=texts)),
                headers,
            )
            res = c.getresponse()
            if res.status in (429, 503) and not attempt:
                continue
            if res.status != 200:
                raise ValueError()
            data = json.loads(res.read(4000000))
        finally:
            c.close()
        vectors = (
            data["embeddings"]
            if os.environ["EMBED_PROVIDER"] == "ollama"
            else [
                r["embedding"] for r in sorted(data["data"], key=lambda r: r["index"])
            ]
        )
        if len(vectors) != len(texts):
            raise ValueError()
        out = []
        for v in vectors:
            if len(v) != int(os.environ["EMBED_DIM"]) or not all(
                type(x) in (int, float) and math.isfinite(x) for x in v
            ):
                raise ValueError()
            norm = math.hypot(*v)
            if not norm or not math.isfinite(norm):
                raise ValueError()
            out.append([x / norm for x in v])
        return out
