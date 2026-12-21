"""dispatcher.py with a fake queue (no database): payload, invalid rows, skipped items, exit code."""
import pytest

import dispatcher


class RecordingQueue:
    """Fake queue: keeps the items and skips repeated References (like skip_if_reference_exists)."""
    instances = []

    def __init__(self, **kwargs):
        self.queue_id, self.items, self.closed = 1, [], False
        RecordingQueue.instances.append(self)

    def add_item(self, payload, reference, priority, skip_if_reference_exists):
        assert skip_if_reference_exists is True
        if any(ref == reference for _, ref, _ in self.items):
            return False
        self.items.append((payload, reference, priority))
        return True

    def close(self):
        self.closed = True


@pytest.fixture
def run_dispatcher(monkeypatch, capsys):
    RecordingQueue.instances = []
    monkeypatch.setattr(dispatcher, "Queue", RecordingQueue)
    monkeypatch.setattr(dispatcher, "init_all_settings", lambda: {"queue_name": "TEST_Queue"})

    def run(rows):
        monkeypatch.setattr(dispatcher, "get_source_data", lambda config: rows)
        capsys.readouterr()
        code = dispatcher.main()
        return code, RecordingQueue.instances[-1], capsys.readouterr().out
    return run


def test_build_queue_item_default():
    payload, reference, priority = dispatcher.build_queue_item(
        {"reference": " P-1 ", "name": "Ana", "priority": "2"})
    assert payload == {"name": "Ana"}       # reference/priority don't go into the payload
    assert reference == "P-1" and priority == 2


@pytest.mark.parametrize("row", [{"name": "no ref"}, {"reference": "  "}, {"reference": None}])
def test_build_queue_item_requires_reference(row):
    with pytest.raises(ValueError, match="no 'reference'"):
        dispatcher.build_queue_item(row)


def test_valid_and_invalid_rows(run_dispatcher):
    code, queue, log = run_dispatcher([
        {"reference": "A", "message": "Hello A"},
        {"name": "no reference"},
        {"reference": "B", "message": "Hello B"},
    ])
    assert code == 1                                   # one row failed
    assert [ref for _, ref, _ in queue.items] == ["A", "B"]
    assert queue.items[0][0] == {"message": "Hello A"}  # structured payload
    assert "Row 2: failed to add item" in log
    assert "added=2 | skipped=0 | failed=1" in log
    assert queue.closed


def test_repeated_reference_is_skipped(run_dispatcher):
    code, queue, log = run_dispatcher([{"reference": "A"}, {"reference": "A"}])
    assert code == 0
    assert len(queue.items) == 1
    assert "added=1 | skipped=1 | failed=0" in log


def test_dispatcher_logs_under_its_own_process_name(run_dispatcher):
    _, _, log = run_dispatcher([])
    assert "Process=Test_Robot_Dispatcher" in log


def test_settings_error_gives_exit_code_1(run_dispatcher, monkeypatch):
    def broken_settings():
        raise ValueError("Required setting 'QUEUE_NAME' is not set in .env.")
    monkeypatch.setattr(dispatcher, "init_all_settings", broken_settings)
    monkeypatch.setattr(dispatcher, "get_source_data", lambda config: [])
    assert dispatcher.main() == 1
