import logging

from framework.app_context import AppContext

log = logging.getLogger(__name__)


def close_all_applications(config: dict, apps: AppContext) -> None:
    """
    Equivalent to CloseAllApplications.xaml.
    Generically closes everything registered in the AppContext:
    systems (in reverse opening order) -> browser -> Playwright.

    Each resource is closed in its own try, so one failure does not prevent
    the others from closing. Whatever closes successfully is removed from the
    AppContext. If something fails, an exception is raised at the end and main
    calls kill_all_processes, which forcibly ends whatever is left.

    This file does not need changes per robot: just register the systems
    in init_all_applications.
    """
    if apps.is_empty():
        log.info("[CloseAllApplications] No applications open.")
        return

    errors: list[str] = []

    for name in reversed(list(apps.systems)):
        try:
            log.info(f"[CloseAllApplications] Closing system '{name}'...")
            apps.systems[name].context.close()
            del apps.systems[name]
        except Exception as e:
            errors.append(f"system '{name}': {e}")

    if apps.browser is not None:
        try:
            log.info("[CloseAllApplications] Closing browser...")
            apps.browser.close()
            apps.browser = None
        except Exception as e:
            errors.append(f"browser: {e}")

    # Only stop Playwright if everything else closed: otherwise kill_all_processes
    # still needs it to end the processes that were left behind.
    if apps.playwright is not None and not errors:
        try:
            log.info("[CloseAllApplications] Stopping Playwright...")
            apps.playwright.stop()
            apps.playwright = None
        except Exception as e:
            errors.append(f"playwright: {e}")

    if errors:
        raise RuntimeError("Failed to close: " + " | ".join(errors))

    log.info("[CloseAllApplications] Applications closed.")
