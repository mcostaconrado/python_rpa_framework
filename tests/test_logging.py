"""Logs (arquivo, contexto do item, stack trace, retenção) e screenshots com página falsa (sem navegador)."""
import os
import time
from pathlib import Path

import pytest

from framework.app_context import SystemSession
from framework.exceptions import BusinessRuleException
from helpers import Item


class FakePage:
    """Página falsa: grava um PNG mínimo no caminho pedido (ou falha, se broken=True)."""
    def __init__(self, broken=False):
        self.broken = broken

    def screenshot(self, path, timeout):
        if self.broken:
            raise TimeoutError("page frozen")
        Path(path).write_bytes(b"\x89PNG fake")


class FakeContext:
    def close(self):
        pass


def open_fake_system(name="sistema_1", broken=False):
    def init(config, apps):
        apps.systems[name] = SystemSession(FakeContext(), FakePage(broken))
    return init


def process_fn(item):
    if item.id == 1:
        raise RuntimeError("selector not found")
    if item.id == 2:
        raise BusinessRuleException("CPF inválido")


def read_log():
    files = list(Path(os.environ["LOG_DIR"]).glob("*.log"))
    assert len(files) == 1, files
    return files[0].read_text(encoding="utf-8")


@pytest.fixture
def run_two_items(run_main):
    """Item 1: System Exception. Item 2: Business Exception."""
    return run_main(items=[Item(1), Item(2)], process_fn=process_fn, init_fn=open_fake_system())


def test_log_file_created_with_run_id_and_accents(run_two_items):
    log = read_log()
    assert "Execução iniciada" in log and "RunId=" in log and "Processo=Robo_Teste" in log
    assert "CPF inválido" in log  # UTF-8


def test_item_id_and_reference_on_item_lines(run_two_items):
    lines = read_log().splitlines()
    assert any("ID=1 Ref=REF-1" in l and "[SYSTEM EXCEPTION]" in l for l in lines)
    assert any("ID=2 Ref=REF-2" in l and "[BUSINESS EXCEPTION]" in l for l in lines)
    assert any("| - |" in l and "Execução finalizada" in l for l in lines)  # fora de um item: sem ID


def test_stack_trace_only_for_system_exception(run_two_items):
    log = read_log()
    assert "RuntimeError: selector not found" in log
    assert log.count("Traceback (most recent call last)") == 1
    assert any("| ERROR" in l and "[BUSINESS EXCEPTION]" in l for l in log.splitlines())


def test_screenshot_on_system_exception_only(run_two_items):
    shots = Path(os.environ["SCREENSHOT_DIR"])
    taken = list(shots.glob("*_ID1_sistema_1.png"))
    assert len(taken) == 1
    assert str(taken[0]) in read_log()             # o log aponta para a imagem
    assert not list(shots.glob("*_ID2_*.png"))     # Business Exception: sem screenshot


def test_screenshot_on_init_error(run_main):
    def init_fails(config, apps):
        open_fake_system()(config, apps)
        raise RuntimeError("login failed")

    code, _, _ = run_main(init_fn=init_fails)
    assert code == 1
    assert len(list(Path(os.environ["SCREENSHOT_DIR"]).glob("*_INIT_sistema_1.png"))) == 1


def test_failing_screenshot_does_not_break_the_run(run_main):
    code, _, _ = run_main(items=[Item(5)], process_fn=lambda i: process_fn(Item(1)),
                          init_fn=open_fake_system("sistema_travado", broken=True))
    log = read_log()
    assert any("| WARNING" in l and "Falha no screenshot" in l and "page frozen" in l for l in log.splitlines())
    assert "Execução finalizada (exit code 0)" in log


def test_retention_deletes_only_old_logs_and_screenshots(run_main):
    log_dir, shot_dir = Path(os.environ["LOG_DIR"]), Path(os.environ["SCREENSHOT_DIR"])
    log_dir.mkdir(parents=True)
    shot_dir.mkdir(parents=True)
    old = time.time() - 40 * 86400
    for f in (log_dir / "old.log", shot_dir / "old.png", shot_dir / "old_notes.txt", shot_dir / "recent.png"):
        f.write_text("x")
    for f in (log_dir / "old.log", shot_dir / "old.png", shot_dir / "old_notes.txt"):
        os.utime(f, (old, old))

    run_main(items=[])

    assert not (log_dir / "old.log").exists()
    assert not (shot_dir / "old.png").exists()
    assert (shot_dir / "old_notes.txt").exists()   # outros tipos de arquivo ficam
    assert (shot_dir / "recent.png").exists()      # arquivos recentes ficam
    assert "Retenção:" in "".join(p.read_text(encoding="utf-8") for p in log_dir.glob("*.log"))


def test_old_odbc_driver_warning(run_main, monkeypatch):
    monkeypatch.setenv("SQL_DRIVER", "SQL Server")
    run_main(items=[])
    assert "driver ODBC antigo 'SQL Server'" in read_log()


def test_no_driver_warning_with_new_driver(run_main, monkeypatch):
    monkeypatch.setenv("SQL_DRIVER", "ODBC Driver 18 for SQL Server")
    run_main(items=[])
    assert "driver ODBC antigo" not in read_log()


def test_invalid_log_settings_fall_back_to_defaults(run_main, monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "VERBOSE")
    monkeypatch.setenv("RETENTION_DAYS", "abc")
    code, _, _ = run_main(items=[])
    log = read_log()
    assert code == 0
    assert "LOG_LEVEL inválido: 'VERBOSE'. Usando INFO." in log
    assert "'RETENTION_DAYS' deve ser um número inteiro" in log
