from flask import Blueprint
from ..services.health import check_database

api = Blueprint("api", __name__, url_prefix="/api")


@api.get("/health")
def health():
    check_database()
    return {"status": "ok"}


@api.after_request
def private_response(response):
    response.headers["Cache-Control"] = "no-store"
    return response
