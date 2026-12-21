import logging

from rpa_core import QueueItem
from framework.app_context import AppContext
from framework.exceptions import BusinessRuleException

log = logging.getLogger(__name__)


def process(transaction_item: QueueItem, config: dict, apps: AppContext) -> None:
    """
    Equivalent to Process.xaml.
    Put the processing logic for one queue item here.

    - Item data:  transaction_item.specific_content["field"]
    - Tab of a system opened in init_all_applications:  apps.page("system_name")
    - Business rule not met (no retry):  raise BusinessRuleException("message")
    - Any other error is treated as a System Exception (with retry and application restart).
    """
    # Logging: use log.info / log.warning / log.error (the item's ID and Reference
    # are added to every line automatically).
    log.info("[Process] Processing item ID=%s | Ref=%s",
             transaction_item.id, transaction_item.reference)

    # Example:
    # cpf = transaction_item.specific_content.get("cpf")
    # if not cpf:
    #     raise BusinessRuleException("Item has no CPF.")
    #
    # page = apps.page("system_x")
    # page.fill("#cpf", cpf)
    # page.click("text=Search")

    log.info("[Process] Item completed.")
