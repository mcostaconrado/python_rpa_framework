"""
Shared test setup.

- Unit tests (default): need no database, browser or .env.
- @pytest.mark.browser: need Edge. Run only with --run-browser.
- @pytest.mark.db: need the database (.env) and a TEST_QUEUE_NAME starting with "TEST_".
  Run only with --run-db.
"""
import os
import sys
import uuid
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


# -------------------------------------------------------------- options
def pytest_addoption(parser):
    parser.addoption("--run-browser", action="store_true", help="run the tests that use Edge")
    parser.addoption("--run-db", action="store_true", help="run the tests that use the database")


def pytest_collection_modifyitems(config, items):
    skip_browser = pytest.mark.skip(reason="browser test: use --run-browser")
    skip_db = pytest.mark.skip(reason="database test: use --run-db")
    for item in items:
        if "browser" in item.keywords and not config.getoption("--run-browser"):
            item.add_marker(skip_browser)
        if "db" in item.keywords and not config.getoption("--run-db"):
            item.add_marker(skip_db)


# ----------------------------------------------------- general isolation
@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """
    Every test: logs and screenshots in a temporary folder, no database logging,
    a fixed process name. At the end, closes any log outputs left open.
    """
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("SCREENSHOT_DIR", str(tmp_path / "screenshots"))
    monkeypatch.setenv("LOG_TO_DATABASE", "false")
    monkeypatch.setenv("PROCESS_NAME", "Test_Robot")
    # Tests don't read the local .env (same result on any machine).
    # The @db tests load .env explicitly (db_env fixture).
    import framework.logger
    monkeypatch.setattr(framework.logger, "load_dotenv", lambda *a, **k: None)
    yield tmp_path
    from framework.logger import shutdown_logging
    shutdown_logging()


# --------------------------------------------------------- common fakes
@pytest.fixture
def run_main(monkeypatch, capsys):
    """
    Runs main.main() with fakes in place of the queue and the framework steps.
    Returns a function: run(**options) -> (exit_code, calls, console_output).

    Options:
      items            list of items the queue returns (default: [Item(1), Item(2)])
      process_fn       function(item) that simulates Process (default: success)
      status_fails     set_transaction_status always fails
      close_fails      close_all_applications always fails
      max_consecutive  consecutive System Exceptions limit
      init_fn          function(config, apps) in place of init_all_applications
      settings         extra dict for the config
    """
    import main
    from helpers import FakeQueue, Item

    def run(items=None, process_fn=lambda item: None, status_fails=False, close_fails=False,
            max_consecutive=3, init_fn=None, settings=None):
        calls = {"process": 0, "status": [], "close": 0, "kill": 0, "init_apps": 0}
        pending = list(items if items is not None else [Item(1), Item(2)])

        def fake_init_apps(config, apps):
            calls["init_apps"] += 1
            if init_fn:
                init_fn(config, apps)

        def fake_process(item, config, apps):
            calls["process"] += 1
            process_fn(item)

        def fake_status(queue, transaction_item, config, business_exception, system_exception):
            kind = "B" if business_exception else "S" if system_exception else "OK"
            calls["status"].append((transaction_item.id, kind))
            if status_fails:
                raise ConnectionError("database connection lost")

        def fake_close(config, apps):
            calls["close"] += 1
            if close_fails:
                raise RuntimeError("browser not responding")
            if not apps.is_empty():
                from framework.close_all_applications import close_all_applications
                close_all_applications(config, apps)

        def fake_kill(config, apps):
            calls["kill"] += 1
            # If a real browser is open (@browser tests), really end it
            from framework.kill_all_processes import kill_all_processes
            kill_all_processes(config, apps)

        config = {"queue_name": "q", "max_consecutive_system_exceptions": max_consecutive,
                  "screenshot_dir": Path(os.environ["SCREENSHOT_DIR"])}
        config.update(settings or {})

        monkeypatch.setattr(main, "Queue", FakeQueue)
        monkeypatch.setattr(main, "init_all_settings", lambda: dict(config))
        monkeypatch.setattr(main, "init_all_applications", fake_init_apps)
        monkeypatch.setattr(main, "get_transaction_data", lambda q, c: pending.pop(0) if pending else None)
        monkeypatch.setattr(main, "process", fake_process)
        monkeypatch.setattr(main, "set_transaction_status", fake_status)
        monkeypatch.setattr(main, "close_all_applications", fake_close)
        monkeypatch.setattr(main, "kill_all_processes", fake_kill)

        capsys.readouterr()  # discard earlier output
        code = main.main()
        return code, calls, capsys.readouterr().out

    return run


# ------------------------------------------------------------- database
@pytest.fixture(scope="session")
def db_env():
    """Loads the project's .env and validates the test queue. Only for @db tests."""
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
    name = os.getenv("TEST_QUEUE_NAME", "").strip()
    if not name:
        pytest.skip("set TEST_QUEUE_NAME (in .env or in the environment) to run the database tests")
    if not name.startswith("TEST_"):
        pytest.fail(f"TEST_QUEUE_NAME='{name}' must start with 'TEST_' (protection against real queues)")
    return name


@pytest.fixture
def test_queue(db_env):
    """Real Queue on the test queue. Closes the connection at the end."""
    from rpa_core import Queue
    queue = Queue(queue_name=db_env, worker_id="pytest")
    yield queue
    queue.close()


@pytest.fixture
def ref_prefix(db_env):
    """
    Unique Reference prefix for the test. At the end, deletes every item with this
    prefix from the test queue (even if the test fails).
    """
    import pyodbc
    from rpa_core import Queue
    prefix = f"PYTEST-{uuid.uuid4().hex[:8]}"
    yield prefix
    with Queue(queue_name=db_env) as queue, pyodbc.connect(queue.conn_str) as conn:
        conn.cursor().execute(
            "DELETE FROM dbo.QueueItems WHERE QueueId = ? AND Reference LIKE ?",
            (queue.queue_id, f"{prefix}%"),
        )
        conn.commit()
