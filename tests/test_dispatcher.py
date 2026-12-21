"""dispatcher.py com fila falsa (sem banco): payload, linhas inválidas, itens ignorados, exit code."""
import pytest

import dispatcher


class RecordingQueue:
    """Fila falsa: guarda os itens e ignora References repetidas (como skip_if_reference_exists)."""
    instances = []

    def __init__(self, **kwargs):
        self.queue_id, self.items, self.closed = 1, [], False
        RecordingQueue.instances.append(self)

    def add_item(self, payload, reference, priority, skip_if_reference_exists):
        assert skip_if_reference_exists is True
        if any(ref == reference for _, ref, _ in self.items):
            return False
        self.items.append((payload, reference, priority))
        return True

    def close(self):
        self.closed = True


@pytest.fixture
def run_dispatcher(monkeypatch, capsys):
    RecordingQueue.instances = []
    monkeypatch.setattr(dispatcher, "Queue", RecordingQueue)
    monkeypatch.setattr(dispatcher, "init_all_settings", lambda: {"queue_name": "TEST_Fila"})

    def run(rows):
        monkeypatch.setattr(dispatcher, "get_source_data", lambda config: rows)
        capsys.readouterr()
        code = dispatcher.main()
        return code, RecordingQueue.instances[-1], capsys.readouterr().out
    return run


def test_build_queue_item_default():
    payload, reference, priority = dispatcher.build_queue_item(
        {"reference": " P-1 ", "nome": "Ana", "priority": "2"})
    assert payload == {"nome": "Ana"}       # reference/priority não vão para o payload
    assert reference == "P-1" and priority == 2


@pytest.mark.parametrize("row", [{"nome": "sem ref"}, {"reference": "  "}, {"reference": None}])
def test_build_queue_item_requires_reference(row):
    with pytest.raises(ValueError, match="sem 'reference'"):
        dispatcher.build_queue_item(row)


def test_valid_and_invalid_rows(run_dispatcher):
    code, queue, log = run_dispatcher([
        {"reference": "A", "mensagem": "Olá A"},
        {"nome": "sem referência"},
        {"reference": "B", "mensagem": "Olá B"},
    ])
    assert code == 1                                   # uma linha falhou
    assert [ref for _, ref, _ in queue.items] == ["A", "B"]
    assert queue.items[0][0] == {"mensagem": "Olá A"}  # payload estruturado
    assert "Linha 2: falha ao adicionar item" in log
    assert "adicionados=2 | ignorados=0 | falhas=1" in log
    assert queue.closed


def test_repeated_reference_is_skipped(run_dispatcher):
    code, queue, log = run_dispatcher([{"reference": "A"}, {"reference": "A"}])
    assert code == 0
    assert len(queue.items) == 1
    assert "adicionados=1 | ignorados=1 | falhas=0" in log


def test_dispatcher_logs_under_its_own_process_name(run_dispatcher):
    _, _, log = run_dispatcher([])
    assert "Processo=Robo_Teste_Dispatcher" in log


def test_settings_error_gives_exit_code_1(run_dispatcher, monkeypatch):
    def broken_settings():
        raise ValueError("Configuração obrigatória 'QUEUE_NAME' não definida no .env.")
    monkeypatch.setattr(dispatcher, "init_all_settings", broken_settings)
    monkeypatch.setattr(dispatcher, "get_source_data", lambda config: [])
    assert dispatcher.main() == 1
