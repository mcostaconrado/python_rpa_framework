"""framework/set_transaction_status.py: argumentos corretos e novas tentativas (sem banco)."""
import pytest

import framework.set_transaction_status as sts
from framework.exceptions import BusinessRuleException
from helpers import Item
from rpa_core import QueueStatus

CONFIG = {"status_update_attempts": 3, "status_update_wait_seconds": 2}


class FlakyQueue:
    """Falha nas primeiras `fail_times` chamadas, depois retorna `result`."""
    def __init__(self, fail_times=0, result=QueueStatus.SUCCESS):
        self.fail_times, self.result, self.calls = fail_times, result, []

    def set_transaction_status(self, item_id, status, error_message=None, is_business_exception=False):
        self.calls.append((item_id, status, error_message, is_business_exception))
        if len(self.calls) <= self.fail_times:
            raise ConnectionError("connection lost")
        return self.result


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    waits = []
    monkeypatch.setattr(sts.time, "sleep", waits.append)
    return waits


def test_retries_until_success(no_sleep):
    queue = FlakyQueue(fail_times=2)
    sts.set_transaction_status(queue, Item(7), CONFIG)
    assert len(queue.calls) == 3
    assert no_sleep == [2, 4]  # espera crescente: 2s, depois 4s


def test_raises_after_last_attempt():
    queue = FlakyQueue(fail_times=99)
    with pytest.raises(ConnectionError):
        sts.set_transaction_status(queue, Item(7), CONFIG)
    assert len(queue.calls) == 3


@pytest.mark.parametrize("kwargs, expected", [
    ({}, (7, QueueStatus.SUCCESS, None, False)),
    ({"business_exception": BusinessRuleException("bad cpf")}, (7, QueueStatus.FAILED, "bad cpf", True)),
    ({"system_exception": RuntimeError("timeout")}, (7, QueueStatus.FAILED, "timeout", False)),
])
def test_arguments_sent_to_queue(kwargs, expected):
    queue = FlakyQueue()
    sts.set_transaction_status(queue, Item(7), CONFIG, **kwargs)
    assert queue.calls == [expected]


def test_defaults_when_config_keys_missing():
    queue = FlakyQueue(fail_times=1)
    sts.set_transaction_status(queue, Item(7), {})
    assert len(queue.calls) == 2
