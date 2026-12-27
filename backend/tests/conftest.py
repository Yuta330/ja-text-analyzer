import pytest
from sqlalchemy import create_engine, event

from app import db, storage, worker


@pytest.fixture
def stack(tmp_path, monkeypatch):
    """MySQLの代わりにSQLite、キューの代わりに投入されたIDの一覧を使う。"""
    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    locks = set()

    def get_lock(name, _timeout):
        if name in locks:
            return 0
        locks.add(name)
        return 1

    @event.listens_for(engine, "connect")
    def add_mysql_functions(connection, _record):
        connection.create_function("get_lock", 2, get_lock)
        connection.create_function("release_lock", 1, locks.discard)

    db.Base.metadata.create_all(engine)
    db.Session.configure(bind=engine)
    monkeypatch.setattr(storage, "FILES_DIR", tmp_path)
    queue = []
    monkeypatch.setattr(worker, "enqueue", queue.append)
    yield queue
    db.Session.configure(bind=db.engine)
    engine.dispose()
