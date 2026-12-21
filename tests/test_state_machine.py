"""
State Machine do main.py (sem banco e sem navegador).
Cobre: resultado de cada item, status registrado uma única vez, limpeza sempre
executada, fallback de kill, exit codes e Ctrl+C.
"""
from framework.exceptions import BusinessRuleException
from helpers import Item


def system_error(item):
    raise RuntimeError("selector not found")


def business_error(item):
    raise BusinessRuleException("CPF inválido")


def ctrl_c(item):
    raise KeyboardInterrupt


class BrokenItem:
    """Sem .id: provoca um erro inesperado fora dos blocos protegidos."""
    reference = "REF-X"


def test_normal_run(run_main):
    code, calls, log = run_main()
    assert code == 0
    assert calls["process"] == 2
    assert calls["status"] == [(1, "OK"), (2, "OK")]
    assert calls["init_apps"] == 1 and calls["close"] == 1


def test_empty_queue(run_main):
    code, calls, _ = run_main(items=[])
    assert code == 0 and calls["process"] == 0 and calls["close"] == 1


def test_business_exception_does_not_restart_apps(run_main):
    code, calls, _ = run_main(process_fn=business_error)
    assert code == 0
    assert calls["status"] == [(1, "B"), (2, "B")]
    assert calls["init_apps"] == 1


def test_system_exception_restarts_apps_after_each_item(run_main):
    code, calls, _ = run_main(process_fn=system_error)
    assert code == 0
    assert calls["status"] == [(1, "S"), (2, "S")]
    assert calls["init_apps"] == 3   # INIT inicial + 1 por System Exception
    assert calls["close"] == 3       # 2 após as exceções + 1 no final


def test_status_update_failure_does_not_reprocess_item(run_main):
    """Item 4: o item deu certo, mas o registro do status falhou -> sem retry, vai para END."""
    code, calls, log = run_main(status_fails=True)
    assert code == 1
    assert calls["process"] == 1
    assert calls["status"] == [(1, "OK")]           # uma única tentativa de registrar, sem "S"
    assert "[SET TRANSACTION STATUS ERROR]" in log
    assert "Resultado real=Success" in log
    assert "[ATENÇÃO] Item ID=1" in log and "IN_PROGRESS" in log


def test_consecutive_system_exception_limit(run_main):
    code, calls, log = run_main(process_fn=system_error, max_consecutive=1)
    assert code == 1
    assert calls["status"] == [(1, "S")]
    assert calls["close"] == 1                       # só o fechamento final
    assert "Limite de System Exceptions consecutivas" in log
    assert "[ATENÇÃO]" not in log                    # o item teve o status registrado


def test_close_failure_falls_back_to_kill_and_continues(run_main):
    code, calls, log = run_main(process_fn=system_error, close_fails=True, max_consecutive=5)
    assert code == 0
    assert calls["process"] == 2
    assert calls["kill"] == calls["close"] == 3
    assert "[CLOSE ERROR]" in log


def test_ctrl_c_leaves_item_in_progress_and_cleans_up(run_main):
    code, calls, log = run_main(process_fn=ctrl_c)
    assert code == 1
    assert calls["status"] == []                     # o item não é marcado
    assert calls["close"] == 1
    assert "[INTERRUPTED]" in log
    assert "[ATENÇÃO] Item ID=1" in log


def test_unexpected_error_is_caught_and_cleans_up(run_main):
    code, calls, log = run_main(items=[BrokenItem()])
    assert code == 1
    assert calls["close"] == 1
    assert "[UNEXPECTED ERROR] AttributeError" in log


def test_init_error_ends_run_with_exit_code_1(run_main):
    def init_fails(config, apps):
        raise RuntimeError("login failed")

    code, calls, log = run_main(init_fn=init_fails)
    assert code == 1
    assert calls["process"] == 0 and calls["close"] == 1
    assert "[INIT ERROR] login failed" in log
