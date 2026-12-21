import logging

from framework.app_context import AppContext

log = logging.getLogger(__name__)


def close_all_applications(config: dict, apps: AppContext) -> None:
    """
    Equivalente ao CloseAllApplications.xaml.
    Fecha, de forma genérica, tudo o que estiver registrado no AppContext:
    sistemas (na ordem inversa de abertura) -> navegador -> Playwright.

    Cada recurso é fechado no seu próprio try, para que a falha de um não impeça
    o fechamento dos outros. O que fechar com sucesso sai do AppContext. Se algo
    falhar, uma exceção é lançada no final e o main chama o kill_all_processes,
    que encerra à força o que sobrou.

    Este arquivo não precisa ser alterado por robô: basta registrar os sistemas
    no init_all_applications.
    """
    if apps.is_empty():
        log.info("[CloseAllApplications] Nenhuma aplicação aberta.")
        return

    errors: list[str] = []

    for name in reversed(list(apps.systems)):
        try:
            log.info(f"[CloseAllApplications] Fechando sistema '{name}'...")
            apps.systems[name].context.close()
            del apps.systems[name]
        except Exception as e:
            errors.append(f"sistema '{name}': {e}")

    if apps.browser is not None:
        try:
            log.info("[CloseAllApplications] Fechando navegador...")
            apps.browser.close()
            apps.browser = None
        except Exception as e:
            errors.append(f"navegador: {e}")

    # Só encerra o Playwright se todo o resto fechou: senão o kill_all_processes
    # ainda precisa dele para encerrar os processos que sobraram.
    if apps.playwright is not None and not errors:
        try:
            log.info("[CloseAllApplications] Encerrando Playwright...")
            apps.playwright.stop()
            apps.playwright = None
        except Exception as e:
            errors.append(f"playwright: {e}")

    if errors:
        raise RuntimeError("Falha ao fechar: " + " | ".join(errors))

    log.info("[CloseAllApplications] Aplicações encerradas.")
