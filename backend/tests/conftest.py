import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.models import Base
from app.db.session import get_db
from app.main import app
from app.seed import seed_demo_products


@pytest.fixture(autouse=True)
def isolated_database(monkeypatch, request):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    with test_session() as db:
        seed_demo_products(db)

    monkeypatch.setattr(settings, "dev_login_enabled", True)
    app.dependency_overrides[get_db] = override_get_db
    test_client = getattr(request.module, "client", None)
    if test_client is not None:
        test_client.cookies.clear()
    yield
    if test_client is not None:
        test_client.cookies.clear()
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()
