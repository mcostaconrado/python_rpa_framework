import logging

from rpa_core import Queue, QueueItem

log = logging.getLogger(__name__)


def get_transaction_data(queue: Queue, config: dict) -> QueueItem | None:
    """
    Equivalent to GetTransactionData.xaml.
    Uses the Queue to fetch the next available item.
    """
    log.info("[GetTransactionData] Fetching the next item from the queue...")
    transaction_item = queue.get_transaction_data()

    if transaction_item:
        log.info(
            "[GetTransactionData] Item retrieved: ID=%s | Ref=%s",
            transaction_item.id, transaction_item.reference,
        )
    else:
        log.info("[GetTransactionData] Queue is empty.")

    return transaction_item
