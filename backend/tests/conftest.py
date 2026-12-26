from os import getenv

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.models import Base
from app.db.session import get_db
from app.main import app
from app.seed import seed_demo_products


@pytest.fixture(autouse=True)
def isolated_database(monkeypatch, request, mysql_test_engine):
    engine = mysql_test_engine if mysql_test_engine is not None else create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    if mysql_test_engine is None:
        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
        Base.metadata.create_all(engine)

    with engine.connect() as connection:
        transaction = connection.begin() if mysql_test_engine is not None else None
        test_session = sessionmaker(
            bind=connection, autoflush=False, join_transaction_mode="create_savepoint",
        )

        def override_get_db():
            with test_session() as db:
                yield db

        with test_session() as db:
            seed_demo_products(db)

        monkeypatch.setattr(settings, "app_env", "development")
        monkeypatch.setattr(settings, "dev_login_enabled", True)
        app.dependency_overrides[get_db] = override_get_db
        test_client = getattr(request.module, "client", None)
        if test_client is not None:
            test_client.cookies.clear()
        try:
            yield test_session
        finally:
            if test_client is not None:
                test_client.cookies.clear()
            app.dependency_overrides.pop(get_db, None)
            if transaction is not None:
                transaction.rollback()
    if mysql_test_engine is None:
        engine.dispose()


@pytest.fixture(scope="session")
def mysql_test_engine():
    raw_url = getenv("APNA_TEST_MYSQL_URL")
    if not raw_url:
        yield None
        return
    url = make_url(raw_url)
    if url.drivername != "mysql+pymysql" or url.database != "apna_kirana_test":
        pytest.fail("Use a dedicated MySQL schema named apna_kirana_test")
    engine = create_engine(url, isolation_level="READ COMMITTED", pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()
