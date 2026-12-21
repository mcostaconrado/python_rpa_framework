import logging

from rpa_core import QueueItem
from framework.app_context import AppContext
from framework.exceptions import BusinessRuleException

log = logging.getLogger(__name__)


def process(transaction_item: QueueItem, config: dict, apps: AppContext) -> None:
    """
    Equivalente ao Process.xaml.
    Insira aqui a lógica de processamento de um item da fila.

    - Dados do item:  transaction_item.specific_content["campo"]
    - Aba de um sistema aberto no init_all_applications:  apps.page("nome_do_sistema")
    - Regra de negócio não atendida (sem retry):  raise BusinessRuleException("mensagem")
    - Qualquer outro erro é tratado como System Exception (com retry e reinício das aplicações).
    """
    # Log: use log.info / log.warning / log.error (o ID e a Reference do item
    # entram automaticamente em cada linha).
    log.info("[Process] Processando item ID=%s | Ref=%s",
             transaction_item.id, transaction_item.reference)

    # Exemplo:
    # cpf = transaction_item.specific_content.get("cpf")
    # if not cpf:
    #     raise BusinessRuleException("Item sem CPF.")
    #
    # page = apps.page("sistema_x")
    # page.fill("#cpf", cpf)
    # page.click("text=Consultar")

    log.info("[Process] Item concluído.")
