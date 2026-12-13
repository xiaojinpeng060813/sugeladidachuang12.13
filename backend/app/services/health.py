from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import ServiceUnavailable

from ..models import db


def check_database():
    try:
        db.session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise ServiceUnavailable() from None
