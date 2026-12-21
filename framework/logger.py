"""
Configuração de logs do framework (equivalente ao Log Message + Add Log Fields do UiPath).

Destinos:
- Console.
- Arquivo, um por execução, em LOG_DIR (backup local, funciona mesmo sem banco).
- Tabela dbo.RobotLogs no banco, se LOG_TO_DATABASE=true (via rpa_core.SqlLogHandler).

Enquanto um item é processado, toda linha de log recebe automaticamente o ID e a
Reference do item (como os campos logF_TransactionID etc. do ReFramework), inclusive
as linhas do código do robô.

Uso em qualquer módulo:
    import logging
    log = logging.getLogger(__name__)
    log.info("mensagem")          # Info
    log.warning("mensagem")       # Warn
    log.error("mensagem")         # Error
    log.exception("mensagem")     # Error + stack trace (dentro de um except)
"""
import logging
import os
import re
import socket
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from framework.settings_utils import (
    PROJECT_ROOT, env_bool, env_int, env_optional, resolve_path,
)

log = logging.getLogger(__name__)

_LINE_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(transaction)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_CLEANUP_SUFFIXES = {".log", ".png"}

# Contexto atual, adicionado a cada linha de log pelo _ContextFilter.
_context: dict = {"queue_id": None, "queue_item_id": None, "reference": None}
_handlers: list[logging.Handler] = []


class _ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.queue_id = _context["queue_id"]
        record.queue_item_id = _context["queue_item_id"]
        record.reference = _context["reference"]
        if record.queue_item_id is not None:
            record.transaction = f"ID={record.queue_item_id} Ref={record.reference}"
        else:
            record.transaction = "-"
        return True


def set_queue(queue_id: int | None) -> None:
    """Informa a fila em uso (gravada em cada log no banco)."""
    _context["queue_id"] = queue_id


def set_transaction(transaction_item) -> None:
    """A partir daqui, todo log leva o ID e a Reference deste item."""
    _context["queue_item_id"] = transaction_item.id
    _context["reference"] = transaction_item.reference


def clear_transaction() -> None:
    _context["queue_item_id"] = None
    _context["reference"] = None


def setup_logging(process_suffix: str | None = None) -> uuid.UUID:
    """
    Configura os logs. Chamado no início do main, antes do INIT, para que até
    erros de INIT fiquem registrados. Nunca falha: configurações de log inválidas
    geram um aviso e usam o valor padrão.

    process_suffix: acrescentado ao PROCESS_NAME (ex.: "Dispatcher" ->
    "Meu_Robo_Dispatcher"), para separar nos logs o Dispatcher do Performer.

    Retorna o RunId da execução (equivalente ao Job ID do Orchestrator).
    """
    load_dotenv(PROJECT_ROOT / ".env")
    shutdown_logging()  # caso já tenha sido configurado antes no mesmo processo
    clear_transaction()
    set_queue(None)

    warnings: list[str] = []

    def safe(read, *args, default):
        try:
            return read(*args)
        except ValueError as e:
            warnings.append(f"{e} Usando o padrão: {default}.")
            return default

    level_name = env_optional("LOG_LEVEL", "INFO").upper()
    level = logging.getLevelName(level_name)
    if not isinstance(level, int):
        warnings.append(f"LOG_LEVEL inválido: '{level_name}'. Usando INFO.")
        level = logging.INFO

    log_dir = resolve_path(env_optional("LOG_DIR", "logs"))
    screenshot_dir = resolve_path(env_optional("SCREENSHOT_DIR", "screenshots"))
    retention_days = safe(env_int, "RETENTION_DAYS", 30, 1, default=30)
    to_database = safe(env_bool, "LOG_TO_DATABASE", True, default=True)
    process_name = env_optional("PROCESS_NAME") or PROJECT_ROOT.name
    if process_suffix:
        process_name = f"{process_name}_{process_suffix}"
    worker_id = env_optional("WORKER_ID") or f"{socket.gethostname()}-{os.getpid()}"
    run_id = uuid.uuid4()

    root = logging.getLogger()
    root.setLevel(level)
    formatter = logging.Formatter(_LINE_FORMAT, _DATE_FORMAT)
    context_filter = _ContextFilter()

    def add(handler: logging.Handler) -> None:
        handler.setFormatter(formatter)
        handler.addFilter(context_filter)
        root.addHandler(handler)
        _handlers.append(handler)

    # 1) Console
    add(logging.StreamHandler(sys.stdout))

    # 2) Arquivo (um por execução)
    log_file = None
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^\w\-]", "_", process_name)
        log_file = log_dir / f"{datetime.now():%Y-%m-%d_%H%M%S}_{safe_name}_{str(run_id)[:8]}.log"
        add(logging.FileHandler(log_file, encoding="utf-8"))
    except Exception as e:
        warnings.append(f"Não foi possível criar o arquivo de log em '{log_dir}': {e}")

    # 3) Banco de dados
    if to_database:
        try:
            from rpa_core import SqlLogHandler, build_connection_string
            add(SqlLogHandler(
                # Timeout menor que o da fila: log não pode segurar o robô
                conn_str=build_connection_string(timeout_seconds=15),
                run_id=run_id,
                process_name=process_name,
                worker_id=worker_id,
                retention_days=retention_days,
            ))
        except Exception as e:
            warnings.append(f"Logs no banco desativados nesta execução: {e}")

    log.info(
        "Execução iniciada | RunId=%s | Processo=%s | Worker=%s | Arquivo=%s | Banco=%s",
        run_id, process_name, worker_id, log_file or "-",
        "sim" if any(type(h).__name__ == "SqlLogHandler" for h in _handlers) else "não",
    )
    driver = (env_optional("SQL_DRIVER", "SQL Server") or "").strip("{} ")
    if driver.lower() == "sql server":
        warnings.append(
            "SQL_DRIVER usa o driver ODBC antigo 'SQL Server': datas datetime2 vêm como texto "
            "e erros de conexão (ex.: firewall) aparecem só como 'Login timeout'. "
            "Recomendado: instalar o 'ODBC Driver 18 for SQL Server' e ajustar SQL_DRIVER no .env."
        )
    for warning in warnings:
        log.warning(warning)

    for folder in (log_dir, screenshot_dir):
        _delete_old_files(folder, retention_days, keep=log_file)

    return run_id


def shutdown_logging() -> None:
    """Grava o que estiver pendente (inclusive no banco) e fecha os destinos de log."""
    root = logging.getLogger()
    while _handlers:
        handler = _handlers.pop()
        try:
            handler.flush()
            handler.close()
        except Exception as e:
            print(f"[Logger] Falha ao fechar {type(handler).__name__}: {e}", file=sys.stderr)
        root.removeHandler(handler)


def _delete_old_files(folder: Path, days: int, keep: Path | None) -> None:
    """Retenção (LGPD): apaga logs e screenshots mais antigos que `days` dias."""
    if not folder.is_dir():
        return
    limit = time.time() - days * 86400
    deleted = 0
    for file in folder.iterdir():
        try:
            if (file.is_file() and file.suffix.lower() in _CLEANUP_SUFFIXES
                    and file != keep and file.stat().st_mtime < limit):
                file.unlink()
                deleted += 1
        except Exception as e:
            log.warning("Não foi possível apagar '%s': %s", file, e)
    if deleted:
        log.info("Retenção: %d arquivo(s) com mais de %d dias apagados em '%s'.", deleted, days, folder)
