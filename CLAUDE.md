# Python ReFramework: robot template (v2)

Template for new robots (Python + Playwright), in the style of the UiPath ReFramework.
The engine lives in the `python_framework_core` library (package `framework_core`) and the queue/logs in `python_rpa_core` (`rpa_core`),
both pinned to release tags in `requirements.txt` (`requirements-local.txt` = editable sibling folders).

## ReFramework -> here

| UiPath | Here |
|---|---|
| Main.xaml (Performer) | `main.py` -> `framework_core.run_performer` (generic, don't change) |
| Dispatcher project | `dispatcher.py` -> `get_source_data` / `build_queue_item`, `framework_core.run_dispatcher` |
| InitAllSettings / Config.xlsx | `.env` (template: `.env.example`), `framework_core` `env_*` helpers |
| InitAllApplications | `init_all_applications.py` |
| Process | `process.py` |
| End state, after the items | `end_process.py` (receives a `RunSummary`, runs before the apps are closed) |
| Orchestrator Queue | `rpa_core.Queue` (`dbo.QueueDefinitions`, `dbo.QueueItems`) |
| BusinessRuleException | `framework_core.BusinessRuleException`; any other exception = System Exception |

## Rules

- **A robot changes only** `init_all_applications.py`, `process.py`, `end_process.py`, `dispatcher.py`
  (`get_source_data` / `build_queue_item`), `.env.example` and `tests/`. Engine changes go to `python_framework_core`.
- **No credentials in code.** Robot settings through `framework_core` helpers (`env_required`, `env_int`,
  `resolve_path`...); every new setting also goes into `.env.example` (placeholders start with `INSERT_HERE`).
- **Don't record item statuses in `process()`**: the engine does it once. Return = success.
- **Logging:** `log = logging.getLogger(__name__)`, never `print`. Inside an `except`, `log.exception(...)`.
- **Never commit** `.env`, `Resources/` (browser profiles with logged-in sessions), `logs/`, `screenshots/`.
- **Everything in English:** comments, docstrings, logs, docs and commit messages.

## Tests

- `pytest`: the robot's own tests, no database/browser/.env (`framework_core.testing`: `make_item`,
  `FakeQueue`, `run_robot`). Browser tests: `@pytest.mark.browser`, run with `--run-browser`.
- Never point robot tests at a real queue or send real messages.

## History

v1 = tag `v1.0.0` (engine inside this repo; review in `docs/session-report-2026-12.md`).
v2 (Dec 2026): engine moved to `python_framework_core`; report in `python_framework_core/docs/v2-report.md`.
