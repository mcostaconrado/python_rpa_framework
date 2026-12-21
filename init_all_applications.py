"""Equivalent to InitAllApplications.xaml: opens the robot's systems."""
import logging

from framework_core import AppContext, SystemSession  # noqa: F401 (used in the example)
from playwright.sync_api import sync_playwright  # noqa: F401 (used in the example)

log = logging.getLogger(__name__)


def init_all_applications(config: dict, apps: AppContext) -> None:
    """
    Open the robot's browsers/systems here and register each one in `apps.systems`.
    Called at the start and again after every System Exception (the engine closes everything first).

    Register each system right after opening it: if opening the next one fails, the ones already
    open are still closed by the engine.

    Example with two systems:

        apps.playwright = sync_playwright().start()

        # System 1: persistent profile (keeps the login between runs)
        wa = apps.playwright.chromium.launch_persistent_context(
            user_data_dir=str(resolve_path(env_required("MY_PROFILE_DIR"))), channel="msedge", headless=False
        )
        apps.systems["whatsapp"] = SystemSession(wa, wa.pages[0])   # register right after opening

        # System 2: internal website, new login at every INIT
        apps.browser = apps.playwright.chromium.launch(channel="msedge", headless=False)
        ctx = apps.browser.new_context()
        page = ctx.new_page()
        page.goto(env_required("SYSTEM_X_URL"))
        # ... login ...
        apps.systems["system_x"] = SystemSession(ctx, page)

    Robot settings: read them with framework_core's env_required / env_int / resolve_path ...
    and add them to .env.example.
    """
    log.info("[InitAllApplications] Applications initialized (placeholder).")
