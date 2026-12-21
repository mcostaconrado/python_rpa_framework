"""
Fluxo completo no banco real: dispatcher.py adiciona itens -> main.py processa ->
logs gravados em dbo.RobotLogs. Rodar com: pytest --run-db
Os itens de teste são apagados ao final; as linhas de log ficam (como em uma execução real).
"""
import re

import pyodbc
import pytest

import dispatcher
import main
from helpers import queue_rows
from rpa_core import QueueStatus, build_connection_string

pytestmark = pytest.mark.db


def test_dispatcher_then_performer_with_database_logs(db_env, test_queue, ref_prefix, monkeypatch, capsys):
    monkeypatch.setenv("QUEUE_NAME", db_env)
    monkeypatch.setenv("LOG_TO_DATABASE", "true")

    # 1) Dispatcher: 2 linhas válidas e 1 inválida
    rows = [{"reference": f"{ref_prefix}-A", "mensagem": "Olá A"},
            {"mensagem": "sem referência"},
            {"reference": f"{ref_prefix}-B", "mensagem": "Olá B"}]
    monkeypatch.setattr(dispatcher, "get_source_data", lambda config: rows)
    assert dispatcher.main() == 1
    assert "adicionados=2 | ignorados=0 | falhas=1" in capsys.readouterr().out

    # 2) Dispatcher de novo: nada duplicado
    assert dispatcher.main() == 1
    assert "adicionados=0 | ignorados=2 | falhas=1" in capsys.readouterr().out
    assert len(queue_rows(test_queue, f"{ref_prefix}-%")) == 2

    # 3) Performer: processa os 2 itens (process.py do template: sucesso)
    assert main.main() == 0
    out = capsys.readouterr().out
    run_id = re.search(r"RunId=([0-9a-f\-]{36})", out).group(1)
    statuses = [r.Status for r in queue_rows(test_queue, f"{ref_prefix}-%")]
    assert statuses == [QueueStatus.SUCCESS, QueueStatus.SUCCESS]

    # 4) Logs do Performer no banco: todas as linhas, com fila e item nas linhas do item
    with pyodbc.connect(build_connection_string(timeout_seconds=60)) as conn:
        logs = conn.cursor().execute(
            "SELECT QueueId, QueueItemId, Reference, ProcessName FROM dbo.RobotLogs WHERE RunId = ? ORDER BY Id",
            run_id,
        ).fetchall()
    console_lines = [l for l in out.splitlines() if re.match(r"\d{4}-\d\d-\d\d ", l)]
    assert len(logs) == len(console_lines)
    assert all(r.ProcessName == "Robo_Teste" for r in logs)
    assert any(r.QueueId == test_queue.queue_id for r in logs)
    item_logs = [r for r in logs if r.Reference and r.Reference.startswith(ref_prefix)]
    assert len(item_logs) >= 6 and all(r.QueueItemId for r in item_logs)
