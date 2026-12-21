import logging

from dotenv import load_dotenv

from framework.settings_utils import (
    env_float, env_int, env_optional, env_required, resolve_path,
)

log = logging.getLogger(__name__)


def init_all_settings() -> dict:
    """
    Equivalente ao InitAllSettings.xaml.
    Carrega variáveis de ambiente e configurações gerais do framework.
    Falha já no INIT, com mensagem clara, se uma configuração estiver faltando ou inválida.

    As configurações de log (LOG_*, PROCESS_NAME, RETENTION_DAYS) são lidas pelo
    framework/logger.py, que é configurado antes do INIT.
    """
    load_dotenv()

    config = {
        "queue_name": env_required("QUEUE_NAME"),
        "worker_id": env_optional("WORKER_ID"),
        # O limite de retries NÃO fica aqui: vem do MaxRetryNumber da fila em
        # dbo.QueueDefinitions (como no Orchestrator, onde é definido na fila).
        "max_consecutive_system_exceptions": env_int(
            "MAX_CONSECUTIVE_SYSTEM_EXCEPTIONS", default=3, minimum=1
        ),
        "status_update_attempts": env_int("STATUS_UPDATE_ATTEMPTS", default=3, minimum=1),
        "status_update_wait_seconds": env_float("STATUS_UPDATE_WAIT_SECONDS", default=2, minimum=0),
        "screenshot_dir": resolve_path(env_optional("SCREENSHOT_DIR", "screenshots")),
    }

    log.info("[InitAllSettings] Configurações carregadas.")
    return config
