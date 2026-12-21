"""rpa_core.SqlLogHandler with a fake database: batches, database down and back, order, limits."""
import logging
import time
import uuid

import pytest

from rpa_core import SqlLogHandler
from rpa_core.sql_log_handler import _COLUMNS


class FakeDB:
    """Keeps the inserted rows; `down=True` makes every call fail."""
    def __init__(self):
        self.rows, self.deletes, self.down, self.connects, self.last_batch = [], [], False, 0, 0

    def connect(self, conn_str):
        self.connects += 1
        if self.down:
            raise ConnectionError("Login timeout expired")
        db = self

        class Cursor:
            def execute(self, sql, params):
                if db.down:
                    raise ConnectionError("connection lost")
                if sql.startswith("INSERT"):
                    n = len(_COLUMNS)
                    db.rows += [dict(zip(_COLUMNS, params[i:i + n])) for i in range(0, len(params), n)]
                    db.last_batch = len(params) // n
                elif sql.startswith("DELETE"):
                    db.deletes.append(params)

        class Conn:
            def cursor(self): return Cursor()
            def commit(self): pass
            def close(self): pass
        return Conn()


@pytest.fixture
def make_logger():
    handlers = []

    def make(db, **kwargs):
        logger = logging.getLogger(f"test_sql_{uuid.uuid4().hex[:8]}")
        logger.propagate = False
        logger.setLevel(logging.DEBUG)
        handler = SqlLogHandler("conn", uuid.uuid4(), "Test_Robot", worker_id="W1",
                                connect=db.connect, flush_interval_seconds=0.2, **kwargs)
        logger.addHandler(handler)
        handlers.append(handler)
        return logger, handler

    yield make
    for handler in handlers:
        handler.close()


def wait_until(condition, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False


def test_fields_context_and_stack_trace(make_logger):
    db = FakeDB()
    logger, handler = make_logger(db, retention_days=30)
    logger.info("hello %s", "world", extra={"queue_id": 2, "queue_item_id": 123, "reference": "WIID-1"})
    try:
        1 / 0
    except ZeroDivisionError:
        logger.exception("boom")
    handler.close()

    first, second = db.rows
    assert first["Message"] == "hello world" and first["Level"] == "INFO"
    assert (first["QueueId"], first["QueueItemId"], first["Reference"]) == (2, 123, "WIID-1")
    assert first["ProcessName"] == "Test_Robot" and first["WorkerId"] == "W1"
    assert "ZeroDivisionError" in second["Exception"]
    assert second["QueueItemId"] is None
    assert db.deletes == [("Test_Robot", 30)]  # retention ran once


def test_logging_is_instant_even_with_database_down(make_logger, capsys):
    db = FakeDB()
    db.down = True
    logger, handler = make_logger(db)
    start = time.perf_counter()
    for i in range(500):
        logger.info("line %d", i)
    elapsed = time.perf_counter() - start
    handler.close()  # inside the test, so the database-down warning doesn't leak into the output
    capsys.readouterr()
    assert elapsed < 0.5


def test_outage_and_recovery_keep_everything_in_order(make_logger, capsys):
    db = FakeDB()
    db.down = True
    logger, handler = make_logger(db)
    for i in range(500):
        logger.info("line %d", i)
    time.sleep(0.6)  # some attempts fail
    db.down = False
    assert wait_until(lambda: len(db.rows) == 500)
    handler.close()

    assert [r["Message"] for r in db.rows] == [f"line {i}" for i in range(500)]
    assert db.last_batch <= 50
    stderr = capsys.readouterr().err
    assert stderr.count("Failed to write logs to the database") == 1  # one warning per outage, not per attempt
    assert "has resumed" in stderr


def test_buffer_limit_drops_oldest(make_logger, capsys):
    db = FakeDB()
    db.down = True
    logger, handler = make_logger(db, max_buffer=100)
    for i in range(250):
        logger.info("line %d", i)
    time.sleep(0.4)
    db.down = False
    assert wait_until(lambda: len(db.rows) == 100)
    handler.close()

    messages = [r["Message"] for r in db.rows]
    assert messages[0] == "line 150" and messages[-1] == "line 249"
    assert "dropped" in capsys.readouterr().err


def test_close_writes_pending_lines(make_logger):
    db = FakeDB()
    logger, handler = make_logger(db, batch_size=1000)
    handler._flush_interval = 60  # the thread would not write on its own
    for i in range(3):
        logger.info("pending %d", i)
    handler.close()
    assert len(db.rows) == 3


def test_close_is_fast_when_database_is_down(make_logger, capsys):
    db = FakeDB()
    db.down = True
    logger, handler = make_logger(db)
    logger.info("x")
    time.sleep(0.5)
    attempts = db.connects
    start = time.perf_counter()
    handler.close()
    assert time.perf_counter() - start < 1.0
    assert db.connects == attempts  # no extra attempt at shutdown
    assert "were not written to the database at shutdown" in capsys.readouterr().err
