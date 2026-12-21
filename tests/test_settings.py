"""Settings: init_all_settings, settings_utils and the database connection (no database)."""
import pytest

import framework.init_all_settings as settings
from framework.settings_utils import PROJECT_ROOT, env_bool, resolve_path
from rpa_core import build_connection_string

KEYS = ["QUEUE_NAME", "WORKER_ID", "MAX_CONSECUTIVE_SYSTEM_EXCEPTIONS",
        "STATUS_UPDATE_ATTEMPTS", "STATUS_UPDATE_WAIT_SECONDS", "SCREENSHOT_DIR"]


@pytest.fixture
def env(monkeypatch):
    """Clean environment: no .env and none of the framework variables. Returns a setter."""
    monkeypatch.setattr(settings, "load_dotenv", lambda *a, **k: None)
    for key in KEYS:
        monkeypatch.delenv(key, raising=False)

    def set_vars(**values):
        for key, value in values.items():
            monkeypatch.setenv(key, value)
    return set_vars


def test_defaults_with_only_queue_name(env):
    env(QUEUE_NAME="Queue_X")
    config = settings.init_all_settings()
    assert config["queue_name"] == "Queue_X"
    assert config["worker_id"] is None
    assert config["max_consecutive_system_exceptions"] == 3
    assert config["status_update_attempts"] == 3
    assert config["status_update_wait_seconds"] == 2
    assert config["screenshot_dir"] == PROJECT_ROOT / "screenshots"
    assert "max_retry_number" not in config  # comes from the database (the queue's MaxRetryNumber)


@pytest.mark.parametrize("value", [None, "  ", "INSERT_HERE_QUEUE_NAME"])
def test_queue_name_missing_empty_or_placeholder(env, value):
    if value is not None:
        env(QUEUE_NAME=value)
    with pytest.raises(ValueError, match="'QUEUE_NAME' is not set"):
        settings.init_all_settings()


@pytest.mark.parametrize("name, value, message", [
    ("MAX_CONSECUTIVE_SYSTEM_EXCEPTIONS", "abc", "must be a whole number"),
    ("STATUS_UPDATE_ATTEMPTS", "0", "must be at least 1"),
    ("STATUS_UPDATE_WAIT_SECONDS", "-1", "must be at least 0"),
    ("STATUS_UPDATE_WAIT_SECONDS", "x", "must be a number"),
])
def test_invalid_numbers_name_the_setting(env, name, value, message):
    env(QUEUE_NAME="Queue_X", **{name: value})
    with pytest.raises(ValueError, match=f"'{name}' {message}"):
        settings.init_all_settings()


def test_comma_decimal_spaces_and_empty_worker_id(env):
    env(QUEUE_NAME="Queue_X", STATUS_UPDATE_WAIT_SECONDS=" 1,5 ", WORKER_ID="")
    config = settings.init_all_settings()
    assert config["status_update_wait_seconds"] == 1.5
    assert config["worker_id"] is None


@pytest.mark.parametrize("value, expected", [("true", True), ("YES", True), ("0", False), ("no", False)])
def test_env_bool(monkeypatch, value, expected):
    monkeypatch.setenv("X_BOOL", value)
    assert env_bool("X_BOOL", default=None) is expected


def test_env_bool_invalid(monkeypatch):
    monkeypatch.setenv("X_BOOL", "maybe")
    with pytest.raises(ValueError, match="true or false"):
        env_bool("X_BOOL", default=True)


def test_relative_paths_resolve_from_project_root(tmp_path):
    """A scheduler may start the robot in C:\\Windows\\System32: relative paths don't depend on that."""
    assert resolve_path("logs") == PROJECT_ROOT / "logs"
    assert resolve_path(str(tmp_path)) == tmp_path


# --------------------------------------------- items 1 and 2: connection
@pytest.fixture
def sql_env(monkeypatch):
    values = {"SQL_SERVER": "srv.example.net", "SQL_DATABASE": "db", "SQL_USERNAME": "user",
              "SQL_PASSWORD": "secret", "SQL_DRIVER": "ODBC Driver 18 for SQL Server"}
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    return monkeypatch


def test_connection_string_comes_from_env(sql_env):
    conn_str = build_connection_string()
    assert "SERVER=srv.example.net,1433;" in conn_str
    assert "DATABASE=db;" in conn_str and "UID=user;" in conn_str and "PWD=secret;" in conn_str
    assert "DRIVER={ODBC Driver 18 for SQL Server};" in conn_str


@pytest.mark.parametrize("missing", ["SQL_SERVER", "SQL_DATABASE", "SQL_USERNAME", "SQL_PASSWORD"])
def test_missing_sql_setting_fails_clearly(sql_env, missing):
    """Item 1: with no password (or other value) in .env, there is no value hidden in the code."""
    sql_env.delenv(missing)
    with pytest.raises(ValueError, match=f"'{missing}' not found"):
        build_connection_string()


def test_no_credentials_in_source_code():
    """Item 1: no hard-coded server/user/password in the rpa_core code."""
    import rpa_core
    from pathlib import Path
    source = "".join(p.read_text(encoding="utf-8") for p in Path(rpa_core.__file__).parent.glob("*.py"))
    assert "database.windows.net" not in source
    assert 'getenv("SQL_PASSWORD",' not in source
