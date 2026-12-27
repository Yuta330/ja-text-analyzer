import pytest
from sqlalchemy import create_engine

from app import db, storage, worker


@pytest.fixture
def stack(tmp_path, monkeypatch):
    """MySQLの代わりにSQLite、キューの代わりに投入されたIDの一覧を使う。"""
    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    db.Base.metadata.create_all(engine)
    db.Session.configure(bind=engine)
    monkeypatch.setattr(storage, "FILES_DIR", tmp_path)
    queue = []
    monkeypatch.setattr(worker, "enqueue", queue.append)
    yield queue
    db.Session.configure(bind=db.engine)
    engine.dispose()
