"""
Equivalente ao Main.xaml do UiPath ReFramework.
Contém a State Machine: INIT -> GET_TRANSACTION -> PROCESS -> END.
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
    Fecha as aplicações sem nunca lançar exceção.
    Se o close_all_applications falhar, força o encerramento com o kill_all_processes
    (mesma lógica do ReFramework: CloseAllApplications -> KillAllProcesses).
    """
    try:
        close_all_applications(config, apps)
    except Exception as e:
        log.warning("[CLOSE ERROR] %s. Forçando encerramento...", e)
        try:
            kill_all_processes(config, apps)
        except Exception:
            log.exception("[KILL ERROR]")
            apps.reset()  # garante que o próximo INIT comece do zero


def _screenshot_dir(config: dict | None) -> Path:
    """Pasta de screenshots; lê do .env se o erro ocorreu antes de carregar o config."""
    if config and config.get("screenshot_dir"):
        return config["screenshot_dir"]
    return resolve_path(env_optional("SCREENSHOT_DIR", "screenshots"))


def main() -> int:
    """
    Executa a State Machine.
    Retorna o exit code: 0 = execução normal (job "Successful"),
    1 = execução interrompida por erro (job "Faulted").
    """
    # Primeiro passo: logs (console, arquivo e banco), para registrar até erros de INIT.
    setup_logging()

    state = State.INIT
    config: dict | None = None
    queue: Queue | None = None
    # Objetos vivos das aplicações (Playwright, navegador, páginas). Criado aqui, uma vez,
    # e preenchido pelo init_all_applications a cada INIT.
    apps = AppContext()
    # Item obtido da fila e ainda sem status definido (None quando não há item em andamento)
    transaction_item: QueueItem | None = None

    consecutive_system_exceptions = 0
    exit_code = 0

    log.info("Iniciando execução do Python ReFramework...")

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
                        log.info("Nenhum item pendente na fila. Indo para END.")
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
                # A partir daqui, todo log leva o ID e a Reference do item
                set_transaction(transaction_item)
                log.info("[STATE] PROCESS TRANSACTION -> ID=%s", transaction_item.id)
                business_exception = None
                system_exception = None

                # 1) Apenas a lógica de negócio fica neste try (equivalente ao Process.xaml)
                try:
                    process(transaction_item, config, apps)
                except BusinessRuleException as e:
                    log.error("[BUSINESS EXCEPTION] %s", e)
                    business_exception = e
                except Exception as e:
                    log.exception("[SYSTEM EXCEPTION] %s", e)
                    system_exception = e
                    # Antes de fechar as aplicações, enquanto as páginas ainda existem
                    take_screenshots(apps, _screenshot_dir(config), f"ID{transaction_item.id}")

                # 2) Registra o resultado uma única vez, com tratamento próprio.
                #    Um erro aqui NÃO pode ser tratado como System Exception do item,
                #    senão o item seria reprocessado (ex.: mensagem enviada duas vezes).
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
                        resultado = "BusinessException"
                    elif system_exception is not None:
                        resultado = "SystemException"
                    else:
                        resultado = "Success"
                    log.exception(
                        "[SET TRANSACTION STATUS ERROR] ID=%s | Ref=%s | Resultado real=%s | %s",
                        transaction_item.id, transaction_item.reference, resultado, e,
                    )
                    # transaction_item continua preenchido: o finally registra que ele
                    # ficou IN_PROGRESS e requer verificação manual.
                    exit_code = 1
                    state = State.END
                    continue

                # Status definido: não há mais item em andamento
                transaction_item = None
                clear_transaction()

                # 3) Define o próximo estado a partir do resultado do process()
                if system_exception is not None:
                    consecutive_system_exceptions += 1

                    if consecutive_system_exceptions >= config["max_consecutive_system_exceptions"]:
                        log.error("Limite de System Exceptions consecutivas atingido. Indo para END.")
                        exit_code = 1
                        state = State.END  # o finally fecha as aplicações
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
        # Ctrl+C / sinal de parada: não é subclasse de Exception, precisa de bloco próprio
        log.warning("[INTERRUPTED] Execução interrompida pelo usuário.")
        exit_code = 1

    except Exception as e:
        # Qualquer erro não previsto na State Machine
        log.exception("[UNEXPECTED ERROR] %s: %s", type(e).__name__, e)
        exit_code = 1

    finally:
        # Sempre executa: fim normal, erro inesperado ou Ctrl+C.
        # O log fica em try próprio: uma falha nele não pode impedir o fechamento das aplicações.
        try:
            if transaction_item is not None:
                # O item foi obtido mas não teve o status definido. Ele permanece IN_PROGRESS
                # de propósito (como um job "Killed" no Orchestrator): marcá-lo como
                # System Exception geraria retry e poderia duplicar a ação (ex.: mensagem).
                log.warning(
                    "[ATENÇÃO] Item ID=%s | Ref=%s permanece IN_PROGRESS e requer verificação manual.",
                    transaction_item.id, transaction_item.reference,
                )
        except Exception as e:
            log.error("[LOG ERROR] %s", e)
        clear_transaction()
        _close_apps_safely(config or {}, apps)
        if queue is not None:
            queue.close()  # fecha a conexão com o banco (nunca lança exceção)
        log.info("Execução finalizada (exit code %s).", exit_code)
        # Por último: grava os logs pendentes (inclusive no banco) e fecha os destinos.
        shutdown_logging()

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
