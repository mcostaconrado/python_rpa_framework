import logging

from framework.app_context import AppContext

log = logging.getLogger(__name__)


def kill_all_processes(config: dict, apps: AppContext) -> None:
    """
    Equivalent to KillAllProcesses.xaml.
    Called when close_all_applications fails.

    Stops Playwright: when it stops, it forcibly ends every browser it opened
    itself (persistent contexts included). Unlike killing processes by name
    (e.g. "msedge.exe"), this does not affect browsers the user opened
    on the same machine.

    At the end, the AppContext is always cleared, so the next INIT starts from scratch.
    """
    try:
        if apps.playwright is not None:
            log.info("[KillAllProcesses] Stopping Playwright and the browsers it opened...")
            apps.playwright.stop()
        else:
            log.info("[KillAllProcesses] No active Playwright.")
    finally:
        apps.reset()
