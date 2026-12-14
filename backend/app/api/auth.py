import secrets, hashlib, re, click
from datetime import timedelta
from flask import request, abort, g
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.exc import IntegrityError
from . import api
from ..models import db, Login, Account, Audit, now

ROLES = {"student", "admin", "teacher", "researcher"}


def body(*fields):
    data = request.get_json()
    if type(data) != dict or data.keys() - set(fields):
        abort(400)
    return data


def string(value, limit, optional=False):
    if (
        not isinstance(value, str)
        or len(value) > limit
        or (not optional and not value.strip())
        or "\0" in value
    ):
        abort(400)
    return value.strip()


def commit():
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409)


def listing(query, serialize):
    try:
        page = int(request.args.get("page", 1))
    except ValueError:
        abort(400)
    if not 1 <= page <= 100000:
        abort(400)
    rows = query.limit(21).offset((page - 1) * 20).all()
    return dict(items=[serialize(x) for x in rows[:20]], more=len(rows) > 20)


def require(*roles):
    if not set(g.user.roles).intersection(roles):
        abort(403)


@api.before_request
def authenticate():
    if request.endpoint in {"api.health", "api.register", "api.login"}:
        return
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        abort(401)
    g.login = Login.query.filter_by(
        digest=hashlib.sha256(auth[7:].encode()).hexdigest()
    ).first()
    if not g.login or g.login.expires <= now():
        abort(401)
    g.user = db.session.get(Account, g.login.account_id)
    if not g.user.active:
        abort(401)
    from .assessments import restrict

    restrict()


def credentials(username, password):
    if not re.fullmatch("[a-zA-Z0-9_]{3,32}", string(username, 32)):
        abort(400)
    string(password, 128)
    if (
        len(password) < 8
        or not any(c.isalpha() for c in password)
        or not any(c.isdigit() for c in password)
    ):
        abort(400)
    return username.strip().lower()


@api.post("/register")
def register():
    d = body("username", "password", "name")
    username = credentials(d.get("username"), d.get("password"))
    user = Account(
        username=username,
        name=string(d.get("name", username), 40),
        password_hash=generate_password_hash(d["password"]),
    )
    db.session.add(user)
    commit()
    return user.public(), 201


@api.post("/login")
def login():
    d = body("username", "password")
    user = Account.query.filter_by(
        username=string(d.get("username"), 32).lower()
    ).first()
    string(d.get("password"), 128)
    if (
        not user
        or not check_password_hash(user.password_hash, d["password"])
        or not user.active
    ):
        abort(401)
    token = secrets.token_urlsafe(32)
    db.session.add(
        Login(
            account_id=user.id,
            digest=hashlib.sha256(token.encode()).hexdigest(),
            expires=now() + timedelta(hours=8),
        )
    )
    commit()
    return dict(user=user.public(), token=token)


@api.post("/logout")
def logout():
    db.session.delete(g.login)
    commit()
    return dict(ok=True)


@api.route("/me", methods=["GET", "PATCH"])
def me():
    if request.method == "PATCH":
        g.user.name = string(body("name").get("name"), 40)
        commit()
    return g.user.public()


@api.get("/users")
def users():
    require("admin")
    return listing(Account.query.order_by(Account.id), Account.public)


@api.patch("/users/<int:uid>")
def manage(uid):
    require("admin")
    if uid == g.user.id:
        abort(403)
    u = db.get_or_404(Account, uid)
    d = body("roles", "active")
    roles = d.get("roles", u.roles)
    if (
        not roles
        or type(roles) != list
        or not all(type(r) == str and r in ROLES for r in roles)
        or type(d.get("active", True)) != bool
    ):
        abort(400)
    u.roles = sorted(set(roles))
    u.active = d.get("active", u.active)
    Login.query.filter_by(account_id=uid).delete()
    db.session.add(Audit(actor=g.user.id, target=uid, action=d))
    commit()
    return u.public()


from flask.cli import with_appcontext


@click.command("init-admin")
@click.argument("username")
@click.password_option()
@with_appcontext
def init_admin(username, password):
    try:
        username = credentials(username, password)
    except Exception:
        raise click.ClickException(
            "账号 3–32 位英文数字下划线，密码 8–128 位含字母数字"
        )
    if Account.query.filter_by(username=username).first():
        raise click.ClickException("账号已存在")
    db.session.add(
        Account(
            username=username,
            name=username,
            roles=["admin"],
            password_hash=generate_password_hash(password),
        )
    )
    commit()
