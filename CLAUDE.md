# Python ReFramework

RPA framework in Python + Playwright, inspired by the UiPath ReFramework.
The work queue and the logs live in Azure SQL, through the sibling package `../python_rpa_core` (`rpa_core`),
installed in editable mode (`-e ../python_rpa_core` in `requirements.txt`).

## ReFramework -> Python map

| UiPath | Here |
|---|---|
| Main.xaml (Performer) | `main.py` — State Machine INIT -> GET_TRANSACTION -> PROCESS -> END |
| Dispatcher project | `dispatcher.py` |
| InitAllSettings / Config.xlsx | `framework/init_all_settings.py` + `.env` (template: `.env.example`) |
| InitAllApplications | `framework/init_all_applications.py` (opens the systems in the `AppContext`) |
| GetTransactionData | `framework/get_transaction_data.py` |
| Process | `framework/process.py` |
| SetTransactionStatus | `framework/set_transaction_status.py` |
| CloseAllApplications / KillAllProcesses | `framework/close_all_applications.py` / `framework/kill_all_processes.py` |
| TakeScreenshot | `framework/take_screenshot.py` |
| Log Message + Add Log Fields | `framework/logger.py` (console, file, `dbo.RobotLogs` table) |
| Browser variables in Main | `framework/app_context.py` (`AppContext`, one `SystemSession` per system) |
| Orchestrator Queue | `rpa_core.Queue` (`dbo.QueueDefinitions`, `dbo.QueueItems`) |
| BusinessRuleException | `framework/exceptions.py`; any other exception = System Exception |

## Project rules

- **Per robot, change only** `init_all_applications.py`, `process.py` and, in the dispatcher,
  `get_source_data` / `build_queue_item`. `main.py`, close, kill and logger are generic.
- **No credentials in code.** Always connect through `rpa_core.build_connection_string()` (reads `SQL_*` from `.env`).
- **Settings** always through the helpers in `framework/settings_utils.py` (clear message if missing or invalid;
  paths relative to the project root). Every new setting also goes into `.env.example`
  (placeholder values start with `INSERT_HERE`).
- **Logging:** `log = logging.getLogger(__name__)`, never `print`. Inside an `except`, `log.exception(...)`.
- **The item status is recorded only once**, outside the `try` around `process()`; an error while recording the
  status must not become a System Exception (the item would be processed again). Status updates in `rpa_core`
  only change `IN_PROGRESS` items (idempotent).
- **Items left `IN_PROGRESS` after a crash are kept on purpose** (as in Orchestrator). An item interrupted halfway
  is only logged, never marked as a System Exception.
- **Cleanup always runs:** the `finally` in `main.py` closes the applications (close -> kill) and the queue connection.
- **Never commit** `.env`, `Resources/` (Edge profile with logged-in sessions, e.g. WhatsApp), `logs/`, `screenshots/`.
- **Everything in English:** comments, docstrings, log and error messages, docs and commit messages
  (both repositories).

## Tests

Details in `tests/README.md`. Install: `pip install -r requirements-dev.txt`.

- `pytest` — unit tests (no database, browser or `.env`), ~3 s.
- `pytest --run-browser` — + tests with real Edge.
- `pytest --run-db` — + database tests; requires `TEST_QUEUE_NAME` starting with `TEST_` and deletes its own items.
- Changed behaviour? Run `pytest --run-browser --run-db` before finishing.
- Time per item: `python tests/benchmarks/time_items.py 20`.

## Database

- Log table script: `sql/create_robot_logs.sql`. Dates in UTC.
- The legacy ODBC driver ("SQL Server") returns `datetime2` as text (`rpa_core` converts it) and hides firewall
  errors behind "Login timeout". Recommended: "ODBC Driver 18 for SQL Server" in `SQL_DRIVER`.
- `rpa_core.Queue` reuses one connection (renewed after 5 min idle, discarded after an error). One `Queue` per thread.

## History

14-item review done in Dec 2026: see `docs/`.
