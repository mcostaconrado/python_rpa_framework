# Python ReFramework: robot template (v2)

Starting point for a new robot (Python + Playwright), in the style of the UiPath ReFramework.
The engine is not copied here: it comes from two libraries, pinned in `requirements.txt`.

| Repository | Role |
|---|---|
| `python_rpa_core` | Work queue and database logs on Azure SQL |
| `python_framework_core` | The engine (package `framework_core`): state machine, dispatcher loop, logging, settings, screenshots, close/kill, run summary |
| this template | What a robot writes |

## New robot

1. Copy this repository into a new folder (or "Use this template" on GitHub) and give it its own repository.
2. `python -m venv .venv`, `.venv\Scripts\activate`, `pip install -r requirements-dev.txt`.
3. `copy .env.example .env` and fill it in (QUEUE_NAME, SQL_*, PROCESS_NAME, the robot's own settings).
4. Write the robot:

| File | ReFramework | What goes in it |
|---|---|---|
| `init_all_applications.py` | InitAllApplications.xaml | open the systems, register them in `apps.systems` |
| `process.py` | Process.xaml | the work for one queue item; `BusinessRuleException` for business rules |
| `end_process.py` | (new) | after the last item, before the systems close: report, e-mail, message... |
| `dispatcher.py` | Dispatcher project | `get_source_data` (and optionally `build_queue_item`) |
| `tests/` | | the robot's own tests, with `framework_core.testing` |

`main.py` only calls `run_performer`: there is nothing to change there.

**A robot may have no Dispatcher** when other robots fill its queue (e.g. the WhatsApp Sender, fed through
`whatsapp_sender_client`). Then delete `dispatcher.py`, or keep a demo that fills a `TEST_` queue under `tools/`.
To queue items for such a service robot, use the client library it publishes (its message contract), not a
hand-written payload.

## Run

```
python dispatcher.py   # fills the queue
python main.py         # processes it (exit code 0 = Successful, 1 = Faulted)
```

## Tests

`pytest` (no database, browser or `.env`). `framework_core.testing.run_robot` runs the whole robot
against an in-memory queue; see `tests/test_robot.py`. The engine itself is tested in its own repositories.

## Upgrading the framework

Change the tags in `requirements.txt`, `pip install -r requirements.txt`, run the robot's tests, commit.
Each robot upgrades when it is ready: a new framework version never changes a robot that did not ask for it.

## Database scripts

In `python_rpa_core/sql/`: `create_queue_tables.sql` and `create_robot_logs.sql`.

## History

v1 (the engine inside this repository) is tag `v1.0.0`. The v1 review is in `docs/session-report-2026-12.md`;
the v2 plan and report are in `python_framework_core/docs/v2-report.md`.
