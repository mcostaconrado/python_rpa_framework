"""
Example robot tests. Replace them with tests for your own process / end_process / dispatcher.

    from framework_core.testing import make_item, run_robot, FakeQueue
"""
from framework_core import ItemOutcome, QueueStatus
from framework_core.testing import make_item, run_robot

from dispatcher import build_queue_item
from end_process import end_process
from process import process


def fake_init_all_applications(config, apps):
    """Opens nothing: process() of the template uses no system."""


def test_process_one_item():
    process(make_item({"cpf": "123"}), config={}, apps=None)


def test_whole_run_with_a_fake_queue():
    result = run_robot(fake_init_all_applications, process, end_process,
                       items=[{"cpf": "1"}, {"cpf": "2"}])
    assert result.exit_code == 0
    assert [i.outcome for i in result.summary.items] == [ItemOutcome.SUCCESS, ItemOutcome.SUCCESS]
    assert set(result.queue.statuses().values()) == {QueueStatus.SUCCESS}
    assert "[EndProcess] Run summary" in result.log


def test_build_queue_item():
    payload, reference, priority = build_queue_item({"reference": 123.0, "name": "Ana"})
    assert payload == {"name": "Ana"} and reference == "123" and priority == 1
