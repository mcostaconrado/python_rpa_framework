import logging

from dotenv import load_dotenv

from framework.settings_utils import (
    env_float, env_int, env_optional, env_required, resolve_path,
)

log = logging.getLogger(__name__)


def init_all_settings() -> dict:
    """
    Equivalent to InitAllSettings.xaml.
    Loads environment variables and the framework's general settings.
    Fails right at INIT, with a clear message, if a setting is missing or invalid.

    The logging settings (LOG_*, PROCESS_NAME, RETENTION_DAYS) are read by
    framework/logger.py, which is set up before INIT.
    """
    load_dotenv()

    config = {
        "queue_name": env_required("QUEUE_NAME"),
        "worker_id": env_optional("WORKER_ID"),
        # The retry limit is NOT here: it comes from the queue's MaxRetryNumber in
        # dbo.QueueDefinitions (as in Orchestrator, where it is set on the queue).
        "max_consecutive_system_exceptions": env_int(
            "MAX_CONSECUTIVE_SYSTEM_EXCEPTIONS", default=3, minimum=1
        ),
        "status_update_attempts": env_int("STATUS_UPDATE_ATTEMPTS", default=3, minimum=1),
        "status_update_wait_seconds": env_float("STATUS_UPDATE_WAIT_SECONDS", default=2, minimum=0),
        "screenshot_dir": resolve_path(env_optional("SCREENSHOT_DIR", "screenshots")),
    }

    log.info("[InitAllSettings] Settings loaded.")
    return config
