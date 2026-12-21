"""
rpa_core.Queue on the real database, on the TEST_QUEUE_NAME queue. Run with: pytest --run-db
Each test uses References with a unique prefix and deletes its items at the end.
The test queue must have no NEW items from other people during the run.
"""
import threading
from datetime import datetime

import pytest

from helpers import queue_rows
from rpa_core import Queue, QueueStatus as S

pytestmark = pytest.mark.db


def take(queue, reference, retry_count=0):
    """Adds an item and takes it (it becomes IN_PROGRESS). Checks that it took its own item."""
    queue.add_item({"test": True}, reference=reference, retry_count=retry_count)
    item = queue.get_transaction_data()
    assert item is not None and item.reference == reference, (
        f"Took another item ({item and item.reference}): the test queue must have no NEW items."
    )
    return item


# ------------------------------------------ item 4: idempotent status
def test_success_called_twice(test_queue, ref_prefix):
    item = take(test_queue, f"{ref_prefix}-ok")
    assert test_queue.set_transaction_status(item.id, S.SUCCESS) == S.SUCCESS
    assert test_queue.set_transaction_status(item.id, S.SUCCESS) == S.SUCCESS
    rows = queue_rows(test_queue, f"{ref_prefix}-ok")
    assert [r.Status for r in rows] == [S.SUCCESS]


def test_system_exception_called_twice_creates_one_retry(test_queue, ref_prefix):
    ref = f"{ref_prefix}-sys"
    item = take(test_queue, ref)
    assert test_queue.set_transaction_status(item.id, S.FAILED, "selector not found") == S.RETRIED
    assert test_queue.set_transaction_status(item.id, S.FAILED, "selector not found") == S.RETRIED
    rows = queue_rows(test_queue, ref)
    assert [(r.Status, r.RetryCount) for r in rows] == [(S.RETRIED, 0), (S.NEW, 1)]  # only ONE copy
    assert rows[0].ErrorMessage == "selector not found"


def test_business_exception_called_twice(test_queue, ref_prefix):
    ref = f"{ref_prefix}-bus"
    item = take(test_queue, ref)
    for _ in range(2):
        assert test_queue.set_transaction_status(item.id, S.FAILED, "invalid", is_business_exception=True) == S.FAILED
    assert [r.Status for r in queue_rows(test_queue, ref)] == [S.FAILED]


def test_system_exception_at_retry_limit(test_queue, ref_prefix):
    ref = f"{ref_prefix}-limit"
    item = take(test_queue, ref, retry_count=test_queue.max_retries)
    for _ in range(2):
        assert test_queue.set_transaction_status(item.id, S.FAILED, "timeout") == S.FAILED
    assert [r.Status for r in queue_rows(test_queue, ref)] == [S.FAILED]


def test_finished_item_is_not_overwritten(test_queue, ref_prefix):
    ref = f"{ref_prefix}-done"
    item = take(test_queue, ref)
    test_queue.set_transaction_status(item.id, S.SUCCESS)
    assert test_queue.set_transaction_status(item.id, S.FAILED, "late error") == S.SUCCESS
    row, = queue_rows(test_queue, ref)
    assert row.Status == S.SUCCESS and row.ErrorMessage is None


def test_unknown_item_raises(test_queue):
    with pytest.raises(ValueError, match="not found"):
        test_queue.set_transaction_status(-1, S.SUCCESS)


# ------------------------------------------ item 13: unique Reference
def test_unique_reference_is_skipped(test_queue, ref_prefix):
    ref = f"{ref_prefix}-uniq"
    assert test_queue.add_item({"n": 1}, reference=ref, skip_if_reference_exists=True) is True
    assert test_queue.add_item({"n": 2}, reference=ref, skip_if_reference_exists=True) is False
    assert len(queue_rows(test_queue, ref)) == 1


def test_concurrent_adds_of_same_reference(db_env, ref_prefix):
    ref, outcomes = f"{ref_prefix}-race", []
    barrier = threading.Barrier(4)

    def add():
        with Queue(queue_name=db_env) as queue:  # one Queue per thread
            barrier.wait()
            outcomes.append(queue.add_item({"x": 1}, reference=ref, skip_if_reference_exists=True))

    threads = [threading.Thread(target=add) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcomes) == [False, False, False, True]


def test_without_option_duplicates_still_allowed(test_queue, ref_prefix):
    """Old behaviour kept (used by Python_WhatsApp_Sender)."""
    ref = f"{ref_prefix}-old"
    assert test_queue.add_item({"y": 1}, reference=ref) is True
    assert test_queue.add_item({"y": 2}, reference=ref) is True
    assert len(queue_rows(test_queue, ref)) == 2


# ------------------------- item 14: connection and dates on the real database
def test_dates_are_datetime(test_queue, ref_prefix):
    item = take(test_queue, f"{ref_prefix}-dates")
    assert isinstance(item.created_at, datetime) and isinstance(item.started_at, datetime)
    assert item.finished_at is None
    test_queue.set_transaction_status(item.id, S.SUCCESS)


def test_reconnects_after_connection_drop(test_queue, ref_prefix):
    test_queue.add_item({"n": 1}, reference=f"{ref_prefix}-a")
    test_queue._conn.close()                     # simulates Azure dropping the connection
    with pytest.raises(Exception):
        test_queue.add_item({"n": 2}, reference=f"{ref_prefix}-b")  # no hidden retry
    assert test_queue.add_item({"n": 3}, reference=f"{ref_prefix}-c") is True  # reconnected
    refs = [r.Reference for r in queue_rows(test_queue, f"{ref_prefix}-%")]
    assert refs == [f"{ref_prefix}-a", f"{ref_prefix}-c"]
