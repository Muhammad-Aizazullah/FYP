class FakeDatabaseSession:
    def __init__(self, should_fail=False):
        self.should_fail = should_fail

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute(self, _statement):
        if self.should_fail:
            raise RuntimeError("Database unavailable")
        return 1


def test_readiness_reports_database_and_storage_ready(
    test_environment,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.main.SessionLocal",
        lambda: FakeDatabaseSession(),
    )
    monkeypatch.setattr(
        "app.main.get_storage_path",
        lambda: tmp_path,
    )

    response = test_environment["client"].get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {
            "database": "ok",
            "storage": "writable",
        },
    }


def test_readiness_returns_service_unavailable_when_database_is_down(
    test_environment,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.main.SessionLocal",
        lambda: FakeDatabaseSession(should_fail=True),
    )
    monkeypatch.setattr(
        "app.main.get_storage_path",
        lambda: tmp_path,
    )

    response = test_environment["client"].get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"]["database"] == "unavailable"
    assert response.json()["checks"]["storage"] == "writable"


def test_readiness_returns_service_unavailable_when_storage_is_not_writable(
    test_environment,
    tmp_path,
    monkeypatch,
):
    storage_file = tmp_path / "not-a-directory"
    storage_file.write_text("not a directory", encoding="utf-8")

    monkeypatch.setattr(
        "app.main.SessionLocal",
        lambda: FakeDatabaseSession(),
    )
    monkeypatch.setattr(
        "app.main.get_storage_path",
        lambda: storage_file,
    )

    response = test_environment["client"].get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"]["database"] == "ok"
    assert response.json()["checks"]["storage"] == "unavailable"
