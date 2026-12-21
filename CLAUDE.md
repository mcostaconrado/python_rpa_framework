# Python ReFramework

Framework de RPA em Python + Playwright inspirado no UiPath ReFramework.
Fila de trabalho e logs ficam no Azure SQL, via o pacote irmão `../python_rpa_core` (`rpa_core`),
instalado em modo editável (`-e ../python_rpa_core` no `requirements.txt`).

## Mapa ReFramework -> Python

| UiPath | Aqui |
|---|---|
| Main.xaml (Performer) | `main.py` — State Machine INIT -> GET_TRANSACTION -> PROCESS -> END |
| Projeto Dispatcher | `dispatcher.py` |
| InitAllSettings / Config.xlsx | `framework/init_all_settings.py` + `.env` (modelo: `.env.example`) |
| InitAllApplications | `framework/init_all_applications.py` (abre os sistemas no `AppContext`) |
| GetTransactionData | `framework/get_transaction_data.py` |
| Process | `framework/process.py` |
| SetTransactionStatus | `framework/set_transaction_status.py` |
| CloseAllApplications / KillAllProcesses | `framework/close_all_applications.py` / `framework/kill_all_processes.py` |
| TakeScreenshot | `framework/take_screenshot.py` |
| Log Message + Add Log Fields | `framework/logger.py` (console, arquivo, tabela `dbo.RobotLogs`) |
| Variáveis de Browser no Main | `framework/app_context.py` (`AppContext`, um `SystemSession` por sistema) |
| Orchestrator Queue | `rpa_core.Queue` (`dbo.QueueDefinitions`, `dbo.QueueItems`) |
| BusinessRuleException | `framework/exceptions.py`; qualquer outra exceção = System Exception |

## Regras do projeto

- **Por robô, altere só** `init_all_applications.py`, `process.py` e, no dispatcher,
  `get_source_data` / `build_queue_item`. `main.py`, close, kill e logger são genéricos.
- **Nada de credenciais no código.** Conexão sempre por `rpa_core.build_connection_string()` (lê `SQL_*` do `.env`).
- **Configurações** sempre pelos helpers de `framework/settings_utils.py` (mensagem clara se faltar ou for inválida;
  caminhos relativos à raiz do projeto). Toda configuração nova vai também no `.env.example`.
- **Logs:** `log = logging.getLogger(__name__)`, nunca `print`. Dentro de um `except`, `log.exception(...)`.
- **Status do item é registrado uma única vez** e fora do `try` do `process()`; erro ao registrar o status não pode
  virar System Exception (o item seria reprocessado). As atualizações de status no `rpa_core` só alteram itens
  `IN_PROGRESS` (idempotentes).
- **Itens que ficam `IN_PROGRESS` após uma queda são mantidos de propósito** (como no Orchestrator). Item interrompido
  no meio só é registrado no log, nunca marcado como System Exception.
- **Limpeza sempre roda:** o `finally` do `main.py` fecha as aplicações (close -> kill) e a conexão da fila.
- **Nunca versionar** `.env`, `Resources/` (perfil do Edge com sessões logadas, ex.: WhatsApp), `logs/`, `screenshots/`.
- Comentários, docstrings e mensagens de log em português.

## Testes

Detalhes em `tests/README.md`. Instalar: `pip install -r requirements-dev.txt`.

- `pytest` — testes unitários (sem banco, navegador ou `.env`), ~3 s.
- `pytest --run-browser` — + testes com o Edge real.
- `pytest --run-db` — + testes no banco; exige `TEST_QUEUE_NAME` começando com `TEST_` e apaga os próprios itens.
- Mudou comportamento? Rode `pytest --run-browser --run-db` antes de concluir.
- Tempo por item: `python tests/benchmarks/time_items.py 20`.

## Banco

- Script da tabela de logs: `sql/create_robot_logs.sql`. Datas em UTC.
- O driver ODBC antigo ("SQL Server") devolve `datetime2` como texto (o `rpa_core` converte) e esconde erros de
  firewall atrás de "Login timeout". Recomendado: "ODBC Driver 18 for SQL Server" em `SQL_DRIVER`.
- `rpa_core.Queue` reutiliza uma conexão (renova após 5 min ociosa, descarta após erro). Uma `Queue` por thread.

## Histórico

Revisão de 14 itens feita em dez/2026: ver `docs/`.
