import logging

from playwright.sync_api import sync_playwright

from framework.app_context import AppContext, SystemSession

log = logging.getLogger(__name__)


def init_all_applications(config: dict, apps: AppContext) -> None:
    """
    Equivalente ao InitAllApplications.xaml.
    Abra aqui os navegadores/sistemas do robô e registre cada um em `apps.systems`.

    O AppContext é criado pelo main e recebido aqui (em vez de retornado) para que,
    se a abertura de um sistema falhar, os que já abriram continuem registrados e
    sejam fechados pelo close/kill.

    Exemplo com dois sistemas:

        apps.playwright = sync_playwright().start()

        # Sistema 1: WhatsApp Web, perfil persistente (mantém o login)
        wa = apps.playwright.chromium.launch_persistent_context(
            user_data_dir=config["whatsapp_profile_dir"], channel="msedge", headless=False
        )
        apps.systems["whatsapp"] = SystemSession(wa, wa.pages[0])   # registra logo após abrir

        # Sistema 2: site interno, login novo a cada INIT
        apps.browser = apps.playwright.chromium.launch(channel="msedge", headless=False)
        ctx = apps.browser.new_context()
        page = ctx.new_page()
        page.goto(config["sistema_x_url"])
        # ... login ...
        apps.systems["sistema_x"] = SystemSession(ctx, page)
    """

    log.info("[InitAllApplications] Aplicações inicializadas (placeholder).")
