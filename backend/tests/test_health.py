from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.database import get_db
from app.main import app


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_says_unavailable_when_the_database_does_not_answer() -> None:
    class Down:
        def execute(self, *_: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    def broken() -> Iterator[Down]:
        yield Down()

    before = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = broken
    try:
        response = TestClient(app).get("/health")
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(before)
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "error", "message": "database unavailable"}}
