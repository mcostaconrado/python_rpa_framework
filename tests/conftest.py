"""
Robot tests: only this robot's own logic. The engine (state machine, queue, logging) is tested
in framework_core and python_rpa_core.

- Unit tests (default): no database, browser or .env.
- Add @pytest.mark.browser tests for the robot's pages (run with --run-browser).
"""
import os

import pytest

ROBOT_VARS_PREFIXES = ("SQL_",)
FRAMEWORK_VARS = ("QUEUE_NAME", "LOG_TO_DATABASE", "LOG_DIR", "SCREENSHOT_DIR", "PROCESS_NAME")


def pytest_addoption(parser):
    parser.addoption("--run-browser", action="store_true", help="run the tests that use Edge")


def pytest_collection_modifyitems(config, items):
    skip_browser = pytest.mark.skip(reason="browser test: use --run-browser")
    for item in items:
        if "browser" in item.keywords and not config.getoption("--run-browser"):
            item.add_marker(skip_browser)


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch):
    """Tests never use the machine's .env values (and never the real database)."""
    for key in list(os.environ):
        if key.startswith(ROBOT_VARS_PREFIXES) or key in FRAMEWORK_VARS:
            monkeypatch.delenv(key)
