"""
Dispatcher: lê os dados de origem e adiciona os itens na fila (Add Queue Item).
Equivale ao projeto Dispatcher do padrão Dispatcher/Performer do ReFramework.
O Performer (main.py) consome a mesma fila (QUEUE_NAME do .env).

Executar:  python dispatcher.py

Para cada robô, altere apenas:
- get_source_data:   de onde vêm os dados (Excel, banco, API...).
- build_queue_item:  como cada linha vira um item da fila.

Itens com Reference já existente na fila são ignorados (equivalente ao
"Enforce unique references" do Orchestrator): rodar o dispatcher duas vezes
não duplica itens.
"""
import logging
import sys

from framework.init_all_settings import init_all_settings
from framework.logger import set_queue, setup_logging, shutdown_logging
from rpa_core import Queue

log = logging.getLogger("dispatcher")


def get_source_data(config: dict) -> list[dict]:
    """
    Lê os dados de origem. Retorna uma lista de linhas (dicionários).

    Exemplo com Excel (requer: pip install openpyxl):

        from openpyxl import load_workbook
        sheet = load_workbook(config["input_file"], read_only=True).active
        header = [c.value for c in next(sheet.iter_rows(max_row=1))]
        return [dict(zip(header, values)) for values in sheet.iter_rows(min_row=2, values_only=True)]
    """
    return []


def build_queue_item(row: dict) -> tuple[dict, str, int]:
    """
    Transforma uma linha da origem em (payload, reference, priority).

    - payload:   dados que o Performer vai ler em transaction_item.specific_content.
                 Use campos estruturados (não converta o dicionário em texto).
    - reference: identificador único do item (ex.: número do protocolo).
    - priority:  menor número = processado primeiro.

    Padrão: a linha já tem uma coluna "reference"; o resto vira o payload.
    Exemplo para um robô de mensagens:

        payload = {"telefone": row["telefone"], "nome": row["nome"], "mensagem": row["mensagem"]}
        return payload, str(row["protocolo"]), 1
    """
    reference = row.get("reference")
    if reference is None or not str(reference).strip():
        raise ValueError("Linha sem 'reference'.")
    payload = {key: value for key, value in row.items() if key not in ("reference", "priority")}
    return payload, str(reference).strip(), int(row.get("priority", 1))


def main() -> int:
    """Retorna o exit code: 0 = todas as linhas ok; 1 = alguma linha falhou ou erro geral."""
    setup_logging(process_suffix="Dispatcher")
    added = skipped = failed = 0
    exit_code = 0
    queue: Queue | None = None

    try:
        log.info("Iniciando Dispatcher...")
        config = init_all_settings()
        queue = Queue(queue_name=config["queue_name"], worker_id=config.get("worker_id"))
        set_queue(queue.queue_id)

        rows = get_source_data(config)
        log.info("Linhas lidas da origem: %d. Fila de destino: %s", len(rows), config["queue_name"])

        for number, row in enumerate(rows, start=1):
            # Cada linha no seu próprio try: uma linha com problema não impede as outras.
            try:
                payload, reference, priority = build_queue_item(row)
                if queue.add_item(payload=payload, reference=reference, priority=priority,
                                  skip_if_reference_exists=True):
                    added += 1
                    log.info("Linha %d: item adicionado | Ref=%s", number, reference)
                else:
                    skipped += 1
                    log.info("Linha %d: Ref=%s já existe na fila, ignorada.", number, reference)
            except Exception as e:
                failed += 1
                log.error("Linha %d: falha ao adicionar item: %s", number, e)

        if failed:
            exit_code = 1

    except KeyboardInterrupt:
        log.warning("[INTERRUPTED] Dispatcher interrompido pelo usuário.")
        exit_code = 1
    except Exception as e:
        log.exception("[DISPATCHER ERROR] %s", e)
        exit_code = 1
    finally:
        if queue is not None:
            queue.close()  # fecha a conexão com o banco
        log.info("Dispatcher finalizado | adicionados=%d | ignorados=%d | falhas=%d | exit code %d",
                 added, skipped, failed, exit_code)
        shutdown_logging()

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
