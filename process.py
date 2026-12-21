"""Equivalent to Process.xaml: the work for ONE queue item."""
import logging

from framework_core import AppContext, BusinessRuleException, QueueItem  # noqa: F401

log = logging.getLogger(__name__)


def process(transaction_item: QueueItem, config: dict, apps: AppContext) -> None:
    """
    Put the processing logic for one queue item here.

    - Item data:  transaction_item.specific_content["field"]
    - Tab of a system opened in init_all_applications:  apps.page("system_name")
    - Business rule not met (no retry):  raise BusinessRuleException("message")
    - Any other error is a System Exception: screenshot, applications restarted, item retried
      by the queue (up to its MaxRetryNumber).
    - Return normally = success. Do NOT record the status here: the engine does it.
    """
    # Every log line gets the item's ID and Reference automatically.
    log.info("[Process] Processing item.")

    # Example:
    # cpf = transaction_item.specific_content.get("cpf")
    # if not cpf:
    #     raise BusinessRuleException("Item has no CPF.")
    #
    # page = apps.page("system_x")
    # page.fill("#cpf", cpf)
    # page.click("text=Search")

    log.info("[Process] Item completed.")
