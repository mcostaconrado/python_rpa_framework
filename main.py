"""
Equivalent to Main.xaml in the UiPath ReFramework.
Holds the State Machine: INIT -> GET_TRANSACTION -> PROCESS -> END.
"""
import logging
import sys
from enum import Enum, auto
from pathlib import Path

from framework.app_context import AppContext
from framework.exceptions import BusinessRuleException
from framework.init_all_settings import init_all_settings
from framework.init_all_applications import init_all_applications
from framework.get_transaction_data import get_transaction_data
from framework.process import process
from framework.set_transaction_status import set_transaction_status
from framework.close_all_applications import close_all_applications
from framework.kill_all_processes import kill_all_processes
from framework.take_screenshot import take_screenshots
from framework.settings_utils import env_optional, resolve_path
from framework.logger import (
    clear_transaction, set_queue, set_transaction, setup_logging, shutdown_logging,
)
from rpa_core import Queue, QueueItem

log = logging.getLogger("main")


class State(Enum):
    INIT = auto()
    GET_TRANSACTION = auto()
    PROCESS = auto()
    END = auto()


def _close_apps_safely(config: dict, apps: AppContext) -> None:
    """
    Closes the applications without ever raising an exception.
    If close_all_applications fails, forces the shutdown with kill_all_processes
    (same logic as the ReFramework: CloseAllApplications -> KillAllProcesses).
    """
    try:
        close_all_applications(config, apps)
    except Exception as e:
        log.warning("[CLOSE ERROR] %s. Forcing shutdown...", e)
        try:
            kill_all_processes(config, apps)
        except Exception:
            log.exception("[KILL ERROR]")
            apps.reset()  # make sure the next INIT starts from scratch


def _screenshot_dir(config: dict | None) -> Path:
    """Screenshot folder; read from .env if the error happened before the config was loaded."""
    if config and config.get("screenshot_dir"):
        return config["screenshot_dir"]
    return resolve_path(env_optional("SCREENSHOT_DIR", "screenshots"))


def main() -> int:
    """
    Runs the State Machine.
    Returns the exit code: 0 = normal run (job "Successful"),
    1 = run stopped by an error (job "Faulted").
    """
    # First step: logging (console, file and database), so even INIT errors are recorded.
    setup_logging()

    state = State.INIT
    config: dict | None = None
    queue: Queue | None = None
    # Live application objects (Playwright, browser, pages). Created here, once,
    # and filled in by init_all_applications at every INIT.
    apps = AppContext()
    # Item taken from the queue whose status is not set yet (None when no item is in progress)
    transaction_item: QueueItem | None = None

    consecutive_system_exceptions = 0
    exit_code = 0

    log.info("Starting Python ReFramework run...")

    try:
        while True:
            # --------------------------------------------------------------
            # STATE: INIT
            # --------------------------------------------------------------
            if state == State.INIT:
                log.info("[STATE] INIT")
                try:
                    if config is None:
                        config = init_all_settings()
                        queue = Queue(
                            queue_name=config["queue_name"],
                            worker_id=config.get("worker_id"),
                        )
                        set_queue(queue.queue_id)

                    init_all_applications(config, apps)
                    state = State.GET_TRANSACTION

                except Exception as e:
                    log.exception("[INIT ERROR] %s", e)
                    take_screenshots(apps, _screenshot_dir(config), "INIT")
                    exit_code = 1
                    state = State.END

            # --------------------------------------------------------------
            # STATE: GET TRANSACTION DATA
            # --------------------------------------------------------------
            elif state == State.GET_TRANSACTION:
                log.info("[STATE] GET TRANSACTION DATA")
                try:
                    transaction_item = get_transaction_data(queue, config)
                    if transaction_item is None:
                        log.info("No pending items in the queue. Going to END.")
                        state = State.END
                    else:
                        state = State.PROCESS

                except Exception as e:
                    log.exception("[GET TRANSACTION ERROR] %s", e)
                    exit_code = 1
                    state = State.END

            # --------------------------------------------------------------
            # STATE: PROCESS TRANSACTION
            # --------------------------------------------------------------
            elif state == State.PROCESS:
                # From here on, every log line carries the item's ID and Reference
                set_transaction(transaction_item)
                log.info("[STATE] PROCESS TRANSACTION -> ID=%s", transaction_item.id)
                business_exception = None
                system_exception = None

                # 1) Only the business logic goes in this try (equivalent to Process.xaml)
                try:
                    process(transaction_item, config, apps)
                except BusinessRuleException as e:
                    log.error("[BUSINESS EXCEPTION] %s", e)
                    business_exception = e
                except Exception as e:
                    log.exception("[SYSTEM EXCEPTION] %s", e)
                    system_exception = e
                    # Before closing the applications, while the pages still exist
                    take_screenshots(apps, _screenshot_dir(config), f"ID{transaction_item.id}")

                # 2) Record the outcome once, with its own error handling.
                #    An error here must NOT be treated as a System Exception of the item,
                #    or the item would be processed again (e.g. a message sent twice).
                try:
                    set_transaction_status(
                        queue=queue,
                        transaction_item=transaction_item,
                        config=config,
                        business_exception=business_exception,
                        system_exception=system_exception,
                    )
                except Exception as e:
                    if business_exception is not None:
                        outcome = "BusinessException"
                    elif system_exception is not None:
                        outcome = "SystemException"
                    else:
                        outcome = "Success"
                    log.exception(
                        "[SET TRANSACTION STATUS ERROR] ID=%s | Ref=%s | Actual outcome=%s | %s",
                        transaction_item.id, transaction_item.reference, outcome, e,
                    )
                    # transaction_item stays set: the finally block logs that it was
                    # left IN_PROGRESS and needs manual review.
                    exit_code = 1
                    state = State.END
                    continue

                # Status set: no item is in progress anymore
                transaction_item = None
                clear_transaction()

                # 3) Choose the next state from the outcome of process()
                if system_exception is not None:
                    consecutive_system_exceptions += 1

                    if consecutive_system_exceptions >= config["max_consecutive_system_exceptions"]:
                        log.error("Consecutive System Exceptions limit reached. Going to END.")
                        exit_code = 1
                        state = State.END  # the finally block closes the applications
                    else:
                        _close_apps_safely(config, apps)
                        state = State.INIT
                else:
                    consecutive_system_exceptions = 0
                    state = State.GET_TRANSACTION

            # --------------------------------------------------------------
            # STATE: END PROCESS
            # --------------------------------------------------------------
            elif state == State.END:
                log.info("[STATE] END PROCESS")
                break

    except KeyboardInterrupt:
        # Ctrl+C / stop signal: not a subclass of Exception, so it needs its own block
        log.warning("[INTERRUPTED] Run stopped by the user.")
        exit_code = 1

    except Exception as e:
        # Any error not handled inside the State Machine
        log.exception("[UNEXPECTED ERROR] %s: %s", type(e).__name__, e)
        exit_code = 1

    finally:
        # Always runs: normal end, unexpected error or Ctrl+C.
        # The log call has its own try: a failure there must not prevent closing the applications.
        try:
            if transaction_item is not None:
                # The item was taken but its status was never set. It stays IN_PROGRESS
                # on purpose (like a "Killed" job in Orchestrator): marking it as a
                # System Exception would trigger a retry and could repeat the action (e.g. a message).
                log.warning(
                    "[WARNING] Item ID=%s | Ref=%s was left IN_PROGRESS and needs manual review.",
                    transaction_item.id, transaction_item.reference,
                )
        except Exception as e:
            log.error("[LOG ERROR] %s", e)
        clear_transaction()
        _close_apps_safely(config or {}, apps)
        if queue is not None:
            queue.close()  # closes the database connection (never raises)
        log.info("Run finished (exit code %s).", exit_code)
        # Last: write pending logs (database included) and close the outputs.
        shutdown_logging()

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
