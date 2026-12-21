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
    Equivalent to SetTransactionStatus.xaml.
    Passes the outcome of the run to the Queue, which handles the retry rules.

    The update is retried a few times on failure (e.g. a brief database outage).
    This is safe because the Queue only changes IN_PROGRESS items: repeating the
    call never duplicates the item or overwrites a status already recorded.
    If every attempt fails, the last exception is raised.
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
                "[SetTransactionStatus] Failed to update ID=%s (attempt %d/%d): %s. "
                "Retrying in %ss...",
                item_id, attempt, max_attempts, e, wait_seconds * attempt,
            )
            time.sleep(wait_seconds * attempt)
