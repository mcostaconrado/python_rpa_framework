# Python ReFramework tests

## Installation

```
pip install -r requirements-dev.txt
```

## How to run

| Command (from the project root) | What runs | Needs |
|---|---|---|
| `pytest` | Unit tests | Nothing besides Python and the packages |
| `pytest --run-browser` | + tests with Edge (headless) | Microsoft Edge |
| `pytest --run-db` | + database tests | `.env` with `SQL_*` and `TEST_QUEUE_NAME` |
| `pytest --run-browser --run-db` | Everything | Both of the above |

Tests that can't run show up as `skipped`, with the reason.

## Database tests (`--run-db`)

- They need a test queue in `dbo.QueueDefinitions` and the `TEST_QUEUE_NAME` variable
  in `.env` (or in the environment). **The name must start with `TEST_`**:
  the tests refuse to run on any other queue.
- Each test creates items with Reference `PYTEST-xxxx` and **deletes them at the end**,
  even if it fails.
- The log rows in `dbo.RobotLogs` (process `Test_Robot`) are kept, as in a real run.
- The test queue must not hold `NEW` items from other people during the run
  (the robot would take the wrong item). Don't run the database tests at the same time
  as someone else on the same test queue.

## What each file covers

| File | Covers |
|---|---|
| `test_state_machine.py` | `main.py` flow: outcome per item, status recorded once, cleanup always runs, kill fallback, exit codes, Ctrl+C |
| `test_set_transaction_status.py` | Retries when recording the status, and the arguments sent to the queue |
| `test_settings.py` | `.env` settings: required, invalid, minimums; connection with no credentials in code |
| `test_logging.py` | Log file, item ID on every line, stack trace, screenshots, retention, legacy driver warning |
| `test_sql_log_handler.py` | Database logging: batches, database down and back, order, memory limit, fast shutdown |
| `test_queue_connection.py` | Connection reuse, renewal after idle time, reconnection after an error, legacy driver dates |
| `test_dispatcher.py` | `dispatcher.py`: payload, invalid rows, repeated References, exit code |
| `test_browser.py` | Real Edge: two systems, close, kill, INIT failing halfway, real screenshots |
| `test_queue_db.py` | Queue SQL on the real database: idempotent status, retry, unique Reference (concurrent too), dates, reconnection |
| `test_end_to_end_db.py` | Full flow: dispatcher -> main.py -> logs in `dbo.RobotLogs` |

`benchmarks/time_items.py` measures time per item (it's not a test):
`python tests/benchmarks/time_items.py 20`
