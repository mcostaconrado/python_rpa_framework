import logging

from framework.app_context import AppContext

log = logging.getLogger(__name__)


def kill_all_processes(config: dict, apps: AppContext) -> None:
    """
    Equivalente ao KillAllProcesses.xaml.
    Chamado quando o close_all_applications falha.

    Encerra o Playwright: ao terminar, ele finaliza à força todos os navegadores
    que ele mesmo abriu (inclusive os de contexto persistente). Diferente de matar
    processos pelo nome (ex.: "msedge.exe"), isso não afeta navegadores abertos
    pelo usuário na mesma máquina.

    No final, o AppContext é sempre limpo, para que o próximo INIT comece do zero.
    """
    try:
        if apps.playwright is not None:
            log.info("[KillAllProcesses] Encerrando Playwright e os navegadores abertos por ele...")
            apps.playwright.stop()
        else:
            log.info("[KillAllProcesses] Nenhum Playwright ativo.")
    finally:
        apps.reset()
