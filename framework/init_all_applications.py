import logging

from playwright.sync_api import sync_playwright

from framework.app_context import AppContext, SystemSession

log = logging.getLogger(__name__)


def init_all_applications(config: dict, apps: AppContext) -> None:
    """
    Equivalent to InitAllApplications.xaml.
    Open the robot's browsers/systems here and register each one in `apps.systems`.

    The AppContext is created by main and received here (instead of returned) so that,
    if opening one system fails, the ones already open stay registered and are
    closed by close/kill.

    Example with two systems:

        apps.playwright = sync_playwright().start()

        # System 1: WhatsApp Web, persistent profile (keeps the login)
        wa = apps.playwright.chromium.launch_persistent_context(
            user_data_dir=config["whatsapp_profile_dir"], channel="msedge", headless=False
        )
        apps.systems["whatsapp"] = SystemSession(wa, wa.pages[0])   # register right after opening

        # System 2: internal website, new login at every INIT
        apps.browser = apps.playwright.chromium.launch(channel="msedge", headless=False)
        ctx = apps.browser.new_context()
        page = ctx.new_page()
        page.goto(config["system_x_url"])
        # ... login ...
        apps.systems["system_x"] = SystemSession(ctx, page)
    """

    log.info("[InitAllApplications] Applications initialized (placeholder).")
