import pytest
from sqlalchemy.exc import SQLAlchemyError
from app import create_app, db


@pytest.fixture
def client():
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"}).test_client()


def test_health(client):
    assert client.get("/api/health").json == {"status": "ok"}


def test_errors(client):
    assert client.get("/api/missing").json == {"error": "Not Found"}
    assert client.post("/api/health").status_code == 405


@pytest.mark.parametrize("error,status", [(SQLAlchemyError, 503), (ValueError, 500)])
def test_failure(client, monkeypatch, error, status):
    def fail(*args):
        raise error("private-detail")
    monkeypatch.setattr(db.session, "execute", fail)
    response = client.get("/api/health")
    assert response.status_code == status and "private-detail" not in response.text
