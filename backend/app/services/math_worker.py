"""Translate a small expression grammar into SymPy objects without evaluation of code."""

import ast, json, sys, re

if __name__ == "__main__" and sys.platform.startswith("linux"):
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2,) * 2)
import sympy as s

x = s.Symbol("x", real=True)
OK = "verified_correct"
BAD = "inconsistency_found"
UNKNOWN = "unable_to_determine"
CONDITIONS = "insufficient_conditions"


def expression(text, op, point):
    if not re.fullmatch(r"[a-zA-Z0-9+*/^()., -]{1,140}", text):
        raise ValueError()
    source = text.replace("^", "**")
    root = ast.parse(source, mode="eval")
    if len(list(ast.walk(root))) > 70:
        raise ValueError()
    if sum(isinstance(v, ast.Pow) for v in ast.walk(root)) > 4:
        raise ValueError()

    def visit(n, depth=0):
        if depth > 10:
            raise ValueError()
        sub = lambda v: visit(v, depth + 1)
        if (
            isinstance(n, ast.Constant)
            and type(n.value) in (int, float)
            and abs(n.value) <= 10000
        ):
            literal = ast.get_source_segment(source, n)
            if not re.fullmatch(r"(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)", literal):
                raise ValueError()
            return s.Rational(literal)
        if isinstance(n, ast.Name):
            if n.id == "x":
                return x
            if n.id == "pi":
                return s.pi
            raise ArithmeticError()
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -sub(n.operand)
        if isinstance(n, ast.BinOp):
            a = sub(n.left)
            if isinstance(n.op, ast.Pow):
                if (
                    not isinstance(n.right, ast.Constant)
                    or type(n.right.value) != int
                    or not 1 <= n.right.value <= 10
                ):
                    raise ValueError()
                if any(isinstance(v, ast.Pow) for v in ast.walk(n.left)):
                    raise ValueError()
                return a**n.right.value
            b = sub(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                if b == 0 or (
                    b.has(x)
                    and not (
                        op in ("left", "right", "limit")
                        or (op == "value" and b.subs(x, point).is_zero is False)
                    )
                ):
                    raise ArithmeticError()
                return a / b
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and not n.keywords:
            if n.func.id == "piece" and len(n.args) == 3 and op == "value":
                split, a, b = map(sub, n.args)
                if split.has(x):
                    raise ArithmeticError()
                return a if point < split else b
            funcs = {"sin": s.sin, "cos": s.cos, "exp": s.exp, "abs": s.Abs}
            if n.func.id not in funcs:
                raise NotImplementedError()
            if len(n.args) == 1:
                a = sub(n.args[0])
                if n.func.id == "abs" and op in ("diff", "integral"):
                    raise ArithmeticError()
                if n.func.id == "exp" and (
                    a.has(s.exp) or (a.is_number and abs(a) > 100)
                ):
                    raise ValueError()
                return funcs[n.func.id](a)
        raise ValueError()

    return visit(root.body)


def check(d):
    op = d["op"]
    point = s.Integer(d.get("point", 0))
    a = expression(d["expr"], op, point)
    b = expression(d["answer"], "compare", point)
    if op == "diff":
        a = s.diff(a, x)
    elif op == "integral":
        if not re.search(r"\+\s*C$", d["answer_raw"]):
            return CONDITIONS
        b = s.diff(b, x)
    elif op == "value":
        if b.has(x):
            return CONDITIONS
        a = a.subs(x, point)
    elif op == "root":
        if b.has(x):
            return CONDITIONS
        a, b = a.subs(x, b), s.Integer(0)
    elif op in ("left", "right", "limit", "left_diff", "right_diff"):
        if b.has(x):
            return CONDITIONS
        if op.endswith("_diff"):
            a = (a - a.subs(x, point)) / (x - point)
        if op == "limit":
            l, r = [s.limit(a, x, point, dir=t) for t in "-+"]
            if l != r:
                return CONDITIONS
            a = l
        else:
            a = s.limit(a, x, point, dir="-" if op.startswith("left") else "+")
    elif op not in ("equal", "simplify", "solve"):
        return "unsupported_operation"
    if op == "solve":
        if not a.is_polynomial(x) or s.degree(a, x) != 1 or b.has(x):
            return UNKNOWN
        a = s.solve(a, x)[0]
    if any(v.has(s.zoo, s.nan, s.oo, -s.oo, s.Limit) for v in (a, b)):
        return UNKNOWN
    delta = s.simplify(a - b)
    if delta == 0:
        return OK
    if delta.is_zero is False or any(
        s.simplify(delta.subs(x, i)).is_zero is False for i in (0, 1, -1, 2)
    ):
        return BAD
    return UNKNOWN


def verify(d):
    try:
        ans = d["answer"]
        return check(
            dict(
                d,
                answer_raw=ans,
                answer=(
                    re.sub(r"\+\s*C$", "", ans).strip()
                    if d["op"] == "integral"
                    else ans
                ),
            )
        )
    except NotImplementedError:
        return "unsupported_operation"
    except (ArithmeticError, TypeError):
        return CONDITIONS
    except (ValueError, SyntaxError, KeyError):
        return "parse_error"
    except Exception:
        return UNKNOWN


if __name__ == "__main__":
    print(verify(json.load(sys.stdin)))
