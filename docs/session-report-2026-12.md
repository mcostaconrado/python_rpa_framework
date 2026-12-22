# Python ReFramework — review and hardening report

> **Names:** this report describes v1. Since 22 Dec 2026 this folder is `python_rpa_framework`, the v1 Sender is
> retired, and its replacement lives in `python_whatsapp_sender`. The names below are the ones used at the time.

**Period:** 18–21 December 2026
**Scope:** `Python_rpa_framework` (the framework) and `python_rpa_core` (the queue/log package it uses).
`Python_WhatsApp_Sender` was not changed; it will be migrated later.
`python_rpa_core` has its own shorter report (`docs/session-report-2026-12.md` in that repository),
covering only its changes and its API.

**Result:** 13 of 14 items fixed, 1 kept on purpose (item 6). A pytest suite with 88 tests now protects
the changes. One action is pending outside the code: installing *ODBC Driver 18 for SQL Server*.

---

## 1. Initial impressions

### What I found

The framework is a faithful translation of the UiPath ReFramework into Python:

- `main.py` reproduced Main.xaml as a state machine (INIT → GET TRANSACTION → PROCESS → END), with
  Business vs. System Exceptions, consecutive-error limits and a return to INIT after a System Exception.
- Each `framework/*.py` file matched one XAML workflow (InitAllSettings, Process, SetTransactionStatus…).
- `rpa_core` replaced the Orchestrator queue with Azure SQL tables. Its design was already good:
  atomic item locking (`UPDLOCK, READPAST`) for several robots on one queue, and Orchestrator-style auto-retry
  (the item becomes *Retried* and a new copy is created).

The structure was clear and easy to follow for anyone who knows ReFramework. The issues were in robustness,
security and the parts that were still placeholders.

### Issues identified (in priority order)

| # | Issue | Severity |
|---|---|---|
| 1 | Real database server, user and password written in `rpa_core` source code | Security |
| 2 | `SQL_*` settings in `.env` ignored; the values in the code were always used | Security |
| 3 | No `.gitignore`; `Resources\` holds a logged-in WhatsApp Web session | Security |
| 4 | If the status update failed after a successful item, the item was treated as a System Exception and processed again (e.g. a WhatsApp message sent twice) | Correctness |
| 5 | Errors outside the protected blocks (or Ctrl+C) ended the robot without closing the browser | Correctness |
| 6 | Items left `IN_PROGRESS` forever after a crash | Correctness |
| 7 | No way to pass the browser/page from Init to Process and Close | Design |
| 8 | A missing `QUEUE_NAME` became the text `"None"`, giving a misleading error | Robustness |
| 9 | `process.py`: copy-pasted log lines, unused imports, a dependency on the WhatsApp package | Cleanup |
| 10 | Unused code: `SystemException`, `max_retry_number`, dead variables | Cleanup |
| 11 | Only `print`: no timestamps, no log file, no stack traces, no screenshots | Operations |
| 12 | `requirements.txt` missing `playwright` and `rpa_core` | Setup |
| 13 | The dispatcher was a WhatsApp-specific script in `tests\`, with a hard-coded contact and no protection against duplicates | Design |
| 14 | One new database connection per call, and the legacy ODBC driver | Performance |

---

## 2. Approach and files changed, per item

### 1. Database password in the code
**Approach:** removed the hard-coded server, user and password. Connection data comes only from `.env`,
and a clear error is raised if any value is missing. The password itself was kept (test environment, your decision).
**Files:** `python_rpa_core/rpa_core/queue.py` (later moved to `rpa_core/db.py`).

### 2. `.env` settings ignored
**Approach:** the connection is built from `SQL_SERVER`, `SQL_DATABASE`, `SQL_USERNAME`, `SQL_PASSWORD`
and `SQL_DRIVER`. The values can also be passed explicitly. Tested against Azure SQL.
**Files:** `rpa_core/queue.py`, then `rpa_core/db.py` (`build_connection_string`).

### 3. `.gitignore`
**Approach:** keep `.env`, `Resources/`, logs, screenshots and Python caches out of version control.
Added `.env.example` listing every setting with example values.
**Files:** `.gitignore`, `.env.example` (new).

### 4. Item processed twice when the status update fails
**Approach:**
- `main.py` now runs only `process()` inside its `try`. The status is recorded once, outside that `try`,
  with its own error handling. If recording fails, the item stays `IN_PROGRESS`, is logged for manual review,
  and the robot goes to END (no retry).
- In `rpa_core`, status updates only change items that are still `IN_PROGRESS`. Repeating a call is therefore
  safe: no second retry copy is created and a finished item is not overwritten. This let the framework
  retry the status update 3 times (2 s, then 4 s) to survive brief connection drops.

Tested on the real database: every call made twice, 17/17 checks.
**Files:** `main.py`, `framework/set_transaction_status.py`, `framework/init_all_settings.py`,
`rpa_core/queue.py`, `.env.example`.

### 5. Robot ending without cleanup
**Approach:**
- The state machine runs inside `try / except KeyboardInterrupt / except Exception / finally`, so the
  applications are always closed: on a normal end, an unexpected error or Ctrl+C.
- Closing falls back to a forced kill when it fails (CloseAllApplications → KillAllProcesses).
- An item interrupted halfway is logged as left `IN_PROGRESS`. It is not marked as failed, which would retry it
  and could repeat the action.
- `main()` returns an exit code: 0 for a normal run, 1 when it ends early (like *Successful* / *Faulted* in Orchestrator).

**Files:** `main.py`, `framework/kill_all_processes.py` (new).

### 6. Items stuck `IN_PROGRESS` — kept on purpose
**Decision:** this is normal Orchestrator behaviour (items abandoned after a crash need review), so it was kept.
Items 4 and 5 make sure the robot itself only leaves an item `IN_PROGRESS` when it really can't know the outcome,
and they log its ID and reference when that happens.
**Files:** none.

### 7. Passing the browser between steps
**Approach:** a new `AppContext` object, kept separate from `config`:
- `config` holds settings and doesn't change during a run.
- `AppContext` holds live objects (Playwright, browser, pages), re-created at each INIT.

Each website or system is registered by name (`apps.systems["whatsapp"]`) and read with
`apps.page("whatsapp")`, so one robot can use several systems. `main` creates the object and passes it to Init,
so a system that opened before a failure later in INIT is still closed. Close and kill work from the list
of registered systems and never need changes per robot. Close shuts each resource in its own `try`.
Kill stops Playwright, which ends only the browsers Playwright started, never the user's own Edge windows.
Tested with real Edge: no browser processes left behind in any scenario.
**Files:** `framework/app_context.py` (new), `main.py`, `framework/init_all_applications.py`,
`framework/process.py`, `framework/close_all_applications.py`, `framework/kill_all_processes.py`.

### 8. Missing or invalid settings
**Approach:**
- Required settings fail at INIT with a message naming the variable. Empty values, and example values
  starting with `INSERT_HERE`, count as missing.
- Number settings name the variable when the value is invalid, and have minimums. For example,
  `STATUS_UPDATE_ATTEMPTS=0` would have silently skipped the status update.
- Decimals with a comma are accepted.

**Files:** `framework/init_all_settings.py`, and later `framework/settings_utils.py` (new, shared with the logger).

### 9. `process.py` cleanup
**Approach:** correct log messages, removed unused imports and the WhatsApp dependency, and added a commented
example showing how to read item data, use a page and raise a Business Exception.
**Files:** `framework/process.py`.

### 10. Unused code
**Approach:**
- Removed `SystemException`: any non-business error is already a System Exception, as in ReFramework.
- Removed `max_retry_number`: the retry limit comes from the queue in the database.
- Removed the variables that were written but never read, and the duplicated default values.

**Files:** `framework/exceptions.py`, `framework/init_all_settings.py`, `main.py`.

### 11. Logging and screenshots
**Approach:**
- **Destinations:** Python `logging` writes to the console, to one UTF-8 file per run, and to the
  `dbo.RobotLogs` table (the Orchestrator Logs equivalent; you created the table and indexes).
- **Item context:** while an item is processed, every log line gets its ID and reference automatically
  (the `Add Log Fields` equivalent).
- **Stack traces:** System Exceptions and unexpected errors are logged with the full stack trace.
- **Database writes:** a background thread writes to the database in batches. The robot is never slowed down
  (500 log lines with the database down took 0.006 s) and never stops because of logging. After an outage
  everything is written in order. The local file is the backup.
- **Screenshots:** on a System Exception or an INIT error, one screenshot per open system is taken before closing.
  A screenshot failure can't break the run.
- **Retention (LGPD):** logs, screenshots and this robot's old `RobotLogs` rows are deleted after `RETENTION_DAYS`
  (default 30).

**Files:**
- New in the framework: `framework/logger.py`, `framework/take_screenshot.py`, `framework/settings_utils.py`,
  `sql/create_robot_logs.sql`.
- New in `rpa_core`: `rpa_core/sql_log_handler.py`, `rpa_core/db.py`.
- Changed: `main.py`, every `framework/*.py` (`print` → `log`), `.env.example`, `rpa_core/__init__.py`, `rpa_core/queue.py`.

### 12. `requirements.txt`
**Approach:** all four dependencies, pinned to the tested versions (`==`, like UiPath `project.json`),
`rpa_core` installed as an editable local package, and the system prerequisites and setup steps written
in the file's comments. Verified by installing into a brand-new virtual environment and running everything there.
**Files:** `requirements.txt`.

### 13. Dispatcher
**Approach:**
- `dispatcher.py` at the project root is the second entry point, with the same structure, settings and logging
  as `main.py`.
- Each robot only fills in `get_source_data` (where the rows come from) and `build_queue_item` (how a row becomes
  a queue item).
- A bad row is counted and skipped instead of stopping the run, and a summary is logged at the end.
- `Queue.add_item(..., skip_if_reference_exists=True)` is the equivalent of Orchestrator's
  *Enforce unique references*: the check and the insert are one SQL statement, so running the dispatcher twice,
  or two dispatchers at once, never duplicates an item.
- The old WhatsApp-specific script was removed (`tests\` now holds the pytest suite, see section 3).

**Files:** `dispatcher.py` (new), `rpa_core/queue.py`, `framework/logger.py`; removed `tests/dispatcher.py`.

### 14. Database connections and the ODBC driver
**Approach:**
- **Connection reuse:** each `Queue` reuses one connection. Measured on Azure: about 150 ms per call
  instead of about 580 ms.
- **Idle and broken connections:** after 5 minutes idle, the next call opens a new connection. A connection that
  fails is discarded, and the next call reconnects. There's no hidden retry.
- **Closing:** `close()` and `with Queue(...)`. `main.py` and `dispatcher.py` close the queue at the end of a run.
- **Dates:** text dates returned by the legacy driver are converted to real `datetime` values.
- **Warning:** a WARNING is logged while the legacy driver is configured.

Measured with 20 items: **1.60 s → 1.10 s per item** (about 31% faster). Most of the remaining time
is network latency to Azure.
**Files:** `rpa_core/queue.py`, `main.py`, `dispatcher.py`, `framework/logger.py`.
**Pending:** install *ODBC Driver 18 for SQL Server* (needs admin rights or IT), then set it in `SQL_DRIVER`.

---

## 3. Tests

A pytest suite in `tests\` (see `tests/README.md`) with 88 tests, all passing:

| Command | Tests | Needs |
|---|---|---|
| `pytest` | 70 unit tests (~3 s) | Nothing: no database, browser or `.env` |
| `pytest --run-browser` | + 6 with real Edge | Microsoft Edge |
| `pytest --run-db` | + 12 on the real database | `.env` and `TEST_QUEUE_NAME` starting with `TEST_` |

Database tests refuse to run on a queue whose name doesn't start with `TEST_`, and they delete their own items.
`tests/benchmarks/time_items.py` measures time per item.
**Files:** `pytest.ini`, `requirements-dev.txt`, `tests/*` (new).

## 4. Pending actions

1. Install **ODBC Driver 18 for SQL Server**, set `SQL_DRIVER=ODBC Driver 18 for SQL Server` in `.env`,
   then run `pytest --run-browser --run-db` and the benchmark again.
2. **Planned for later:** migrate `Python_WhatsApp_Sender` to this framework. Until then it still uses the old
   `main.py`, so it still has the duplicate-message issue (item 4) and keeps the browser in `config`.
3. Optional: create a project `.venv` and install `requirements-dev.txt` to run the tests locally.

**Done at the end of the session:**
- Git for Windows 2.56.1 was installed (per user). The author identity is set only inside these two
  repositories, as personal projects.
- Both projects were pushed to **private** GitHub repositories:
  `github.com/mcostaconrado/python_rpa_framework` and `github.com/mcostaconrado/python_rpa_core`.
  `.env`, `Resources/`, `logs/`, `screenshots/` and the caches are excluded.
- Both repositories were translated to English: comments, docstrings, log and error messages, docs and
  commit messages (the earlier commits were reworded). Placeholder values in `.env.example` now start
  with `INSERT_HERE`, and true/false settings accept `true/false`, `1/0` and `yes/no`.
- To set up on another computer, clone both into the same parent folder (`requirements.txt` uses
  `-e ../python_rpa_core`), copy `.env.example` to `.env`, fill it in, then `pip install -r requirements-dev.txt`.
