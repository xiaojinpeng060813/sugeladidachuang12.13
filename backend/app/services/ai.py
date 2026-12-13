"""Single-turn transport with bounded context. Streaming reserved for a future adapter."""

import json, os, http.client
from urllib.parse import urlsplit
from dataclasses import dataclass


@dataclass
class Reply:
    text: str
    inputs: int | None = None
    outputs: int | None = None


class Failure(Exception):
    pass


def config():
    mode = os.getenv("AI_MODE", "mock")
    if mode == "mock":
        return ("mock", "local", "echo-v1")
    return (
        "real",
        os.getenv("AI_PROVIDER", "openai-compatible")[:40],
        os.getenv("AI_MODEL", "")[:120],
    )


def ready():
    mode, provider, model = config()
    if mode == "mock":
        return os.getenv("APP_ENV", "development") == "development"
    return bool(
        os.getenv("AI_MODE") == "real"
        and provider in {"openai-compatible", "anthropic"}
        and model
        and os.getenv("AI_KEY")
        and os.getenv("AI_BASE_URL", "").startswith("https://")
    )


def exchange(payload):
    url = urlsplit(os.environ["AI_BASE_URL"])
    anthropic = config()[1] == "anthropic"
    key = os.environ["AI_KEY"]
    headers = (
        {"x-api-key": key, "anthropic-version": "2023-06-01"}
        if anthropic
        else {"Authorization": "Bearer " + key}
    )
    client = http.client.HTTPSConnection(
        url.hostname,
        url.port,
        timeout=max(1, min(30, int(os.getenv("AI_TIMEOUT", "15")))),
    )
    try:
        client.request(
            "POST",
            url.path.rstrip("/") + ("/messages" if anthropic else "/chat/completions"),
            json.dumps(payload).encode(),
            {
                **headers,
                "Content-Type": "application/json",
            },
        )
        res = client.getresponse()
        if res.status in (429, 503):
            raise Failure("busy")
        if res.status != 200:
            raise Failure("provider")
        return json.loads(res.read(512000))
    finally:
        client.close()


def complete(messages, mode):
    if config()[0] != mode:
        raise Failure("mode_changed")
    if not ready():
        raise Failure("unconfigured")
    if mode == "mock":
        return Reply(
            "【模拟模式 · 测试回复】收到第 %d 条上下文消息。仅用于测试记录与显示。"
            % len(messages)
        )
    anthropic = config()[1] == "anthropic"
    payload = dict(messages=messages, model=config()[2])
    try:
        if anthropic:
            payload["max_tokens"] = 1024
        if os.getenv("AI_MAX_TOKENS"):
            payload["max_tokens"] = max(1, min(8192, int(os.environ["AI_MAX_TOKENS"])))
        try:
            data = exchange(payload)
        except Failure as e:
            if str(e) != "busy":
                raise
            data = exchange(payload)
        text = (
            "".join(
                block["text"] for block in data["content"] if block["type"] == "text"
            )
            if anthropic
            else data["choices"][0]["message"]["content"]
        )
        if (
            not isinstance(text, str)
            or not text.strip()
            or len(text) > 16000
            or os.environ["AI_KEY"] in text
        ):
            raise Failure("invalid_response")

        def tokens(key):
            v = (data.get("usage") or {}).get(key)
            return v if type(v) == int and 0 <= v < 2**63 else None

        if anthropic:
            return Reply(text, tokens("input_tokens"), tokens("output_tokens"))
        return Reply(text, tokens("prompt_tokens"), tokens("completion_tokens"))
    except Failure:
        raise
    except TimeoutError:
        raise Failure("timeout") from None
    except OSError:
        raise Failure("network") from None
    except Exception:
        raise Failure("invalid_response") from None
