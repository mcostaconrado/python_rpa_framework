"""rpa_core.Queue: reuso de conexão, renovação por ociosidade, descarte após erro e datas (sem banco)."""
import time
from datetime import datetime

import pytest

import rpa_core.queue as rq
from rpa_core import Queue


class FakeConnection:
    def __init__(self, registry):
        self.registry, self.closed, self.fail_next = registry, False, False

    def cursor(self):
        conn = self

        class Cursor:
            rowcount = 1

            def execute(self, sql, params=()):
                if conn.closed:
                    raise RuntimeError("Attempt to use a closed connection.")
                if conn.fail_next:
                    conn.fail_next = False
                    raise ConnectionError("Communication link failure")
                return self

            def fetchone(self):
                class Row:
                    Id, MaxRetryNumber = 2, 3
                return Row()
        return Cursor()

    def commit(self): pass
    def rollback(self): pass

    def close(self):
        self.closed = True


@pytest.fixture
def connections(monkeypatch):
    """Substitui o pyodbc.connect: cada conexão aberta fica registrada na lista."""
    opened = []
    monkeypatch.setattr(rq.pyodbc, "connect", lambda conn_str: opened.append(FakeConnection(opened)) or opened[-1])
    for key, value in {"SQL_SERVER": "s", "SQL_DATABASE": "d", "SQL_USERNAME": "u", "SQL_PASSWORD": "p"}.items():
        monkeypatch.setenv(key, value)
    return opened


def test_one_connection_reused_across_calls(connections):
    queue = Queue("TEST_Fila")                      # 1 chamada (definição da fila)
    for i in range(5):
        queue.add_item({"n": i}, reference=f"R{i}")  # + 5 chamadas
    assert len(connections) == 1


def test_idle_connection_is_replaced(connections):
    queue = Queue("TEST_Fila", idle_reconnect_seconds=0.2)
    time.sleep(0.3)
    queue.add_item({"n": 1})
    assert len(connections) == 2
    assert connections[0].closed


def test_failed_call_discards_connection_and_next_call_reconnects(connections):
    queue = Queue("TEST_Fila")
    connections[0].fail_next = True
    with pytest.raises(ConnectionError):
        queue.add_item({"n": 1})                     # sem retry escondido
    assert connections[0].closed and queue._conn is None
    queue.add_item({"n": 2})                         # reconecta sozinha
    assert len(connections) == 2


def test_close_and_with_statement(connections):
    with Queue("TEST_Fila") as queue:
        queue.add_item({"n": 1})
    assert connections[0].closed and queue._conn is None
    queue.add_item({"n": 2})                         # continua utilizável
    assert len(connections) == 2


def test_skip_if_reference_exists_requires_reference(connections):
    queue = Queue("TEST_Fila")
    with pytest.raises(ValueError, match="exige uma Reference"):
        queue.add_item({"n": 1}, skip_if_reference_exists=True)


@pytest.mark.parametrize("value, expected", [
    ("2026-12-21 19:07:54.1234567", datetime(2026, 12, 21, 19, 7, 54, 123456)),  # driver antigo
    ("2026-12-21 19:07:54", datetime(2026, 12, 21, 19, 7, 54)),
    (datetime(2026, 1, 1), datetime(2026, 1, 1)),                                # driver novo
    (None, None),
])
def test_dates_from_old_driver_become_datetime(value, expected):
    assert rq._to_datetime(value) == expected
