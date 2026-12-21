import logging

from rpa_core import Queue, QueueItem

log = logging.getLogger(__name__)


def get_transaction_data(queue: Queue, config: dict) -> QueueItem | None:
    """
    Equivalente ao GetTransactionData.xaml.
    Usa a Queue para buscar o próximo item disponível na fila.
    """
    log.info("[GetTransactionData] Buscando próximo item na fila...")
    transaction_item = queue.get_transaction_data()

    if transaction_item:
        log.info(
            "[GetTransactionData] Item obtido: ID=%s | Ref=%s",
            transaction_item.id, transaction_item.reference,
        )
    else:
        log.info("[GetTransactionData] Fila vazia.")

    return transaction_item
