"""
Configuração compartilhada dos testes.

- Testes unitários (padrão): não precisam de banco, navegador nem .env.
- @pytest.mark.browser: precisam do Edge. Rodam só com --run-browser.
- @pytest.mark.db: precisam do banco (.env) e de TEST_QUEUE_NAME começando com "TEST_".
  Rodam só com --run-db.
"""
import os
import sys
import uuid
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


# --------------------------------------------------------------- opções
def pytest_addoption(parser):
    parser.addoption("--run-browser", action="store_true", help="roda os testes que usam o Edge")
    parser.addoption("--run-db", action="store_true", help="roda os testes que usam o banco")


def pytest_collection_modifyitems(config, items):
    skip_browser = pytest.mark.skip(reason="teste com navegador: use --run-browser")
    skip_db = pytest.mark.skip(reason="teste com banco: use --run-db")
    for item in items:
        if "browser" in item.keywords and not config.getoption("--run-browser"):
            item.add_marker(skip_browser)
        if "db" in item.keywords and not config.getoption("--run-db"):
            item.add_marker(skip_db)


# ----------------------------------------------------- isolamento geral
@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """
    Todo teste: logs e screenshots em pasta temporária, sem log no banco,
    nome de processo fixo. Ao final, fecha os destinos de log que ficarem abertos.
    """
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("SCREENSHOT_DIR", str(tmp_path / "screenshots"))
    monkeypatch.setenv("LOG_TO_DATABASE", "false")
    monkeypatch.setenv("PROCESS_NAME", "Robo_Teste")
    # Os testes não leem o .env local (resultado igual em qualquer máquina).
    # Os testes @db carregam o .env explicitamente (fixture db_env).
    import framework.logger
    monkeypatch.setattr(framework.logger, "load_dotenv", lambda *a, **k: None)
    yield tmp_path
    from framework.logger import shutdown_logging
    shutdown_logging()


# ------------------------------------------------------- fakes comuns
@pytest.fixture
def run_main(monkeypatch, capsys):
    """
    Roda o main.main() com fakes no lugar da fila e das etapas do framework.
    Retorna uma função: run(**opções) -> (exit_code, chamadas, saída_do_console).

    Opções:
      items            lista de itens que a fila devolve (padrão: [Item(1), Item(2)])
      process_fn       função(item) que simula o Process (padrão: sucesso)
      status_fails     o set_transaction_status sempre falha
      close_fails      o close_all_applications sempre falha
      max_consecutive  limite de System Exceptions consecutivas
      init_fn          função(config, apps) no lugar do init_all_applications
      settings         dict extra para o config
    """
    import main
    from helpers import FakeQueue, Item

    def run(items=None, process_fn=lambda item: None, status_fails=False, close_fails=False,
            max_consecutive=3, init_fn=None, settings=None):
        calls = {"process": 0, "status": [], "close": 0, "kill": 0, "init_apps": 0}
        pending = list(items if items is not None else [Item(1), Item(2)])

        def fake_init_apps(config, apps):
            calls["init_apps"] += 1
            if init_fn:
                init_fn(config, apps)

        def fake_process(item, config, apps):
            calls["process"] += 1
            process_fn(item)

        def fake_status(queue, transaction_item, config, business_exception, system_exception):
            kind = "B" if business_exception else "S" if system_exception else "OK"
            calls["status"].append((transaction_item.id, kind))
            if status_fails:
                raise ConnectionError("database connection lost")

        def fake_close(config, apps):
            calls["close"] += 1
            if close_fails:
                raise RuntimeError("browser not responding")
            if not apps.is_empty():
                from framework.close_all_applications import close_all_applications
                close_all_applications(config, apps)

        def fake_kill(config, apps):
            calls["kill"] += 1
            # Se houver navegador real aberto (testes @browser), encerra de verdade
            from framework.kill_all_processes import kill_all_processes
            kill_all_processes(config, apps)

        config = {"queue_name": "q", "max_consecutive_system_exceptions": max_consecutive,
                  "screenshot_dir": Path(os.environ["SCREENSHOT_DIR"])}
        config.update(settings or {})

        monkeypatch.setattr(main, "Queue", FakeQueue)
        monkeypatch.setattr(main, "init_all_settings", lambda: dict(config))
        monkeypatch.setattr(main, "init_all_applications", fake_init_apps)
        monkeypatch.setattr(main, "get_transaction_data", lambda q, c: pending.pop(0) if pending else None)
        monkeypatch.setattr(main, "process", fake_process)
        monkeypatch.setattr(main, "set_transaction_status", fake_status)
        monkeypatch.setattr(main, "close_all_applications", fake_close)
        monkeypatch.setattr(main, "kill_all_processes", fake_kill)

        capsys.readouterr()  # descarta saídas anteriores
        code = main.main()
        return code, calls, capsys.readouterr().out

    return run


# ---------------------------------------------------------------- banco
@pytest.fixture(scope="session")
def db_env():
    """Carrega o .env do projeto e valida a fila de teste. Só para testes @db."""
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
    name = os.getenv("TEST_QUEUE_NAME", "").strip()
    if not name:
        pytest.skip("defina TEST_QUEUE_NAME (no .env ou no ambiente) para rodar os testes de banco")
    if not name.startswith("TEST_"):
        pytest.fail(f"TEST_QUEUE_NAME='{name}' precisa começar com 'TEST_' (proteção contra filas reais)")
    return name


@pytest.fixture
def test_queue(db_env):
    """Queue real na fila de teste. Fecha a conexão ao final."""
    from rpa_core import Queue
    queue = Queue(queue_name=db_env, worker_id="pytest")
    yield queue
    queue.close()


@pytest.fixture
def ref_prefix(db_env):
    """
    Prefixo único de Reference para o teste. Ao final, apaga da fila de teste
    todos os itens com esse prefixo (mesmo se o teste falhar).
    """
    import pyodbc
    from rpa_core import Queue
    prefix = f"PYTEST-{uuid.uuid4().hex[:8]}"
    yield prefix
    with Queue(queue_name=db_env) as queue, pyodbc.connect(queue.conn_str) as conn:
        conn.cursor().execute(
            "DELETE FROM dbo.QueueItems WHERE QueueId = ? AND Reference LIKE ?",
            (queue.queue_id, f"{prefix}%"),
        )
        conn.commit()
