import logging
import time

from framework.exceptions import BusinessRuleException
from rpa_core import Queue, QueueItem, QueueStatus

log = logging.getLogger(__name__)


def set_transaction_status(
    queue: Queue,
    transaction_item: QueueItem,
    config: dict,
    business_exception: BusinessRuleException | None = None,
    system_exception: Exception | None = None,
) -> None:
    """
    Equivalente ao SetTransactionStatus.xaml.
    Repassa o resultado da execução para a Queue, que gerencia as regras de retry.

    A atualização é repetida algumas vezes em caso de falha (ex.: queda momentânea
    do banco). Isso é seguro porque a Queue só altera itens IN_PROGRESS: repetir a
    chamada nunca duplica o item nem sobrescreve um status já registrado.
    Se todas as tentativas falharem, a última exceção é lançada.
    """
    item_id = transaction_item.id

    if business_exception is None and system_exception is None:
        status, error_message, is_business, label = QueueStatus.SUCCESS, None, False, ""
    elif business_exception is not None:
        status, error_message, is_business, label = (
            QueueStatus.FAILED, str(business_exception), True, " (BusinessException)"
        )
    else:  # System Exception
        status, error_message, is_business, label = (
            QueueStatus.FAILED, str(system_exception), False, " (SystemException)"
        )

    max_attempts = config.get("status_update_attempts", 3)
    wait_seconds = config.get("status_update_wait_seconds", 2)

    for attempt in range(1, max_attempts + 1):
        try:
            result_status = queue.set_transaction_status(
                item_id,
                status,
                error_message=error_message,
                is_business_exception=is_business,
            )
            log.info("[SetTransactionStatus] ID=%s -> %s%s", item_id, result_status.name, label)
            return
        except Exception as e:
            if attempt == max_attempts:
                raise
            log.warning(
                "[SetTransactionStatus] Falha ao atualizar ID=%s (tentativa %d/%d): %s. "
                "Nova tentativa em %ss...",
                item_id, attempt, max_attempts, e, wait_seconds * attempt,
            )
            time.sleep(wait_seconds * attempt)
